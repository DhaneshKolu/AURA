import math
from datetime import datetime, timezone
from functools import cached_property

from sqlalchemy.orm import Session

from app.models.memory import Memory
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService
import logging

from app.services.knowledge_evolution import relationship
from app.services.memory_candidate_service import (
    MemoryCandidateService,
)

from app.services.memory_decision_service import (
    MemoryDecisionService,
)

from app.memory.constants import MemoryStatus

from app.services.memory_conflict_resolution import (
    MemoryConflictResolutionService,
)

from app.services.memory_state_transition import (
    MemoryStateTransitionService,
)

from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)
from app.models.user import User

from app.services.memory_consolidation_invalidation_service import (
    MemoryConsolidationInvalidationService,
)

logger = logging.getLogger("uvicorn.error")


class MemoryService:

    def __init__(self, db: Session):

        self.db = db

        self.candidate_service = MemoryCandidateService(
            self
        )

        self.decision_service = MemoryDecisionService()

    # SQL-only operations should work with the vector server offline.
    @cached_property
    def embedding_service(self):
        return EmbeddingService()

    @cached_property
    def qdrant_service(self):
        service = QdrantService()
        service.create_memory_collection()
        return service

    def get_locked_memory(
        self,
        user_id: int,
        memory_id: int,
    ):

        # Always lock the user first.

        user = (
            self.db.query(User)
            .filter(User.id == user_id)
            .with_for_update()
            .first()
        )

        if user is None:

            return None

        # Then lock the source memory.

        return (
            self.db.query(Memory)
            .filter(
                Memory.id == memory_id,
                Memory.user_id == user_id,
            )
            .populate_existing()
            .with_for_update()
            .first()
        )

    def get_active_memories(
        self,
        user_id: int,
        memory_type: str | None = None,
        lock: bool = False,
    ):

        query = self.db.query(Memory).filter(
            Memory.user_id == user_id,
            Memory.status == MemoryStatus.ACTIVE.value,
        )

        if memory_type is not None:

            query = query.filter(
                Memory.memory_type == memory_type
            )

        query = query.order_by(
            Memory.created_at.desc(),
            Memory.id.desc(),
        )

        if lock:
            query = query.populate_existing().with_for_update()

        return query.all()


    # =========================================================
    # CREATE MEMORY
    # =========================================================

    def create_memory(
        self,
        user_id: int,
        content: str,
        memory_type: str = "FACT",
        importance_score: float = 0.5,
    ):

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Invalid memory content")

        if not isinstance(memory_type, str) or not memory_type.strip():
            raise ValueError("Invalid memory type")

        content = content.strip()
        memory_type = memory_type.strip().upper()

        vector_id = None
        commit_started = False

        try:

            # =============================================
            # 1. SERIALIZE MEMORY CREATION PER USER
            # =============================================

            from app.models.user import User

            user = (
                self.db.query(User)
                .filter(User.id == user_id)
                .with_for_update()
                .first()
            )

            if user is None:
                raise ValueError("Invalid user")

            # =============================================
            # 2. RETRIEVE SAME-TYPE ACTIVE MEMORIES
            # =============================================

            active_memories = self.get_active_memories(
                user_id=user_id,
                memory_type=memory_type,
                lock=True,
            )

            pending_review = set()
            verified_conflicts = []
            verified_duplicates = []

            # =============================================
            # 3. DETERMINISTIC VERIFICATION
            # =============================================

            for existing in active_memories:

                if relationship(memory_type, existing.content, content) == "review":
                    pending_review.add(existing.id)

                is_conflict = (
                    MemoryConflictResolutionService.verify(
                        existing_content=existing.content,
                        incoming_content=content,
                        existing_type=existing.memory_type,
                        incoming_type=memory_type,
                    )
                )

                if is_conflict:

                    verified_conflicts.append(existing)

                    continue

                is_duplicate = (
                    MemoryDuplicateVerificationService.verify(
                        existing_content=existing.content,
                        incoming_content=content,
                        existing_type=existing.memory_type,
                        incoming_type=memory_type,
                    )
                )

                if is_duplicate:

                    verified_duplicates.append(existing)

            # =============================================
            # 4. SEMANTIC RELATIONSHIP ANALYSIS
            # =============================================

            # Exact or explicitly scoped changes already have authoritative SQL evidence.
            # Avoid asking a model to reinterpret unrelated high-similarity neighbors.
            candidates = [] if pending_review or any(
                relationship(memory_type, row.content, content) == "replace"
                for row in verified_conflicts
            ) else (
                self.candidate_service.select_candidates(
                    user_id=user_id,
                    content=content,
                )
            )

            candidates = [
                candidate
                for candidate in candidates
                if candidate["memory"].status
                == MemoryStatus.ACTIVE.value
            ]

            decision = self.decision_service.decide(
                user_id=user_id,
                content=content,
                memory_type=memory_type,
                candidates=candidates,
            )

            verified_conflict_ids = {
                memory.id
                for memory in verified_conflicts
            }

            if len(verified_conflicts) > 1 and any(
                relationship(memory_type, row.content, content) == "replace"
                for row in verified_conflicts
            ):
                pending_review.update(verified_conflict_ids)

            unresolved_conflict_ids = pending_review | (
                set(decision["conflict_memory_ids"])
                - verified_conflict_ids
            )

            logger.info(
                "[MEMORY DECISION] user_id=%s "
                "| action=%s | duplicates=%s "
                "| verified_conflicts=%s "
                "| unresolved_conflicts=%s "
                "| hybrid_checks=%s",
                user_id,
                decision["action"],
                len(verified_duplicates),
                len(verified_conflicts),
                len(unresolved_conflict_ids),
                decision["relationship_checks"],
            )

            # =============================================
            # 5. CONFIRM VERIFIED ACTIVE DUPLICATE
            # =============================================

            if (
                verified_duplicates
                and not verified_conflicts
                and not unresolved_conflict_ids
            ):

                existing = verified_duplicates[0]

                confirmed = (
                    MemoryStateTransitionService.confirm(
                        memory=existing,
                        user_id=user_id,
                        incoming_content=content,
                        incoming_type=memory_type,
                    )
                )

                if not confirmed:

                    raise RuntimeError(
                        "Verified memory confirmation failed"
                    )

                commit_started = True

                self.db.commit()

                self.db.refresh(existing)

                logger.info(
                    "[MEMORY STORAGE] CONFIRMED "
                    "| memory_id=%s | confirmations=%s",
                    existing.id,
                    existing.confirmation_count,
                )

                return existing

            # =============================================
            # 6. GENERATE REPLACEMENT EMBEDDING
            # =============================================

            embedding = (
                self.embedding_service.generate_embedding(
                    content
                )
            )

            # Unresolved conflicts are preserved but
            # should not automatically replace memories.

            status = MemoryStatus.ACTIVE.value

            if unresolved_conflict_ids:

                status = MemoryStatus.CONFLICTED.value

            # =============================================
            # 7. CREATE NEW MEMORY WITHOUT COMMITTING
            # =============================================

            memory = Memory(
                user_id=user_id,
                content=content,
                memory_type=memory_type,
                importance_score=importance_score,
                access_count=0,
                status=status,
                confirmation_count=1,
                last_confirmed_at=datetime.now(timezone.utc),
            )

            self.db.add(memory)

            self.db.flush()

            vector_id = memory.id

            superseded_ids = []

            # =============================================
            # 8. APPLY VERIFIED STATE TRANSITIONS
            # =============================================

            if status == MemoryStatus.ACTIVE.value:

                for existing in verified_conflicts:

                    transitioned = (
                        MemoryStateTransitionService.supersede(
                            existing_memory=existing,
                            replacement_memory=memory,
                        )
                    )

                    if not transitioned:

                        raise RuntimeError(
                            "Verified state transition failed "
                            f"for memory {existing.id}"
                        )

                    superseded_ids.append(existing.id)
            if superseded_ids:

                MemoryConsolidationInvalidationService(
                    self.db
                ).invalidate_by_sources(
                    user_id=user_id,
                    source_memory_ids=superseded_ids,
                    reason="SOURCE_SUPERSEDED",
                )

            # Validate SQL changes before vector insertion.

            self.db.flush()

            # =============================================
            # 9. CREATE QDRANT VECTOR
            # =============================================

            self.qdrant_service.upsert_memory(
                memory_id=memory.id,
                user_id=user_id,
                content=content,
                memory_type=memory_type,
                embedding=embedding,
            )

            # =============================================
            # 10. COMMIT POSTGRESQL TRANSACTION
            # =============================================

            commit_started = True

            self.db.commit()

            self.db.refresh(memory)

            logger.info(
                "[MEMORY STORAGE] CREATED "
                "| memory_id=%s | status=%s "
                "| superseded_ids=%s",
                memory.id,
                memory.status,
                superseded_ids,
            )

            return memory

        except Exception:

            self.db.rollback()

            # Cleanup is safe before a commit attempt.
            # A failed commit may have an uncertain outcome.

            if vector_id is not None and not commit_started:

                try:

                    self.qdrant_service.delete_memory(
                        memory_id=vector_id
                    )

                except Exception:

                    logger.exception(
                        "[MEMORY STORAGE] Vector cleanup "
                        "failed | memory_id=%s",
                        vector_id,
                    )

            elif vector_id is not None and commit_started:

                logger.error(
                    "[MEMORY STORAGE] Verify database/vector "
                    "consistency | memory_id=%s",
                    vector_id,
                )

            logger.exception(
                "[MEMORY STORAGE] Operation failed "
                "| user_id=%s",
                user_id,
            )

            raise






    # =========================================================
    # GET ONE MEMORY
    # =========================================================

    def get_memory(
        self,
        user_id: int,
        memory_id: int,
    ):
        """
        Retrieve one memory belonging to the user.
        """

        return (
            self.db.query(Memory)
            .filter(
                Memory.id == memory_id,
                Memory.user_id == user_id,
            )
            .first()
        )

    # =========================================================
    # GET ALL USER MEMORIES
    # =========================================================

    def get_user_memories(
        self,
        user_id: int,
    ):
        """
        Retrieve all memories belonging to a user.
        """

        return (
            self.db.query(Memory)
            .filter(
                Memory.user_id == user_id
            )
            .order_by(
                Memory.created_at.desc()
            )
            .all()
        )

    # =========================================================
    # GET USER MEMORIES BY TYPE
    # =========================================================


    def get_user_memories_by_type(
        self,
        user_id: int,
        memory_type: str,
        active_only: bool = True,
    ):

        query = self.db.query(Memory).filter(
            Memory.user_id == user_id,
            Memory.memory_type == memory_type,
        )

        if active_only:

            query = query.filter(
                Memory.status == MemoryStatus.ACTIVE.value
            )

        return (
            query.order_by(
                Memory.importance_score.desc(),
                Memory.created_at.desc(),
                Memory.id.desc(),
            )
            .all()
        )

    # =========================================================
    # UPDATE MEMORY
    # =========================================================
    def update_memory(
        self,
        user_id: int,
        memory_id: int,
        content: str | None = None,
        memory_type: str | None = None,
        importance_score: float | None = None,
    ):

        if content is not None:

            if (
                not isinstance(content, str)
                or not content.strip()
            ):

                raise ValueError("Invalid memory content")

            content = content.strip()

        if memory_type is not None:

            if (
                not isinstance(memory_type, str)
                or not memory_type.strip()
            ):

                raise ValueError("Invalid memory type")

            memory_type = memory_type.strip().upper()

        try:

            memory = self.get_locked_memory(
                user_id=user_id,
                memory_id=memory_id,
            )

            if memory is None:

                self.db.rollback()

                return None

            content_changed = (
                content is not None
                and content != memory.content
            )

            type_changed = (
                memory_type is not None
                and memory_type != memory.memory_type
            )

            if content_changed:

                memory.content = content

            if type_changed:

                memory.memory_type = memory_type

            if importance_score is not None:

                memory.importance_score = (
                    importance_score
                )

            memory.updated_at = datetime.now(
                timezone.utc
            )

            if content_changed or type_changed:
                # Prior confirmations and frequency belonged to different content.
                memory.last_confirmed_at = memory.updated_at
                memory.confirmation_count = 1
                memory.access_count = 0
                memory.last_accessed_at = None

                MemoryConsolidationInvalidationService(
                    self.db
                ).invalidate_by_source(
                    user_id=user_id,
                    source_memory_id=memory.id,
                    reason="SOURCE_KNOWLEDGE_CHANGED",
                )

                embedding = (
                    self.embedding_service
                    .generate_embedding(memory.content)
                )

                self.db.flush()

                self.qdrant_service.update_memory(
                    memory_id=memory.id,
                    user_id=user_id,
                    content=memory.content,
                    memory_type=memory.memory_type,
                    embedding=embedding,
                )

            self.db.commit()

            self.db.refresh(memory)

            return memory

        except Exception:

            self.db.rollback()

            logger.exception(
                "[MEMORY UPDATE] Operation failed "
                "| user_id=%s | memory_id=%s",

                user_id,
                memory_id,
            )

            raise

    # =========================================================
    # DELETE MEMORY
    # =========================================================

    def delete_memory(
        self,
        user_id: int,
        memory_id: int,
    ):

        try:

            memory = self.get_locked_memory(
                user_id=user_id,
                memory_id=memory_id,
            )

            if memory is None:

                self.db.rollback()

                return False

            # Invalidate before deleting provenance.

            MemoryConsolidationInvalidationService(
                self.db
            ).purge_by_source(
                user_id=user_id,
                source_memory_id=memory.id,
            )

            # Remove vector.

            self.qdrant_service.delete_memory(
                memory_id=memory.id
            )

            # Remove source record.
            # PostgreSQL removes dependent provenance links.

            self.db.delete(memory)

            self.db.commit()

            return True

        except Exception:

            self.db.rollback()

            logger.exception(
                "[MEMORY DELETE] Operation failed "
                "| user_id=%s | memory_id=%s",

                user_id,
                memory_id,
            )

            raise




    # =========================================================
    # SEMANTIC MEMORY SEARCH
    # =========================================================


    def _vector_hits(self, user_id, query, top_k, active_only):

        if not isinstance(query, str) or not query.strip() or top_k <= 0:
            return []
        ids = self.get_active_memory_ids(user_id=user_id) if active_only else None
        if ids == []:
            return []
        return self.qdrant_service.search_memories(
            query_vector=self.embedding_service.generate_embedding(query),
            user_id=user_id, limit=top_k, allowed_memory_ids=ids,
        )

    def recall_candidates(self, user_id, query, limit, threshold):
        """Batch hydration for the wider read-only pool used by adaptive ranking."""
        hits = self._vector_hits(user_id, query, limit, True)
        scores = {}
        for hit in hits:
            key, score = hit.get("memory_id"), hit.get("score")
            if (type(key) is int and type(score) in (float, int)
                    and math.isfinite(score) and score >= threshold):
                scores[key] = max(score, scores.get(key, score))
        if not scores:
            return []
        rows = (
            self.db.query(Memory)
            .filter(Memory.user_id == user_id, Memory.id.in_(scores),
                    Memory.status == MemoryStatus.ACTIVE.value)
            .populate_existing().all()
        )
        by_id = {row.id: row for row in rows}
        return [
            {"memory": by_id[key], "score": score}
            for key, score in scores.items() if key in by_id
        ]

    def search_memories(
        self,
        user_id: int,
        query: str,
        top_k: int = 5,
        track_access: bool = True,
        similarity_threshold: float = 0.45,
        active_only: bool = True,
    ):

        results = self._vector_hits(user_id, query, top_k, active_only)
        memories = []

        # =============================================
        # 4. VALIDATE POSTGRESQL RECORDS
        # =============================================

        for result in results:

            memory_id = result.get("memory_id")

            if memory_id is None:
                continue

            score = result.get("score", 0.0)

            if score < similarity_threshold:
                continue

            memory = self.get_memory(
                user_id=user_id,
                memory_id=memory_id,
            )

            if memory is None:
                continue

            # Refresh the authoritative SQL state.

            self.db.refresh(memory)

            # Secondary lifecycle verification.

            if (
                active_only
                and memory.status
                != MemoryStatus.ACTIVE.value
            ):
                continue

            # =========================================
            # 5. ACCESS TRACKING
            # =========================================

            if track_access:

                memory.access_count += 1

                memory.last_accessed_at = (
                    datetime.now(timezone.utc)
                )

            memories.append(
                {
                    "memory": memory,
                    "score": score,
                }
            )

        # =============================================
        # 6. PERSIST ACCESS METADATA
        # =============================================

        if track_access and memories:

            self.db.commit()

        return memories


    # =========================================================
    # CREATE MEMORY FROM EXTRACTION
    # =========================================================

    def create_from_extraction(
        self,
        user_id: int,
        extracted_memory: dict,
    ):
        """
        Create a memory from the output of MemoryExtractor.

        The extractor decides whether something should be
        remembered. MemoryService remains responsible for
        duplicate checking and persistent storage.
        """

        # -----------------------------------------------------
        # NOTHING TO STORE
        # -----------------------------------------------------

        if not extracted_memory.get("should_store"):
            return None

        content = extracted_memory.get("content")

        if not content:
            return None

        # -----------------------------------------------------
        # EXTRACTED METADATA
        # -----------------------------------------------------

        memory_type = extracted_memory.get(
            "memory_type",
            "FACT",
        )

        importance_score = extracted_memory.get(
            "importance_score",
            0.5,
        )

        # -----------------------------------------------------
        # USE EXISTING CREATE LOGIC
        # -----------------------------------------------------

        return self.create_memory(
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            importance_score=importance_score,
        )

    def get_active_memory_ids(
        self,
        user_id: int,
    ) -> list[int]:

        rows = (
            self.db.query(Memory.id)
            .filter(
                Memory.user_id == user_id,
                Memory.status == MemoryStatus.ACTIVE.value,
            )
            .all()
        )

        return [
            row[0]
            for row in rows
        ]

    def get_latest_memory(
        self,
        user_id: int,
    ):

        return (
            self.db.query(Memory)
            .filter(
                Memory.user_id == user_id
            )
            .order_by(
                Memory.created_at.desc(),
                Memory.id.desc(),
            )
            .first()
        )