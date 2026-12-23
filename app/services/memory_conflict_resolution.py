
import re
import unicodedata

from app.services.knowledge_evolution import relationship

from app.services.rule_based_memory_relationship import (
    RuleBasedMemoryRelationship,
)


class MemoryConflictResolutionService:

    UNSAFE_PATTERN = (
        r"\b(?:if|unless|suppose|imagine|"
        r"hypothetically|might|may|maybe|"
        r"perhaps|possibly|considering|"
        r"not sure|but|however|although|"
        r"and|or|instead|except)\b"
    )

    @classmethod
    def normalize(cls, content: str) -> str:

        content = unicodedata.normalize(
            "NFC",
            content,
        )

        return " ".join(
            content.split()
        ).rstrip(".").strip()

    @classmethod
    def is_safe_statement(cls, content: str) -> bool:

        if not isinstance(content, str):
            return False

        content = cls.normalize(content)

        if not content:
            return False

        if re.search(
            cls.UNSAFE_PATTERN,
            content,
            flags=re.IGNORECASE,
        ):
            return False

        if re.search(r"""[.!?;"'`“”‘’]""", content):
            return False

        return True

    @classmethod
    def verify(
        cls,
        existing_content: str,
        incoming_content: str,
        existing_type: str,
        incoming_type: str,
    ) -> bool:

        # =============================================
        # 1. INPUT VALIDATION
        # =============================================

        if not isinstance(existing_type, str):
            return False

        if not isinstance(incoming_type, str):
            return False

        if not cls.is_safe_statement(existing_content):
            return False

        if not cls.is_safe_statement(incoming_content):
            return False

        existing_type = existing_type.strip().upper()
        incoming_type = incoming_type.strip().upper()

        if existing_type != incoming_type:
            return False

        existing = cls.normalize(existing_content)
        incoming = cls.normalize(incoming_content)

        if relationship(existing_type, existing, incoming) == "replace":
            return True

        # Normalize the first-person pronoun only.
        # Preserve entity capitalization.

        if existing.startswith("I "):
            existing = "i " + existing[2:]

        if incoming.startswith("I "):
            incoming = "i " + incoming[2:]

        # =============================================
        # 2. EXPLICIT PREFERENCE REVERSALS
        # =============================================

        if existing_type == "PREFERENCE":

            old = (
                RuleBasedMemoryRelationship
                .parse_preference(existing)
            )

            new = (
                RuleBasedMemoryRelationship
                .parse_preference(incoming)
            )

            if not old or not new:
                return False

            allowed_modifiers = {
                "",
                "now",
                "no longer",
            }

            if old["modifier"] not in allowed_modifiers:
                return False

            if new["modifier"] not in allowed_modifiers:
                return False

            same_value = (
                old["value"] == new["value"]
            )

            same_context = (
                old["context"] == new["context"]
            )

            old_negative = (
                old["modifier"] == "no longer"
            )

            new_negative = (
                new["modifier"] == "no longer"
            )

            return (
                same_value
                and same_context
                and old_negative != new_negative
            )

        # =============================================
        # 3. VERIFIED PROJECT COMPLETION
        # =============================================

        if existing_type == "PROJECT":

            old = (
                RuleBasedMemoryRelationship
                .parse_project(existing)
            )

            new = (
                RuleBasedMemoryRelationship
                .parse_project(incoming)
            )

            if not old or not new:
                return False

            return (
                old["name"] == new["name"]
                and old["state"] == "ACTIVE"
                and new["state"] == "COMPLETED"
            )

        # =============================================
        # 4. UNSUPPORTED OR UNVERIFIED CONFLICTS
        # =============================================

        return False
