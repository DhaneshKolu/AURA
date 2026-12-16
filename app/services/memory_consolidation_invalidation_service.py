
import logging

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.models.memory_consolidation_source import (
    MemoryConsolidationSource,
)

from app.memory.constants import (
    ConsolidationStatus,
)


logger = logging.getLogger(__name__)


class MemoryConsolidationInvalidationService:

    def __init__(self, db: Session):

        self.db = db

    def invalidate_by_source(
        self,
        user_id: int,
        source_memory_id: int,
        reason: str,
    ) -> list[int]:

        return self.invalidate_by_sources(
            user_id=user_id,
            source_memory_ids=[source_memory_id],
            reason=reason,
        )

    def invalidate_by_sources(
        self,
        user_id: int,
        source_memory_ids: list[int],
        reason: str,
    ) -> list[int]:

        if type(user_id) is not int or user_id <= 0:

            raise ValueError("Invalid user ID")

        if not isinstance(source_memory_ids, list):

            raise ValueError("Invalid source IDs")

        if any(
            type(source_id) is not int
            or source_id <= 0
            for source_id in source_memory_ids
        ):

            raise ValueError("Invalid source ID")

        if not isinstance(reason, str) or not reason.strip():

            raise ValueError("Invalid invalidation reason")

        if not source_memory_ids:

            return []

        source_memory_ids = sorted(
            set(source_memory_ids)
        )

        # =========================================
        # 1. FIND DEPENDENT CONSOLIDATIONS
        # =========================================

        dependent_ids = (
            self.db.query(
                MemoryConsolidationSource.consolidation_id
            )
            .filter(
                MemoryConsolidationSource.user_id
                == user_id,

                MemoryConsolidationSource.source_memory_id
                .in_(source_memory_ids),
            )
            .distinct()
            .all()
        )

        consolidation_ids = [
            row[0]
            for row in dependent_ids
        ]

        if not consolidation_ids:

            return []

        # =========================================
        # 2. LOCK ACTIVE CONSOLIDATIONS
        # =========================================

        consolidations = (
            self.db.query(MemoryConsolidation)
            .filter(
                MemoryConsolidation.user_id
                == user_id,

                MemoryConsolidation.id
                .in_(consolidation_ids),

                MemoryConsolidation.status
                == ConsolidationStatus.ACTIVE.value,
            )
            .order_by(MemoryConsolidation.id)
            .populate_existing()
            .with_for_update()
            .all()
        )

        invalidated_ids = []

        now = datetime.now(timezone.utc)

        # =========================================
        # 3. INVALIDATE DEPENDENT KNOWLEDGE
        # =========================================

        for consolidation in consolidations:

            if consolidation.user_id != user_id:

                continue

            if (
                consolidation.status
                != ConsolidationStatus.ACTIVE.value
            ):

                continue

            consolidation.status = (
                ConsolidationStatus.INVALIDATED.value
            )

            consolidation.invalidated_at = now

            consolidation.invalidation_reason = (
                reason.strip()
            )

            consolidation.updated_at = now

            invalidated_ids.append(
                consolidation.id
            )

        if invalidated_ids:

            self.db.flush()

            logger.info(
                "[CONSOLIDATION INVALIDATION STAGED] "
                "user_id=%s | sources=%s "
                "| consolidations=%s | reason=%s",

                user_id,
                source_memory_ids,
                invalidated_ids,
                reason,
            )

        # Caller owns the transaction.
        # Do not commit or roll back here.

        return invalidated_ids

    def purge_by_source(
        self,
        user_id: int,
        source_memory_id: int,
    ) -> list[int]:

        if type(user_id) is not int or user_id <= 0:

            raise ValueError("Invalid user ID")

        if (
            type(source_memory_id) is not int
            or source_memory_id <= 0
        ):

            raise ValueError("Invalid source ID")

        dependent_rows = (
            self.db.query(
                MemoryConsolidationSource.consolidation_id
            )
            .filter(
                MemoryConsolidationSource.user_id
                == user_id,

                MemoryConsolidationSource.source_memory_id
                == source_memory_id,
            )
            .distinct()
            .all()
        )

        consolidation_ids = [
            row[0]
            for row in dependent_rows
        ]

        if not consolidation_ids:

            return []

        consolidations = (
            self.db.query(MemoryConsolidation)
            .filter(
                MemoryConsolidation.user_id
                == user_id,

                MemoryConsolidation.id
                .in_(consolidation_ids),
            )
            .order_by(MemoryConsolidation.id)
            .populate_existing()
            .with_for_update()
            .all()
        )

        purged_ids = []

        for consolidation in consolidations:

            if consolidation.user_id != user_id:

                continue

            purged_ids.append(consolidation.id)

            self.db.delete(consolidation)

        if purged_ids:

            self.db.flush()

        return purged_ids
