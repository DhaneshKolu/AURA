from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.memory import Memory
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService
import logging

from app.services.memory_candidate_service import (
    MemoryCandidateService,
)

from app.services.memory_decision_service import (
    MemoryDecisionService,
    MemoryAction,
)

from app.services.memory_temporal_service import (
    MemoryTemporalService,
)


logger = logging.getLogger("uvicorn.error")


class MemoryService:

    def __init__(self, db: Session):

        self.db = db

        self.embedding_service = EmbeddingService()

        self.qdrant_service = QdrantService()

        self.qdrant_service.create_memory_collection()

        self.candidate_service = MemoryCandidateService(
            self
        )

        self.decision_service = MemoryDecisionService()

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

        # =================================================
        # 1. SEMANTIC CANDIDATE SELECTION
        # =================================================

        candidates = self.candidate_service.select_candidates(
            user_id=user_id,
            content=content,
        )

        # =================================================
        # 2. MEMORY DECISION
        # =================================================

        decision = self.decision_service.decide(
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            candidates=candidates,
        )

        action = decision["action"]

        logger.info(
            "[MEMORY DECISION] user_id=%s | action=%s "
            "| candidates=%s | hybrid_checks=%s",
            user_id,
            action,
            len(candidates),
            decision["relationship_checks"],
        )

        # =================================================
        # 3. VERIFIED DUPLICATE + TEMPORAL SAFEGUARD
        # =================================================

        if action == MemoryAction.REUSE_CANDIDATE.value:

            latest_memory = self.get_latest_memory(
                user_id=user_id
            )

            verified_ids = set(
                decision["verified_memory_ids"]
            )

            for candidate in candidates:

                existing_memory = candidate["memory"]

                if existing_memory.id not in verified_ids:
                    continue

                can_reuse = MemoryTemporalService.can_reuse(
                    user_id=user_id,
                    candidate=existing_memory,
                    latest_memory=latest_memory,
                )

                if can_reuse:

                    logger.info(
                        "[MEMORY STORAGE] REUSED | memory_id=%s",
                        existing_memory.id,
                    )

                    return existing_memory

            logger.info(
                "[MEMORY STORAGE] Temporal safeguard "
                "prevented duplicate reuse"
            )

        # =================================================
        # 4. CONFLICT PRESERVATION
        # =================================================

        if action == MemoryAction.REVIEW_CONFLICT.value:

            logger.info(
                "[MEMORY CONFLICT] user_id=%s | existing_ids=%s",
                user_id,
                decision["conflict_memory_ids"],
            )

            # Preserve both assertions.
            # Conflict resolution will be implemented
            # in the next development stage.

        # =================================================
        # 5. GENERATE EMBEDDING
        # =================================================

        embedding = (
            self.embedding_service.generate_embedding(
                content
            )
        )

        # =================================================
        # 6. CREATE POSTGRESQL RECORD
        # =================================================

        memory = Memory(
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            importance_score=importance_score,
            access_count=0,
        )

        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)

        # =================================================
        # 7. CREATE QDRANT VECTOR
        # =================================================

        try:

            self.qdrant_service.upsert_memory(
                memory_id=memory.id,
                user_id=user_id,
                content=content,
                memory_type=memory_type,
                embedding=embedding,
            )

        except Exception:

            self.db.delete(memory)
            self.db.commit()

            raise

        logger.info(
            "[MEMORY STORAGE] CREATED | memory_id=%s "
            "| user_id=%s",
            memory.id,
            user_id,
        )

        return memory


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
    ):
        """
        Retrieve memories of a specific type belonging
        to the authenticated user.

        Results are ordered by importance first and then
        by creation time.
        """

        return (
            self.db.query(Memory)
            .filter(
                Memory.user_id == user_id,
                Memory.memory_type == memory_type,
            )
            .order_by(
                Memory.importance_score.desc(),
                Memory.created_at.desc(),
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
        """
        Update a memory in PostgreSQL and Qdrant.
        """

        memory = self.get_memory(
            user_id=user_id,
            memory_id=memory_id,
        )

        if memory is None:
            return None

        content_changed = False

        if content is not None:
            memory.content = content
            content_changed = True

        if memory_type is not None:
            memory.memory_type = memory_type

        if importance_score is not None:
            memory.importance_score = importance_score

        memory.updated_at = datetime.now(
            timezone.utc
        )

        self.db.commit()
        self.db.refresh(memory)

        # Re-embed if content changed
        if content_changed:

            embedding = (
                self.embedding_service.generate_embedding(
                    memory.content
                )
            )

            self.qdrant_service.update_memory(
                memory_id=memory.id,
                user_id=user_id,
                content=memory.content,
                memory_type=memory.memory_type,
                embedding=embedding,
            )

        else:

            # Metadata changed but content did not.
            # Update Qdrant payload as well.
            existing_embedding = (
                self.embedding_service.generate_embedding(
                    memory.content
                )
            )

            self.qdrant_service.update_memory(
                memory_id=memory.id,
                user_id=user_id,
                content=memory.content,
                memory_type=memory.memory_type,
                embedding=existing_embedding,
            )

        return memory

    # =========================================================
    # DELETE MEMORY
    # =========================================================

    def delete_memory(
        self,
        user_id: int,
        memory_id: int,
    ):
        """
        Delete memory from both Qdrant and PostgreSQL.
        """

        memory = self.get_memory(
            user_id=user_id,
            memory_id=memory_id,
        )

        if memory is None:
            return False

        # Delete vector first
        self.qdrant_service.delete_memory(
            memory_id=memory.id
        )

        # Delete database record
        self.db.delete(memory)
        self.db.commit()

        return True

    # =========================================================
    # SEMANTIC MEMORY SEARCH
    # =========================================================

    def search_memories(
        self,
        user_id: int,
        query: str,
        top_k: int = 5,
        track_access: bool = True,
        similarity_threshold: float = 0.45,
    ):
        """
        Search relevant memories using semantic similarity.

        Memories below the similarity threshold are ignored.

        track_access=True:
            Used when memory is actually retrieved for answering
            a user query.

        track_access=False:
            Used internally for duplicate detection.
        """

        # ---------------------------------------------------------
        # 1. GENERATE QUERY EMBEDDING
        # ---------------------------------------------------------

        query_embedding = (
            self.embedding_service.generate_embedding(
                query
            )
        )

        # ---------------------------------------------------------
        # 2. SEARCH QDRANT
        # ---------------------------------------------------------

        results = (
            self.qdrant_service.search_memories(
                query_vector=query_embedding,
                user_id=user_id,
                limit=top_k,
            )
        )

        memories = []

        # ---------------------------------------------------------
        # 3. PROCESS RESULTS
        # ---------------------------------------------------------

        for result in results:

            memory_id = result.get(
                "memory_id"
            )

            if memory_id is None:
                continue

            score = result.get(
                "score",
                0.0,
            )

            # -----------------------------------------------------
            # RELEVANCE FILTER
            # -----------------------------------------------------

            if score < similarity_threshold:
                continue

            # -----------------------------------------------------
            # GET MEMORY FROM POSTGRESQL
            # -----------------------------------------------------

            memory = self.get_memory(
                user_id=user_id,
                memory_id=memory_id,
            )

            if memory is None:
                continue

            # -----------------------------------------------------
            # ACCESS TRACKING
            # -----------------------------------------------------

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

        # ---------------------------------------------------------
        # 4. COMMIT ACCESS TRACKING
        # ---------------------------------------------------------

        if track_access:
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