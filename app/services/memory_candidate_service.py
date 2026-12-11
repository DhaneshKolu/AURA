
import math
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.memory_service import MemoryService


logger = logging.getLogger("uvicorn.error")


class MemoryCandidateService:

    DEFAULT_TOP_K = 5
    DEFAULT_SIMILARITY_THRESHOLD = 0.40

    def __init__(self, memory_service: "MemoryService"):

        self.memory_service = memory_service

    def select_candidates(
        self,
        user_id: int,
        content: str,
        top_k: int = DEFAULT_TOP_K,
        similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    ):

        if not isinstance(content, str) or not content.strip():
            return []

        if top_k <= 0:
            return []

        if (
            not math.isfinite(similarity_threshold)
            or not -1 <= similarity_threshold <= 1
        ):
            raise ValueError("Invalid similarity threshold")

        results = self.memory_service.search_memories(
            user_id=user_id,
            query=content,
            top_k=top_k,
            track_access=False,
            similarity_threshold=similarity_threshold,
        )

        candidates = {}

        for result in results:

            memory = result.get("memory")
            score = result.get("score")

            if memory is None:
                continue

            if memory.user_id != user_id:
                continue

            if not isinstance(score, (int, float)):
                continue

            if not math.isfinite(score):
                continue

            if score < similarity_threshold:
                continue

            previous = candidates.get(memory.id)

            if previous is None or score > previous["score"]:

                candidates[memory.id] = {
                    "memory": memory,
                    "score": score,
                }

        ranked_candidates = sorted(
            candidates.values(),
            key=lambda candidate: (
                -candidate["score"],
                candidate["memory"].id,
            ),
        )[:top_k]

        logger.info(
            "[MEMORY CANDIDATES] user_id=%s | count=%s",
            user_id,
            len(ranked_candidates),
        )

        return ranked_candidates
