
from enum import Enum

from app.services.memory_relationship import (
    MemoryRelationshipService,
)

from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)

from app.services.rule_based_memory_relationship import (
    RuleBasedMemoryRelationship,
)


class MemoryAction(str, Enum):

    CREATE = "CREATE"
    REUSE_CANDIDATE = "REUSE_CANDIDATE"
    REVIEW_CONFLICT = "REVIEW_CONFLICT"


class MemoryDecisionService:

    MAX_RELATIONSHIP_CHECKS = 2

    LLM_SIMILARITY_THRESHOLD = 0.70

    def __init__(self, relationship_service=None):

        self.relationship_service = (
            relationship_service
            if relationship_service is not None
            else MemoryRelationshipService()
        )

    def decide(
        self,
        user_id: int,
        content: str,
        memory_type: str,
        candidates: list,
    ):

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Invalid memory content")

        if not isinstance(memory_type, str) or not memory_type.strip():
            raise ValueError("Invalid memory type")

        valid_candidates = [
            candidate
            for candidate in candidates
            if candidate.get("memory") is not None
            and candidate["memory"].user_id == user_id
        ]

        valid_candidates.sort(
            key=lambda candidate: -candidate["score"]
        )

        relationships = []

        verified_ids = []
        conflict_ids = []

        unresolved = []
        llm_candidates = []
        skipped_ids = []

        rule_checks = 0
        relationship_checks = 0

        # =================================================
        # LEVEL 1: DETERMINISTIC DUPLICATE VERIFICATION
        # =================================================

        for candidate in valid_candidates:

            memory = candidate["memory"]

            verified = (
                MemoryDuplicateVerificationService.verify(
                    existing_content=memory.content,
                    incoming_content=content,
                    existing_type=memory.memory_type,
                    incoming_type=memory_type,
                )
            )

            if verified:

                verified_ids.append(memory.id)

                relationships.append({
                    "memory_id": memory.id,
                    "score": candidate["score"],
                    "relationship": "DUPLICATE",
                    "verified": True,
                    "method": "VERIFICATION",
                })

            else:

                unresolved.append(candidate)

        # =================================================
        # LEVEL 2: RULE-BASED RELATIONSHIP ANALYSIS
        # =================================================

        for candidate in unresolved:

            memory = candidate["memory"]

            rule_checks += 1

            relationship = (
                RuleBasedMemoryRelationship.classify(
                    existing_content=memory.content,
                    incoming_content=content,
                    existing_type=memory.memory_type,
                    incoming_type=memory_type,
                )
            )

            if relationship is not None:

                relationships.append({
                    "memory_id": memory.id,
                    "score": candidate["score"],
                    "relationship": relationship,
                    "verified": False,
                    "method": "RULE",
                })

                if relationship == "CONFLICT":

                    conflict_ids.append(memory.id)

            else:

                llm_candidates.append(candidate)

        # =================================================
        # LEVEL 3: BOUNDED HYBRID CLASSIFICATION
        # =================================================

        for candidate in llm_candidates:

            memory = candidate["memory"]

            # A conflict already establishes the
            # non-destructive review decision.

            if conflict_ids:

                skipped_ids.append(memory.id)

                continue

            # Avoid expensive classification for
            # weakly related candidates.

            if (
                candidate["score"]
                < self.LLM_SIMILARITY_THRESHOLD
            ):

                skipped_ids.append(memory.id)

                continue

            # Enforce classification budget.

            if (
                relationship_checks
                >= self.MAX_RELATIONSHIP_CHECKS
            ):

                skipped_ids.append(memory.id)

                continue

            relationship = (
                self.relationship_service.classify(
                    existing_content=memory.content,
                    incoming_content=content,
                    existing_type=memory.memory_type,
                    incoming_type=memory_type,
                )
            )

            relationship_checks += 1

            relationships.append({
                "memory_id": memory.id,
                "score": candidate["score"],
                "relationship": relationship.value,
                "verified": False,
                "method": "HYBRID",
            })

            if relationship.value == "CONFLICT":

                conflict_ids.append(memory.id)

        # =================================================
        # FINAL NON-DESTRUCTIVE DECISION
        # =================================================

        if conflict_ids:

            action = MemoryAction.REVIEW_CONFLICT

        elif verified_ids:

            action = MemoryAction.REUSE_CANDIDATE

        else:

            action = MemoryAction.CREATE

        return {
            "action": action.value,
            "verified_memory_ids": verified_ids,
            "conflict_memory_ids": conflict_ids,
            "relationships": relationships,
            "relationship_checks": relationship_checks,
            "rule_checks": rule_checks,
            "skipped_memory_ids": skipped_ids,
        }
