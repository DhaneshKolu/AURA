
import re
import unicodedata


class RuleBasedMemoryRelationship:

    UNCERTAINTY_PATTERN = (
        r"\b(?:might|may|perhaps|possibly|"
        r"not sure|considering|maybe)\b"
    )

    @staticmethod
    def normalize(content: str) -> str:

        content = unicodedata.normalize(
            "NFC",
            content,
        )

        content = " ".join(
            content.casefold().split()
        )

        return content.rstrip(".").strip()

    @staticmethod
    def parse_preference(content: str):

        match = re.fullmatch(
            r"i (?P<modifier>also |now |no longer )?"
            r"prefer (?P<value>.+?)"
            r"(?: for (?P<context>.+))?",
            content,
        )

        if not match:
            return None

        return {
            "value": match.group("value"),
            "context": match.group("context") or "",
            "modifier": (
                match.group("modifier") or ""
            ).strip(),
        }

    @staticmethod
    def parse_learning(content: str):

        match = re.fullmatch(
            r"i am (?:currently )?"
            r"(?:learning|studying) (.+)",
            content,
        )

        if not match:
            return None

        return match.group(1)

    @staticmethod
    def parse_project(content: str):

        patterns = {
            "ACTIVE": (
                r"i am (?:building|developing|working on) "
                r"(?:a |my |the )?project called (.+)"
            ),
            "COMPLETED": (
                r"i have (?:completed|finished) "
                r"(?:a |my |the )?project called (.+)"
            ),
        }

        for state, pattern in patterns.items():

            match = re.fullmatch(
                pattern,
                content,
            )

            if match:

                return {
                    "name": match.group(1),
                    "state": state,
                }

        return None

    @classmethod
    def classify(
        cls,
        existing_content: str,
        incoming_content: str,
        existing_type: str,
        incoming_type: str,
    ) -> str | None:

        existing = cls.normalize(
            existing_content
        )

        incoming = cls.normalize(
            incoming_content
        )

        existing_type = existing_type.upper()
        incoming_type = incoming_type.upper()

        # ==============================================
        # 1. UNCERTAIN STATEMENTS
        # ==============================================

        if (
            re.search(cls.UNCERTAINTY_PATTERN, incoming)
            or re.search(cls.UNCERTAINTY_PATTERN, existing)
        ):

            return "UNCERTAIN"

        # ==============================================
        # 2. PREFERENCE RELATIONSHIPS
        # ==============================================

        if (
            existing_type == "PREFERENCE"
            and incoming_type == "PREFERENCE"
        ):

            old = cls.parse_preference(existing)
            new = cls.parse_preference(incoming)

            if old and new:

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

                # Same preference with opposite polarity
                if (
                    same_value
                    and same_context
                    and old_negative != new_negative
                ):

                    return "CONFLICT"

                # Equivalent preference statements
                if (
                    same_value
                    and same_context
                    and old["modifier"] == new["modifier"]
                ):

                    return "DUPLICATE"

                # Same value, broader or narrower context
                if (
                    same_value
                    and not same_context
                    and not old_negative
                    and not new_negative
                    and (
                        not old["context"]
                        or not new["context"]
                    )
                ):

                    return "RELATED"

                # Explicit additional preference
                if (
                    not same_value
                    and same_context
                    and not old_negative
                    and new["modifier"] == "also"
                ):

                    return "RELATED"

                # Other preference relationships
                # require semantic reasoning.

        # ==============================================
        # 3. LEARNING RELATIONSHIPS
        # ==============================================

        if (
            existing_type == "SKILL"
            and incoming_type == "SKILL"
        ):

            old_topic = cls.parse_learning(existing)
            new_topic = cls.parse_learning(incoming)

            if old_topic and new_topic:

                if old_topic == new_topic:

                    return "DUPLICATE"

                # Different topics must not be assumed
                # equivalent. Semantic fallback determines
                # whether they are related or independent.

        # ==============================================
        # 4. PROJECT STATE TRANSITIONS
        # ==============================================

        if (
            existing_type == "PROJECT"
            and incoming_type == "PROJECT"
        ):

            old = cls.parse_project(existing)
            new = cls.parse_project(incoming)

            if old and new:

                if old["name"] == new["name"]:

                    if old["state"] == new["state"]:

                        return "DUPLICATE"

                    if (
                        old["state"] == "ACTIVE"
                        and new["state"] == "COMPLETED"
                    ):

                        return "CONFLICT"

        # ==============================================
        # 5. NO RELIABLE DETERMINISTIC DECISION
        # ==============================================

        return None
