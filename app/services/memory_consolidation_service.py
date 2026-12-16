import json
import logging

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.memory import Memory

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.models.memory_consolidation_source import (
    MemoryConsolidationSource,
)

from app.memory.constants import (
    ConsolidationStatus,
)

from app.services.memory_consolidation_generation_service import (
    MemoryConsolidationGenerationService,
)

from app.services.memory_consolidation_validation_service import (
    MemoryConsolidationValidationService,
)

from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)

logger = logging.getLogger(__name__)


class MemoryConsolidationService:

    def __init__(self, db: Session):

        self.db = db

    # =============================================
    # STANDARD REJECTION RESPONSE
    # =============================================

    @staticmethod
    def reject(reason: str):

        return {
            "success": False,
            "action": "REJECT",
            "reason": reason,
            "consolidation_id": None,
            "content": None,
            "source_ids": [],
        }

    # =============================================
    # FIND EXISTING IDENTICAL CONSOLIDATION
    # =============================================

    def find_existing(
        self,
        user_id: int,
        generated: dict,
    ):

        consolidations = (
            self.db.query(MemoryConsolidation)
            .filter(
                MemoryConsolidation.user_id == user_id,
                MemoryConsolidation.status == ConsolidationStatus.ACTIVE.value,
                MemoryConsolidation.memory_type == generated["memory_type"],
                MemoryConsolidation.content == generated["content"],
                MemoryConsolidation.source_count == len(generated["source_ids"]),
                MemoryConsolidation.generation_method == generated["generation_method"],
            )
            .order_by(MemoryConsolidation.id)
            .populate_existing()
            .all()
        )

        for consolidation in consolidations:

            if consolidation.validated_at is None:
                continue

            sources = (
                self.db.query(MemoryConsolidationSource)
                .filter(
                    MemoryConsolidationSource.consolidation_id == consolidation.id,
                    MemoryConsolidationSource.user_id == user_id,
                )
                .populate_existing()
                .all()
            )

            if len(sources) != consolidation.source_count:
                continue

            existing_hashes = {
                source.source_memory_id: source.source_content_hash
                for source in sources
            }

            if existing_hashes != generated["source_hashes"]:
                continue

            try:
                manifest = json.loads(consolidation.validation_details)
            except (TypeError, ValueError):
                continue

            if not isinstance(manifest, dict):
                continue

            if manifest.get("valid") is not True:
                continue

            if (
                manifest.get("validation_method")
                != MemoryConsolidationValidationService.VALIDATION_METHOD
            ):
                continue

            if manifest.get("source_ids") != generated["source_ids"]:
                continue

            expected_hashes = {
                str(source_id): fingerprint
                for source_id, fingerprint in generated["source_hashes"].items()
            }

            if manifest.get("source_hashes") != expected_hashes:
                continue

            return consolidation

        return None

    # =============================================
    # CREATE VALIDATED CONSOLIDATION
    # =============================================

    def create_consolidation(
        self,
        user_id: int,
        source_ids: list[int],
    ):

        # 1. Validate input

        if type(user_id) is not int or user_id <= 0:

            return self.reject("INVALID_USER_ID")

        if not isinstance(source_ids, list):

            return self.reject("INVALID_SOURCE_IDS")

        if not (
            MemoryConsolidationEligibilityService.MIN_GROUP_SIZE
            <= len(source_ids)
            <= MemoryConsolidationEligibilityService.MAX_GROUP_SIZE
        ):

            return self.reject("INVALID_GROUP_SIZE")

        if any(
            type(source_id) is not int or source_id <= 0 for source_id in source_ids
        ):

            return self.reject("INVALID_SOURCE_ID")

        if len(source_ids) != len(set(source_ids)):

            return self.reject("DUPLICATE_SOURCE_ID")

        source_ids = sorted(source_ids)

        try:

            # =====================================
            # 2. LOCK USER
            # =====================================

            user = (
                self.db.query(User).filter(User.id == user_id).with_for_update().first()
            )

            if user is None:

                self.db.rollback()

                return self.reject("USER_NOT_FOUND")

            # =====================================
            # 3. LOAD AND LOCK SOURCE MEMORIES
            # =====================================

            memories = (
                self.db.query(Memory)
                .filter(
                    Memory.user_id == user_id,
                    Memory.id.in_(source_ids),
                )
                .order_by(Memory.id)
                .populate_existing()
                .with_for_update()
                .all()
            )

            retrieved_ids = [memory.id for memory in memories]

            if retrieved_ids != source_ids:

                self.db.rollback()

                return self.reject("SOURCE_NOT_FOUND_OR_NOT_OWNED")

            # =====================================
            # 4. GENERATE CONSOLIDATED KNOWLEDGE
            # =====================================

            generated = MemoryConsolidationGenerationService.generate(
                user_id=user_id,
                memories=memories,
            )

            if not generated["success"]:

                self.db.rollback()

                return self.reject(generated["reason"])

            # =====================================
            # 5. VALIDATE INFORMATION PRESERVATION
            # =====================================

            validation = MemoryConsolidationValidationService.validate(
                user_id=user_id,
                memories=memories,
                generated=generated,
            )

            if not validation["valid"]:

                self.db.rollback()

                return self.reject(validation["reason"])

            # =====================================
            # 6. PREVENT DUPLICATE CONSOLIDATION
            # =====================================

            existing = self.find_existing(
                user_id=user_id,
                generated=generated,
            )

            if existing is not None:

                result = {
                    "success": True,
                    "action": "REUSE",
                    "reason": "EXISTING_CONSOLIDATION",
                    "consolidation_id": existing.id,
                    "content": existing.content,
                    "source_ids": source_ids,
                }

                self.db.commit()

                return result

            # =====================================
            # 7. CREATE CONSOLIDATION RECORD
            # =====================================

            now = datetime.now(timezone.utc)

            validation_details = {
                **validation,
                "source_ids": source_ids,
                "source_hashes": {
                    str(source_id): fingerprint
                    for source_id, fingerprint in generated["source_hashes"].items()
                },
            }

            consolidation = MemoryConsolidation(
                user_id=user_id,
                content=generated["content"],
                memory_type=generated["memory_type"],
                status=ConsolidationStatus.ACTIVE.value,
                source_count=len(source_ids),
                generation_method=generated["generation_method"],
                validated_at=now,
                validation_details=json.dumps(
                    validation_details,
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            )

            self.db.add(consolidation)

            self.db.flush()

            # =====================================
            # 8. STORE SOURCE PROVENANCE
            # =====================================

            for source_id in source_ids:

                source = MemoryConsolidationSource(
                    consolidation_id=consolidation.id,
                    source_memory_id=source_id,
                    user_id=user_id,
                    source_content_hash=generated["source_hashes"][source_id],
                )

                self.db.add(source)

            self.db.flush()

            result = {
                "success": True,
                "action": "CREATE",
                "reason": "CONSOLIDATION_CREATED",
                "consolidation_id": consolidation.id,
                "content": consolidation.content,
                "source_ids": source_ids,
            }

            # =====================================
            # 9. COMMIT ATOMIC TRANSACTION
            # =====================================

            self.db.commit()

            logger.info(
                "[MEMORY CONSOLIDATION] "
                "user_id=%s | consolidation_id=%s "
                "| source_count=%s | action=CREATE",
                user_id,
                result["consolidation_id"],
                len(source_ids),
            )

            return result

        except Exception:

            self.db.rollback()

            logger.exception(
                "[MEMORY CONSOLIDATION] " "Persistence failed | user_id=%s",
                user_id,
            )

            raise
