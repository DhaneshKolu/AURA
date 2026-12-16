
import math
import logging

from typing import TYPE_CHECKING

from app.memory.constants import MemoryStatus


if TYPE_CHECKING:
    from app.services.memory_service import MemoryService


logger = logging.getLogger("uvicorn.error")


class MemoryConsolidationCandidateService:

    DEFAULT_TOP_K = 5

    DEFAULT_SIMILARITY_THRESHOLD = 0.65

    def __init__(
        self,
        memory_service: "MemoryService",
    ):

        self.memory_service = memory_service

    def select_candidates(
        self,
        user_id: int,
        anchor_memory_id: int,
        top_k: int = DEFAULT_TOP_K,
        similarity_threshold: float = (
            DEFAULT_SIMILARITY_THRESHOLD
        ),
    ):

        # =============================================
        # 1. VALIDATE INPUT
        # =============================================

        if top_k <= 0:
            return []

        if (
            not math.isfinite(similarity_threshold)
            or not -1 <= similarity_threshold <= 1
        ):
            raise ValueError(
                "Invalid similarity threshold"
            )

        # =============================================
        # 2. RETRIEVE ANCHOR MEMORY
        # =============================================

        anchor = self.memory_service.get_memory(
            user_id=user_id,
            memory_id=anchor_memory_id,
        )

        if anchor is None:
            return []

        self.memory_service.db.refresh(anchor)

        if anchor.user_id != user_id:
            return []

        if anchor.status != MemoryStatus.ACTIVE.value:
            return []

        if not anchor.content.strip():
            return []

        # =============================================
        # 3. FILTER ELIGIBLE MEMORY IDS
        # =============================================

        active_memories = (
            self.memory_service.get_active_memories(
                user_id=user_id,
                memory_type=anchor.memory_type,
            )
        )

        allowed_memory_ids = sorted({
            memory.id
            for memory in active_memories
            if (
                memory.id != anchor.id
                and memory.user_id == user_id
                and memory.memory_type == anchor.memory_type
                and memory.status == MemoryStatus.ACTIVE.value
            )
        })

        if not allowed_memory_ids:
            return []

        allowed_ids = set(allowed_memory_ids)

        # =============================================
        # 4. GENERATE ANCHOR EMBEDDING
        # =============================================

        embedding = (
            self.memory_service.embedding_service
            .generate_embedding(anchor.content)
        )

        # =============================================
        # 5. SEARCH ELIGIBLE QDRANT VECTORS
        # =============================================

        results = (
            self.memory_service.qdrant_service
            .search_memories(
                query_vector=embedding,
                user_id=user_id,
                limit=min(
                    top_k,
                    len(allowed_memory_ids),
                ),
                allowed_memory_ids=allowed_memory_ids,
            )
        )

        candidates = {}

        # =============================================
        # 6. VALIDATE SEARCH RESULTS
        # =============================================

        for result in results:

            memory_id = result.get("memory_id")

            score = result.get("score")

            if memory_id not in allowed_ids:
                continue

            if not isinstance(score, (int, float)):
                continue

            if not math.isfinite(score):
                continue

            if score < similarity_threshold:
                continue

            memory = self.memory_service.get_memory(
                user_id=user_id,
                memory_id=memory_id,
            )

            if memory is None:
                continue

            self.memory_service.db.refresh(memory)

            if memory.user_id != user_id:
                continue

            if memory.id != memory_id:
                continue

            if memory.id == anchor.id:
                continue

            if memory.status != MemoryStatus.ACTIVE.value:
                continue

            if memory.memory_type != anchor.memory_type:
                continue

            if not memory.content.strip():
                continue

            # =========================================
            # 7. REMOVE DUPLICATE CANDIDATES
            # =========================================

            previous = candidates.get(memory.id)

            if (
                previous is None
                or score > previous["score"]
            ):

                candidates[memory.id] = {
                    "memory": memory,
                    "score": score,
                }

        # =============================================
        # 8. RANK CANDIDATES
        # =============================================

        ranked_candidates = sorted(
            candidates.values(),
            key=lambda candidate: (
                -candidate["score"],
                candidate["memory"].id,
            ),
        )[:top_k]

        logger.info(
            "[CONSOLIDATION CANDIDATES] "
            "user_id=%s | anchor_id=%s "
            "| eligible=%s | selected=%s",
            user_id,
            anchor_memory_id,
            len(allowed_memory_ids),
            len(ranked_candidates),
        )

        return ranked_candidates
