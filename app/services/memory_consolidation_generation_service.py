
from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
)


class MemoryConsolidationGenerationService:

    GENERATION_METHOD = "DETERMINISTIC_V1"

    @staticmethod
    def format_purposes(
        purposes: list[str],
    ) -> str:

        if not purposes:
            return ""

        if len(purposes) == 1:
            return purposes[0]

        if len(purposes) == 2:

            return (
                f"{purposes[0]} "
                f"and {purposes[1]}"
            )

        return (
            ", ".join(purposes[:-1])
            + ", and "
            + purposes[-1]
        )

    @classmethod
    def generate(
        cls,
        user_id: int,
        memories: list,
    ):

        # =========================================
        # 1. VERIFY GROUP ELIGIBILITY
        # =========================================

        eligibility = (
            MemoryConsolidationEligibilityService
            .evaluate(
                user_id=user_id,
                memories=memories,
            )
        )

        if not eligibility["eligible"]:

            return {
                "success": False,
                "reason": eligibility["reason"],
                "content": None,
                "memory_type": None,
                "source_ids": [],
                "source_hashes": {},
                "generation_method": None,
            }

        # =========================================
        # 2. ESTABLISH DETERMINISTIC ORDER
        # =========================================

        ordered_memories = sorted(
            memories,
            key=lambda memory: memory.id,
        )

        topic = eligibility["shared_topic"]

        purposes = []

        source_hashes = {}

        currently = False

        activities = set()

        # =========================================
        # 3. EXTRACT STRUCTURED SOURCE KNOWLEDGE
        # =========================================

        for memory in ordered_memories:

            parsed = (
                MemoryConsolidationEligibilityService
                .parse_learning(
                    memory.content
                )
            )

            normalized = (
                MemoryConsolidationEligibilityService
                .normalize(
                    memory.content
                )
            )

            if normalized.startswith(
                "I am currently "
            ):

                currently = True

            activity_text = normalized.removeprefix(
                "I am "
            ).removeprefix(
                "currently "
            )

            activity = activity_text.split(
                " ",
                1,
            )[0]

            activities.add(activity)

            purpose = parsed["purpose"]

            if (
                purpose is not None
                and purpose not in purposes
            ):

                purposes.append(purpose)

            source_hashes[memory.id] = (
                MemorySourceFingerprint
                .from_memory(memory)
            )

        # =========================================
        # 4. PRESERVE MIXED ACTIVITY WORDING
        # =========================================

        # Learning and studying are closely related,
        # but not necessarily identical assertions.
        # Reject mixed activities for this baseline.

        if len(activities) != 1:

            return {
                "success": False,
                "reason": "MIXED_LEARNING_ACTIVITIES",
                "content": None,
                "memory_type": None,
                "source_ids": [],
                "source_hashes": {},
                "generation_method": None,
            }

        activity = next(iter(activities))

        # =========================================
        # 5. GENERATE CONSOLIDATED CONTENT
        # =========================================

        prefix = "I am"

        if currently:

            prefix += " currently"

        content = (
            f"{prefix} {activity} {topic}"
        )

        formatted_purposes = (
            cls.format_purposes(purposes)
        )

        if formatted_purposes:

            content += (
                f" for {formatted_purposes}"
            )

        content += "."

        # =========================================
        # 6. RETURN GENERATED KNOWLEDGE
        # =========================================

        return {
            "success": True,
            "reason": "GENERATION_COMPLETED",
            "content": content,
            "memory_type": eligibility["memory_type"],
            "source_ids": eligibility["source_ids"],
            "source_hashes": source_hashes,
            "generation_method": cls.GENERATION_METHOD,
        }
