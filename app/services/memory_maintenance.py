"""Owner-controlled lifecycle changes and bounded event-driven consolidation."""

from itertools import combinations

from app.memory.constants import MemoryStatus
from app.services.knowledge_evolution import relationship
from app.services.memory_conflict_resolution import MemoryConflictResolutionService
from app.services.memory_consolidation_candidate_service import (
    MemoryConsolidationCandidateService,
)
from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService as Eligibility,
)
from app.services.memory_consolidation_invalidation_service import (
    MemoryConsolidationInvalidationService,
)
from app.services.memory_consolidation_service import MemoryConsolidationService
from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)
from app.services.memory_service import MemoryService


class InvalidTransition(ValueError):
    pass


def change_archive(db, user_id, memory_id, *, archive):
    service = MemoryService(db)
    expected, target = (MemoryStatus.ACTIVE.value, MemoryStatus.ARCHIVED.value)
    if not archive:
        expected, target = target, expected
    try:
        memory = service.get_locked_memory(user_id, memory_id)
        if memory is None:
            db.rollback()
            return None
        if (
            memory.status != expected
            or memory.superseded_by_id is not None
            or memory.superseded_at
        ):
            raise InvalidTransition(
                "Only active memories can be archived and only archived memories restored."
            )
        if archive:
            MemoryConsolidationInvalidationService(db).invalidate_by_source(
                user_id=user_id,
                source_memory_id=memory_id,
                reason="SOURCE_ARCHIVED",
            )
        else:
            kind = memory.memory_type
            for peer in service.get_active_memories(user_id, kind, lock=True):
                if (
                    relationship(kind, peer.content, memory.content) == "review"
                    or MemoryDuplicateVerificationService.verify(
                        peer.content, memory.content, kind, kind
                    )
                    or MemoryConflictResolutionService.verify(
                        peer.content, memory.content, kind, kind
                    )
                    or MemoryConflictResolutionService.verify(
                        memory.content, peer.content, kind, kind
                    )
                ):
                    raise InvalidTransition(
                        "Review the active duplicate or conflicting memory before restoring."
                    )
        memory.status = target
        db.commit()
        return memory
    except Exception:
        db.rollback()
        raise


def consolidate_anchor(db, user_id, memory_id):
    """Try the largest eligible group around this write. Never change the originals."""
    service = MemoryService(db)
    anchor = service.get_memory(user_id, memory_id)
    if (
        anchor is None
        or anchor.status != MemoryStatus.ACTIVE.value
        or anchor.memory_type not in Eligibility.SUPPORTED_TYPES
        or not Eligibility.parse_learning(anchor.content)
    ):
        return "SKIP"
    candidates = MemoryConsolidationCandidateService(service).select_candidates(
        user_id=user_id,
        anchor_memory_id=memory_id,
    )
    peers = [item["memory"] for item in candidates]
    writer = MemoryConsolidationService(db)
    for size in range(min(len(peers), Eligibility.MAX_GROUP_SIZE - 1), 0, -1):
        for group in combinations(peers, size):
            plan = Eligibility.evaluate(user_id, [anchor, *group])
            if not plan["eligible"]:
                continue
            # The writer locks and validates the current sources again. Repeated
            # deliveries reuse matching provenance under the same user lock.
            result = writer.create_consolidation(user_id, plan["source_ids"])
            if result["success"]:
                return result["action"]
    return "SKIP"
