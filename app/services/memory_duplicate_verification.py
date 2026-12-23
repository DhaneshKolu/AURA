
import re
import unicodedata
from app.services.knowledge_evolution import claim


class MemoryDuplicateVerificationService:

    @staticmethod
    def normalize(content: str) -> str:

        content = unicodedata.normalize(
            "NFC",
            content,
        )

        return " ".join(content.split()).strip()

    @staticmethod
    def parse_learning(content: str):

        match = re.fullmatch(
            r"I am (?:currently )?learning "
            r"(?P<topic>[\w-]+)\.?",
            content,
        )

        if not match:
            return None

        return match.group("topic")

    @staticmethod
    def parse_active_project(content: str):

        match = re.fullmatch(
            r"I am (?:building|developing) "
            r"(?:a |my |the )?project called "
            r"(?P<name>[\w-]+)\.?",
            content,
        )

        if not match:
            return None

        return match.group("name")

    @classmethod
    def verify(
        cls,
        existing_content: str,
        incoming_content: str,
        existing_type: str,
        incoming_type: str,
    ) -> bool:

        values = (
            existing_content,
            incoming_content,
            existing_type,
            incoming_type,
        )

        if any(
            not isinstance(value, str)
            or not value.strip()
            for value in values
        ):
            return False

        existing = cls.normalize(
            existing_content
        )

        incoming = cls.normalize(
            incoming_content
        )

        if not existing or not incoming:
            return False

        existing_type = existing_type.strip().upper()
        incoming_type = incoming_type.strip().upper()

        # Cross-category equivalence requires review.

        if existing_type != incoming_type:
            return False

        # Level 1: Exact textual equivalence.

        if existing == incoming:
            return True

        if existing_type in {"FACT", "PREFERENCE"}:
            old = claim(existing_type, existing)
            new = claim(existing_type, incoming)
            if old and new and old.field == new.field and old.value == new.value:
                return True

        # Level 2: Supported learning equivalence.

        if existing_type == "SKILL":

            old_topic = cls.parse_learning(existing)
            new_topic = cls.parse_learning(incoming)

            if old_topic is not None and new_topic is not None:

                return old_topic == new_topic

        # Level 3: Supported project equivalence.

        if existing_type == "PROJECT":

            old_project = cls.parse_active_project(
                existing
            )

            new_project = cls.parse_active_project(
                incoming
            )

            if (
                old_project is not None
                and new_project is not None
            ):

                return old_project == new_project

        # Fail closed: insufficient evidence.

        return False
