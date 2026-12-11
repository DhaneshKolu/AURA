
from app.services.rule_based_memory_relationship import (
    RuleBasedMemoryRelationship,
)


class MemoryDuplicateSafetyService:

    @classmethod
    def validate(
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

        existing = RuleBasedMemoryRelationship.normalize(
            existing_content
        )

        incoming = RuleBasedMemoryRelationship.normalize(
            incoming_content
        )

        if not existing or not incoming:
            return False

        existing_type = existing_type.strip().upper()
        incoming_type = incoming_type.strip().upper()

        # ------------------------------------------
        # 1. Preference safety validation
        # ------------------------------------------

        if (
            existing_type == "PREFERENCE"
            and incoming_type == "PREFERENCE"
        ):

            old = RuleBasedMemoryRelationship.parse_preference(
                existing
            )

            new = RuleBasedMemoryRelationship.parse_preference(
                incoming
            )

            if old and new:

                if old["value"] != new["value"]:
                    return False

                if old["context"] != new["context"]:
                    return False

                if old["modifier"] != new["modifier"]:
                    return False

        # ------------------------------------------
        # 2. Learning topic safety validation
        # ------------------------------------------

        if (
            existing_type in {"SKILL", "FACT"}
            and incoming_type in {"SKILL", "FACT"}
        ):

            old_topic = (
                RuleBasedMemoryRelationship.parse_learning(
                    existing
                )
            )

            new_topic = (
                RuleBasedMemoryRelationship.parse_learning(
                    incoming
                )
            )

            if old_topic and new_topic:

                if old_topic != new_topic:
                    return False

        # ------------------------------------------
        # 3. Project safety validation
        # ------------------------------------------

        if (
            existing_type == "PROJECT"
            and incoming_type == "PROJECT"
        ):

            old = RuleBasedMemoryRelationship.parse_project(
                existing
            )

            new = RuleBasedMemoryRelationship.parse_project(
                incoming
            )

            if old and new:

                if old["name"] != new["name"]:
                    return False

                if old["state"] != new["state"]:
                    return False

        # No detectable contradiction.
        # This does not independently prove equivalence.

        return True
