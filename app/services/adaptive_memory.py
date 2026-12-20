"""Read-time policy. Never use retrieval priority to approve writes or deletion."""

import heapq
import math
import re
from datetime import datetime, timezone

from app.memory.constants import MemoryStatus

MIN_SIMILARITY = 0.45
HALF_LIFE_DAYS = 30
MAX_RESULTS = 20


def utc(value: datetime) -> datetime:
    # SQLite returns naive timestamps for UTC columns in the offline evaluation.
    return (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    )


def age_days(value: datetime, now: datetime) -> float:
    return max(0.0, (utc(now) - utc(value)).total_seconds() / 86400)


def priority(memory, now: datetime, similarity: float | None = None) -> float:
    """Bound every signal. Retrieval alone cannot confirm or refresh a fact."""
    importance = memory.importance_score
    importance = min(1.0, max(0.0, importance)) if math.isfinite(importance) else 0.0
    age = age_days(memory.last_confirmed_at or memory.created_at, now)
    recency = 2 ** (-age / HALF_LIFE_DAYS)
    confirmations = max(0, memory.confirmation_count - 1)
    accesses = max(0, memory.access_count)
    metadata = (
        0.4 * importance
        + 0.3 * recency
        + 0.2 * confirmations / (confirmations + 3)
        + 0.1 * accesses / (accesses + 5)
    )
    if similarity is None:
        return metadata
    return 0.8 * min(1.0, max(0.0, similarity)) + 0.2 * metadata


def archive_suggested(memory, now: datetime, review_days=180) -> bool:
    """A review hint only. Protect goals, high importance and repeated assertions."""
    last_activity = max(
        utc(t)
        for t in (
            memory.created_at,
            memory.last_confirmed_at,
            memory.last_accessed_at,
            memory.updated_at,
        )
        if t is not None
    )
    return (
        memory.status == MemoryStatus.ACTIVE.value
        and memory.memory_type != "GOAL"
        and memory.confirmation_count == 1
        and memory.importance_score < 0.5
        and age_days(last_activity, now) >= review_days
    )


def terms(text):
    return set(re.findall(r"[\w+#-]+", text.casefold()))


# Do not let the words announcing the category dominate a focused question.
GENERIC = terms(
    "what do i prefer my preference preferences preferred like for is are the in on a "
    "am currently learning studying skills technologies know have about me remember "
    "can you tell which language programming use languages goals career goal projects "
    "project working interests interested facts and of to where did that"
)


def select(
    candidates,
    *,
    user_id,
    query,
    category,
    top_k,
    now,
    adaptive,
    budget=None,
    capacity=None,
):
    """Return serialized originals in rank order. A null category means vector search."""
    ranked = []
    focus = terms(query) - GENERIC if category else set()
    seen = set()
    for item in candidates:
        memory, score = item["memory"], item["score"]
        if (
            memory.user_id != user_id
            or memory.status != MemoryStatus.ACTIVE.value
            or memory.id in seen
            or not memory.content.strip()
        ):
            continue
        if category:
            if category != "PROFILE" and memory.memory_type != category:
                continue
        elif score is None or not math.isfinite(score) or score < MIN_SIMILARITY:
            continue
        seen.add(memory.id)
        weight = priority(memory, now, score) if adaptive else 0.0
        if adaptive and focus:
            overlap = len(focus & terms(memory.content)) / len(focus)
            weight = 0.8 * overlap + 0.2 * weight
        if capacity is None:
            ranked.append((weight, memory, score))
        else:
            entry = (weight, utc(memory.created_at), memory.id, memory, score)
            if len(ranked) < capacity:
                heapq.heappush(ranked, entry)
            else:
                heapq.heappushpop(ranked, entry)

    if capacity is not None:
        ranked = [(weight, memory, score) for weight, _, _, memory, score in ranked]

    if adaptive:
        ranked.sort(key=lambda x: (x[0], utc(x[1].created_at), x[1].id), reverse=True)

    selected = []
    used = 0
    for weight, memory, score in ranked:
        if len(selected) >= min(top_k, MAX_RESULTS):
            break
        # Reserve the full rendered user-memory section, including bullets.
        cost = len(memory.content) + 2 + (1 if selected else len("USER MEMORY:\n\n"))
        if budget is not None and used + cost > budget:
            continue
        used += cost
        selected.append(
            {
                "id": memory.id,
                "content": memory.content,
                "memory_type": memory.memory_type,
                "importance_score": memory.importance_score,
                "access_count": memory.access_count,
                "score": score,
                "priority": round(weight, 6) if adaptive else None,
                "confirmation_count": memory.confirmation_count,
                "status": memory.status,
            }
        )
    return selected
