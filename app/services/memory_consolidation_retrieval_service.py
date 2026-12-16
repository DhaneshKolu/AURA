
import json
import logging

from sqlalchemy.orm import Session

from app.models.memory import Memory

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.models.memory_consolidation_source import (
    MemoryConsolidationSource,
)

from app.memory.constants import (
    MemoryStatus,
    ConsolidationStatus,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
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


class MemoryConsolidationRetrievalService:

    def __init__(self, db: Session):

        self.db = db

    # =============================================
    # STANDARD VALIDATION FAILURE
    # =============================================

    @staticmethod
    def reject(reason: str):

        return {
            "valid": False,
            "reason": reason,
            "source_ids": [],
        }

    # =============================================
    # VALIDATE CURRENT CONSOLIDATION
    # =============================================

    def validate_consolidation(
        self,
        user_id: int,
        consolidation: MemoryConsolidation,
    ):

        if consolidation is None:

            return self.reject(
                "CONSOLIDATION_NOT_FOUND"
            )

        if consolidation.user_id != user_id:

            return self.reject(
                "OWNERSHIP_MISMATCH"
            )

        if (
            consolidation.status
            != ConsolidationStatus.ACTIVE.value
        ):

            return self.reject(
                "INACTIVE_CONSOLIDATION"
            )

        if consolidation.validated_at is None:

            return self.reject(
                "MISSING_VALIDATION_TIMESTAMP"
            )

        if (
            consolidation.generation_method
            != MemoryConsolidationGenerationService
            .GENERATION_METHOD
        ):

            return self.reject(
                "UNSUPPORTED_GENERATION_METHOD"
            )

        if not (
            MemoryConsolidationEligibilityService.MIN_GROUP_SIZE
            <= consolidation.source_count
            <= MemoryConsolidationEligibilityService.MAX_GROUP_SIZE
        ):

            return self.reject(
                "INVALID_SOURCE_COUNT"
            )

        # =========================================
        # 1. VERIFY STORED VALIDATION MANIFEST
        # =========================================

        try:

            manifest = json.loads(
                consolidation.validation_details
            )

        except (TypeError, ValueError):

            return self.reject(
                "INVALID_VALIDATION_MANIFEST"
            )

        if not isinstance(manifest, dict):

            return self.reject(
                "INVALID_VALIDATION_MANIFEST"
            )

        if manifest.get("valid") is not True:

            return self.reject(
                "MISSING_SUCCESSFUL_VALIDATION"
            )

        if (
            manifest.get("validation_method")
            != MemoryConsolidationValidationService
            .VALIDATION_METHOD
        ):

            return self.reject(
                "UNSUPPORTED_VALIDATION_METHOD"
            )

        # =========================================
        # 2. LOAD SOURCE PROVENANCE
        # =========================================

        sources = (
            self.db.query(
                MemoryConsolidationSource
            )
            .filter(
                MemoryConsolidationSource.consolidation_id
                == consolidation.id,

                MemoryConsolidationSource.user_id
                == user_id,
            )
            .order_by(
                MemoryConsolidationSource.source_memory_id
            )
            .populate_existing()
            .all()
        )

        if len(sources) != consolidation.source_count:

            return self.reject(
                "SOURCE_COUNT_MISMATCH"
            )

        source_ids = [
            source.source_memory_id
            for source in sources
        ]

        if len(set(source_ids)) != len(source_ids):

            return self.reject(
                "DUPLICATE_PROVENANCE"
            )

        if manifest.get("source_ids") != source_ids:

            return self.reject(
                "SOURCE_MANIFEST_MISMATCH"
            )

        source_hashes = {
            source.source_memory_id:
                source.source_content_hash
            for source in sources
        }

        manifest_hashes = {
            str(source_id): fingerprint
            for source_id, fingerprint
            in source_hashes.items()
        }

        if (
            manifest.get("source_hashes")
            != manifest_hashes
        ):

            return self.reject(
                "FINGERPRINT_MANIFEST_MISMATCH"
            )

        # =========================================
        # 3. LOAD CURRENT SOURCE MEMORIES
        # =========================================

        memories = (
            self.db.query(Memory)
            .filter(
                Memory.user_id == user_id,

                Memory.id.in_(source_ids),
            )
            .order_by(Memory.id)
            .populate_existing()
            .all()
        )

        if [
            memory.id
            for memory in memories
        ] != source_ids:

            return self.reject(
                "MISSING_SOURCE_MEMORY"
            )

        # =========================================
        # 4. VERIFY SOURCE LIFECYCLE AND CONTENT
        # =========================================

        for memory in memories:

            if memory.user_id != user_id:

                return self.reject(
                    "SOURCE_OWNERSHIP_MISMATCH"
                )

            if memory.status != MemoryStatus.ACTIVE.value:

                return self.reject(
                    "INACTIVE_SOURCE_MEMORY"
                )

            if (
                memory.memory_type
                != consolidation.memory_type
            ):

                return self.reject(
                    "SOURCE_TYPE_CHANGED"
                )

            try:

                fingerprint = (
                    MemorySourceFingerprint
                    .from_memory(memory)
                )

            except (TypeError, ValueError):

                return self.reject(
                    "INVALID_SOURCE_CONTENT"
                )

            if fingerprint != source_hashes[memory.id]:

                return self.reject(
                    "SOURCE_CONTENT_CHANGED"
                )

        # =========================================
        # 5. REVALIDATE INFORMATION PRESERVATION
        # =========================================

        generated = {
            "success": True,

            "content": consolidation.content,

            "memory_type": consolidation.memory_type,

            "source_ids": source_ids,

            "source_hashes": source_hashes,

            "generation_method":
                consolidation.generation_method,
        }

        validation = (
            MemoryConsolidationValidationService
            .validate(
                user_id=user_id,
                memories=memories,
                generated=generated,
            )
        )

        if not validation["valid"]:

            return self.reject(
                validation["reason"]
            )

        return {
            "valid": True,
            "reason": "REVALIDATION_PASSED",
            "source_ids": source_ids,
            "source_hashes": source_hashes,
        }

    # =============================================
    # FIND RETRIEVAL CANDIDATES
    # =============================================

    def get_candidates(
        self,
        user_id: int,
        source_ids: list[int],
    ):

        if not source_ids:

            return []

        dependent_rows = (
            self.db.query(
                MemoryConsolidationSource.consolidation_id
            )
            .filter(
                MemoryConsolidationSource.user_id
                == user_id,

                MemoryConsolidationSource.source_memory_id
                .in_(source_ids),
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

        return (
            self.db.query(MemoryConsolidation)
            .filter(
                MemoryConsolidation.user_id
                == user_id,

                MemoryConsolidation.status
                == ConsolidationStatus.ACTIVE.value,

                MemoryConsolidation.id
                .in_(consolidation_ids),

                MemoryConsolidation.source_count
                <= len(source_ids),
            )
            .order_by(
                MemoryConsolidation.source_count.desc(),
                MemoryConsolidation.id,
            )
            .populate_existing()
            .all()
        )

    # =============================================
    # CONTEXT SIZE ESTIMATION
    # =============================================

    @staticmethod
    def estimate_size(content: str) -> int:

        # Word count proxy.
        # Not an actual LLM tokenizer.

        return len(content.split())

    # =============================================
    # OPTIMIZE RETRIEVED MEMORY CONTEXT
    # =============================================

    def optimize_context(
        self,
        user_id: int,
        retrieved: list[dict],
    ):

        before_size = sum(
            self.estimate_size(item["content"])
            for item in retrieved
        )

        metadata = {
            "original_count": len(retrieved),
            "optimized_count": len(retrieved),
            "consolidations_used": 0,
            "original_word_count": before_size,
            "optimized_word_count": before_size,
            "word_reduction_percentage": 0.0,
        }

        if len(retrieved) < 2:

            return retrieved, metadata

        by_id = {
            item["id"]: item
            for item in retrieved
        }

        if len(by_id) != len(retrieved):

            return retrieved, metadata

        candidates = self.get_candidates(
            user_id=user_id,
            source_ids=list(by_id),
        )

        consumed_ids = set()

        replacements = {}

        positions = {
            item["id"]: index
            for index, item
            in enumerate(retrieved)
        }

        for consolidation in candidates:

            validation = self.validate_consolidation(
                user_id=user_id,
                consolidation=consolidation,
            )

            if not validation["valid"]:

                logger.info(
                    "[CONSOLIDATION RETRIEVAL] "
                    "Skipped | id=%s | reason=%s",

                    consolidation.id,
                    validation["reason"],
                )

                continue

            source_ids = validation["source_ids"]

            source_set = set(source_ids)

            # Never expand beyond retrieved sources.

            if not source_set.issubset(by_id):

                continue

            # Prevent overlapping replacements.

            if source_set.intersection(consumed_ids):

                continue

            originals = [
                by_id[source_id]
                for source_id in source_ids
            ]
            

            try:

                retrieved_hashes = {
                    item["id"]: MemorySourceFingerprint.generate(
                        content=item["content"],
                        memory_type=item["memory_type"],
                    )
                    for item in originals
                }

            except (KeyError, TypeError, ValueError):

                continue

            if retrieved_hashes != validation.get("source_hashes"):

                logger.warning(
                    "[CONSOLIDATION RETRIEVAL] "
                    "Retrieved source snapshot mismatch "
                    "| consolidation_id=%s",
                    consolidation.id,
                )

                continue

            original_size = sum(
                self.estimate_size(item["content"])
                for item in originals
            )

            consolidated_size = self.estimate_size(
                consolidation.content
            )

            if consolidated_size >= original_size:

                continue

            # Preserve the earliest source position.

            anchor_id = min(
                source_ids,
                key=lambda source_id:
                    positions[source_id],
            )

            scores = [
                item["score"]
                for item in originals
                if item.get("score") is not None
            ]

            replacements[anchor_id] = {
                "id": anchor_id,

                "content": consolidation.content,

                "memory_type":
                    consolidation.memory_type,

                "importance_score": max(
                    item["importance_score"]
                    for item in originals
                ),

                "access_count": sum(
                    item["access_count"]
                    for item in originals
                ),

                "score": max(scores)
                if scores else None,

                "is_consolidated": True,

                "consolidation_id":
                    consolidation.id,

                "source_memory_ids": source_ids,
            }

            consumed_ids.update(source_set)

        optimized = []

        for item in retrieved:

            memory_id = item["id"]

            if memory_id in replacements:

                optimized.append(
                    replacements[memory_id]
                )

            elif memory_id not in consumed_ids:

                optimized.append(item)

        after_size = sum(
            self.estimate_size(item["content"])
            for item in optimized
        )

        reduction = (
            (before_size - after_size)
            / before_size * 100
            if before_size else 0.0
        )

        metadata.update({
            "optimized_count": len(optimized),

            "consolidations_used":
                len(replacements),

            "optimized_word_count": after_size,

            "word_reduction_percentage":
                round(reduction, 4),
        })

        return optimized, metadata
