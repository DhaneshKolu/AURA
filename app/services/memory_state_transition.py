
from datetime import datetime, timezone

from app.memory.constants import MemoryStatus
from app.services.adaptive_memory import utc

from app.services.memory_conflict_resolution import (
    MemoryConflictResolutionService,
)

from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)


class MemoryStateTransitionService:

    @staticmethod
    def can_supersede(
        existing_memory,
        replacement_memory,
    ) -> bool:

        if existing_memory is None:
            return False

        if replacement_memory is None:
            return False

        if existing_memory.id is None:
            return False

        if replacement_memory.id is None:
            return False

        # Prevent self-supersession.

        if existing_memory.id == replacement_memory.id:
            return False

        # Prevent cross-user state transitions.

        if (
            existing_memory.user_id
            != replacement_memory.user_id
        ):
            return False

        # Only active memories can participate.

        if (
            existing_memory.status
            != MemoryStatus.ACTIVE.value
        ):
            return False

        if (
            replacement_memory.status
            != MemoryStatus.ACTIVE.value
        ):
            return False

        if existing_memory.superseded_by_id is not None:
            return False

        if replacement_memory.superseded_by_id is not None:
            return False

        # Validate chronological ordering.

        if existing_memory.created_at is None:
            return False

        if replacement_memory.created_at is None:
            return False

        if (
            utc(replacement_memory.created_at),
            replacement_memory.id,
        ) <= (
            utc(existing_memory.created_at),
            existing_memory.id,
        ):
            return False

        # Independently verify the conflict.

        return MemoryConflictResolutionService.verify(
            existing_content=existing_memory.content,
            incoming_content=replacement_memory.content,
            existing_type=existing_memory.memory_type,
            incoming_type=replacement_memory.memory_type,
        )

    @classmethod
    def supersede(
        cls,
        existing_memory,
        replacement_memory,
    ) -> bool:

        if not cls.can_supersede(
            existing_memory,
            replacement_memory,
        ):
            return False

        existing_memory.status = (
            MemoryStatus.SUPERSEDED.value
        )

        existing_memory.superseded_by_id = (
            replacement_memory.id
        )

        existing_memory.superseded_at = (
            datetime.now(timezone.utc)
        )

        return True

    @staticmethod
    def confirm(
        memory,
        user_id: int,
        incoming_content: str,
        incoming_type: str,
    ) -> bool:

        if memory is None:
            return False

        if memory.user_id != user_id:
            return False

        if memory.status != MemoryStatus.ACTIVE.value:
            return False

        if memory.superseded_by_id is not None:
            return False

        if not MemoryDuplicateVerificationService.verify(
            existing_content=memory.content,
            incoming_content=incoming_content,
            existing_type=memory.memory_type,
            incoming_type=incoming_type,
        ):
            return False

        memory.confirmation_count += 1

        memory.last_confirmed_at = (
            datetime.now(timezone.utc)
        )

        return True
