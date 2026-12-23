"""Shared read path for the agent and semantic search API."""

import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.memory.constants import MemoryStatus
from app.models.memory import Memory
from app.models.user import User
from app.services import adaptive_memory as policy
from app.services.context_service import ContextService
from app.services.memory_allocation import profile
from app.services.memory_consolidation_retrieval_service import (
    MemoryConsolidationRetrievalService,
)
from app.services.memory_service import MemoryService
from app.services.memory_intent import MemoryIntentService
from app.services.personalization import suitable

logger = logging.getLogger(__name__)


class MemoryRecall:
    def __init__(self, db):
        self.db = db
        self.service = MemoryService(db)

    def _track(self, user_id, selected, now):
        if not selected:
            return
        # Lock in a stable order, re-read after ranking and fail closed on a stale snapshot.
        # Memory writers and consolidation also acquire the owner lock first.
        self.db.query(User.id).filter(User.id == user_id).with_for_update().one()
        by_id = {row["id"]: row for row in selected}
        sources = (
            self.db.query(Memory)
            .filter(
                Memory.user_id == user_id,
                Memory.id.in_(by_id),
                Memory.status == MemoryStatus.ACTIVE.value,
            )
            .order_by(Memory.id)
            .populate_existing()
            .with_for_update()
            .all()
        )
        if len(sources) != len(selected):
            raise RuntimeError("Memory availability changed during recall")
        for source in sources:
            row = by_id[source.id]
            if (source.content, source.memory_type) != (
                row["content"],
                row["memory_type"],
            ):
                raise RuntimeError("Memory changed during recall")
            source.access_count += 1
            source.last_accessed_at = now
            row["access_count"] = source.access_count
        self.db.commit()

    def recall(self, user_id, query, top_k, *, category=None, agent=False, focus=None):
        top_k = max(0, min(top_k, policy.MAX_RESULTS))
        adaptive = settings.MEMORY_ADAPTIVE_RANKING
        allocation = None
        if agent and adaptive and settings.MEMORY_DYNAMIC_ALLOCATION:
            allocation = profile(self.db, user_id, query)
            top_k = min(top_k, allocation["depth"])
        count = 0
        if category and allocation:
            pool = self.db.query(Memory).filter_by(user_id=user_id, status="ACTIVE")
            if category != "PROFILE":
                pool = pool.filter_by(memory_type=category)

            def candidates_iter():
                nonlocal count
                for row in pool.yield_per(100):
                    count += 1
                    yield {"memory": row, "score": None}

            candidates = candidates_iter()
        elif category:
            if category == "PROFILE":
                rows = self.service.get_active_memories(user_id)
            else:
                rows = self.service.get_user_memories_by_type(user_id, category)
            candidates = [{"memory": memory, "score": None} for memory in rows]
        else:
            candidates = self.service.recall_candidates(
                user_id=user_id,
                query=query,
                limit=top_k * (3 if adaptive else 1),
                threshold=policy.MIN_SIMILARITY,
            )

        # Broad questions may need more space than a focused semantic lookup.
        budget = None
        if agent:
            budget = (
                allocation["context_chars"]
                if allocation
                else settings.MEMORY_CONTEXT_CHARS
            )
            if adaptive and not category:
                budget = min(budget, max(512, 240 * top_k))
        now = datetime.now(timezone.utc)
        if not (category and allocation):
            count = len(candidates)
        # A proficiency alone is not evidence of a current study activity.
        # Filter before ranking, consolidation and access tracking.
        if category == "SKILL" and MemoryIntentService.is_learning_query(query):
            candidates = (
                item for item in candidates
                if MemoryIntentService.learning_topic(item["memory"].content)
            )
        if focus:
            candidates = (item for item in candidates if suitable(focus, item["memory"]))
            if focus in {"language", "location", "occupation"}:
                top_k = min(top_k, 1)
        data = policy.select(
            candidates,
            user_id=user_id,
            query=query,
            category=category,
            now=now,
            top_k=top_k,
            adaptive=adaptive,
            budget=budget,
            capacity=allocation["capacity"] if allocation else None,
        )
        try:
            self._track(user_id, data, now)
        except Exception:
            self.db.rollback()
            raise
        metadata = {
            "search_mode": "memory_type" if category else "semantic",
            "memory_type": category,
            "adaptive": adaptive,
            "effective_depth": top_k,
            "working_capacity": allocation["capacity"] if allocation else None,
            "candidate_count": count,
            "selected_count": len(data),
            "ranked_source_ids": [row["id"] for row in data],
            "context_budget": budget,
        }
        if agent:
            originals = data
            try:
                data, stats = MemoryConsolidationRetrievalService(
                    self.db
                ).optimize_context(
                    user_id=user_id,
                    retrieved=originals,
                )
                if len(ContextService().build_context(memories=data)) > budget:
                    raise ValueError("Consolidation exceeded context budget")
            except Exception:
                self.db.rollback()
                logger.exception("Consolidation unavailable, using selected sources")
                data = originals
                stats = {
                    "original_count": len(data),
                    "optimized_count": len(data),
                    "consolidations_used": 0,
                    "optimization_failed": True,
                }
            metadata["consolidation"] = stats
            metadata["context_chars"] = len(
                ContextService().build_context(memories=data)
            )
        metadata["result_count"] = len(data)
        return data, metadata
