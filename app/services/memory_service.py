from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.memory import Memory
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService


class MemoryService:

    def __init__(self, db: Session):
        self.db = db
        self.embedding_service = EmbeddingService()
        self.qdrant_service = QdrantService()

        # Make sure the memory collection exists
        self.qdrant_service.create_memory_collection()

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
        """
        Create a persistent memory.

        Before creating a new memory, perform a basic
        semantic duplicate check for the same user.
        """

        # ---------------------------------------------------------
        # BASIC DUPLICATE CHECK
        # ---------------------------------------------------------

        existing_memories = self.search_memories(
            user_id=user_id,
            query=content,
            top_k=1,
            track_access=False,
        )

        if existing_memories:

            best_match = existing_memories[0]

            similarity_score = best_match["score"]

            # Basic duplicate threshold.
            #
            # This is intentionally simple for Phase 5.
            # Advanced semantic consolidation belongs to Semester 2.

            if similarity_score >= 0.90:
                return best_match["memory"]

        # ---------------------------------------------------------
        # CREATE NEW MEMORY
        # ---------------------------------------------------------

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

        try:

            embedding = (
                self.embedding_service.generate_embedding(
                    content
                )
            )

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