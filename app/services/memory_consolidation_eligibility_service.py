
import re
import unicodedata

from itertools import combinations

from app.memory.constants import MemoryStatus

from app.services.memory_conflict_resolution import (
    MemoryConflictResolutionService,
)

from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)


class MemoryConsolidationEligibilityService:

    MIN_GROUP_SIZE = 2

    MAX_GROUP_SIZE = 5

    SUPPORTED_TYPES = {"SKILL"}

    LEARNING_PATTERN = re.compile(
        r"I am (?:currently )?"
        r"(?:learning|studying) "
        r"(?P<topic>[\w-]+)"
        r"(?: for (?P<purpose>[\w-]+"
        r"(?: [\w-]+){0,7}))?"
    )

    UNSAFE_PATTERN = re.compile(
        r"\b("
        r"not|never|no|stopped|finished|completed|"
        r"previously|formerly|used to|instead|"
        r"only|except|without|unlike|"
        r"maybe|might|may|perhaps|possibly|"
        r"if|unless|suppose|imagine|"
        r"but|however|although|and|or"
        r")\b",
        re.IGNORECASE,
    )

    @staticmethod
    def normalize(content: str) -> str:

        content = unicodedata.normalize(
            "NFC",
            content,
        )

        return " ".join(
            content.strip().split()
        ).rstrip(".").strip()

    @classmethod
    def parse_learning(cls, content: str):

        if not isinstance(content, str):
            return None

        content = cls.normalize(content)

        if not content:
            return None

        if cls.UNSAFE_PATTERN.search(content):
            return None

        match = cls.LEARNING_PATTERN.fullmatch(
            content
        )

        if match is None:
            return None

        return {
            "topic": match.group("topic"),
            "purpose": match.group("purpose"),
        }

    @staticmethod
    def reject(reason: str):

        return {
            "eligible": False,
            "reason": reason,
            "memory_type": None,
            "source_ids": [],
            "shared_topic": None,
        }

    @classmethod
    def evaluate(
        cls,
        user_id: int,
        memories: list,
    ):

        # =========================================
        # 1. GROUP SIZE VALIDATION
        # =========================================

        if not isinstance(memories, list):

            return cls.reject("INVALID_GROUP")

        if not (
            cls.MIN_GROUP_SIZE
            <= len(memories)
            <= cls.MAX_GROUP_SIZE
        ):

            return cls.reject(
                "INVALID_GROUP_SIZE"
            )

        source_ids = set()

        memory_types = set()

        # =========================================
        # 2. SOURCE VALIDATION
        # =========================================

        for memory in memories:

            if memory is None:

                return cls.reject(
                    "MISSING_MEMORY"
                )

            if memory.id is None:

                return cls.reject(
                    "INVALID_MEMORY_ID"
                )

            if memory.user_id != user_id:

                return cls.reject(
                    "CROSS_USER_MEMORY"
                )

            if (
                memory.status
                != MemoryStatus.ACTIVE.value
            ):

                return cls.reject(
                    "INACTIVE_MEMORY"
                )

            if memory.id in source_ids:

                return cls.reject(
                    "DUPLICATE_SOURCE_ID"
                )

            if (
                not isinstance(memory.content, str)
                or not memory.content.strip()
            ):

                return cls.reject(
                    "INVALID_CONTENT"
                )

            source_ids.add(memory.id)

            memory_types.add(
                memory.memory_type
            )

        # =========================================
        # 3. MEMORY TYPE VALIDATION
        # =========================================

        if len(memory_types) != 1:

            return cls.reject(
                "MIXED_MEMORY_TYPES"
            )

        memory_type = next(
            iter(memory_types)
        )

        if memory_type not in cls.SUPPORTED_TYPES:

            return cls.reject(
                "UNSUPPORTED_MEMORY_TYPE"
            )

        # =========================================
        # 4. PAIRWISE SAFETY VERIFICATION
        # =========================================

        for first, second in combinations(
            memories,
            2,
        ):

            for existing, incoming in [
                (first, second),
                (second, first),
            ]:

                if MemoryConflictResolutionService.verify(
                    existing_content=existing.content,
                    incoming_content=incoming.content,
                    existing_type=existing.memory_type,
                    incoming_type=incoming.memory_type,
                ):

                    return cls.reject(
                        "VERIFIED_CONFLICT"
                    )

            if MemoryDuplicateVerificationService.verify(
                existing_content=first.content,
                incoming_content=second.content,
                existing_type=first.memory_type,
                incoming_type=second.memory_type,
            ):

                return cls.reject(
                    "VERIFIED_DUPLICATE"
                )

        # =========================================
        # 5. STRUCTURED KNOWLEDGE VERIFICATION
        # =========================================

        parsed_memories = []

        for memory in memories:

            parsed = cls.parse_learning(
                memory.content
            )

            if parsed is None:

                return cls.reject(
                    "UNSUPPORTED_STATEMENT"
                )

            parsed_memories.append(parsed)

        topics = {
            item["topic"]
            for item in parsed_memories
        }

        if len(topics) != 1:

            return cls.reject(
                "DIFFERENT_TOPICS"
            )

        # =========================================
        # 6. INFORMATION GAIN VERIFICATION
        # =========================================

        purposes = [
            item["purpose"]
            for item in parsed_memories
        ]

        if len(set(purposes)) != len(purposes):

            return cls.reject(
                "REDUNDANT_INFORMATION"
            )

        if not any(
            purpose is not None
            for purpose in purposes
        ):

            return cls.reject(
                "NO_ADDITIONAL_INFORMATION"
            )

        # =========================================
        # 7. APPROVE PROPOSED GROUP
        # =========================================

        return {
            "eligible": True,
            "reason": "COMPATIBLE_LEARNING_MEMORIES",
            "memory_type": memory_type,
            "source_ids": sorted(source_ids),
            "shared_topic": next(iter(topics)),
        }
