
class MemoryTemporalService:

    @staticmethod
    def can_reuse(
        user_id: int,
        candidate,
        latest_memory,
    ) -> bool:

        if candidate is None:
            return False

        if latest_memory is None:
            return False

        if candidate.user_id != user_id:
            return False

        if latest_memory.user_id != user_id:
            return False

        # Conservative policy:
        # Only reuse the latest stored assertion.

        return candidate.id == latest_memory.id
