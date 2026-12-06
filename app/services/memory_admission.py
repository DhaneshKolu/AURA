import re


class MemoryAdmissionService:

    REJECTION_PATTERNS = {

        "HYPOTHETICAL": (
            r"^suppose\b",
            r"^imagine\b",
            r"^pretend\b",
            r"^hypothetically\b",
            r"^if\b",
            r"^let us assume\b",
            r"^let's assume\b",
            r"^assume that\b",
            r"^for example\b",
        ),

        "EXTERNAL_ATTRIBUTION": (
            r"^the document (?:says|states|mentions)\b",
            r"^the article (?:says|states|mentions)\b",
            r"^the book (?:says|states|mentions)\b",
            r"^the assistant (?:says|said)\b",
            r"^the author (?:says|said|states)\b",
            r"^according to the document\b",
        ),
    }

    @classmethod
    def rejection_reason(
        cls,
        user_message: str,
    ) -> str | None:

        if not isinstance(user_message, str):
            return "INVALID_INPUT"

        normalized = " ".join(
            user_message.casefold().split()
        )

        if not normalized:
            return "EMPTY_INPUT"

        # Mixed messages may contain an independent
        # personal statement. Do not reject them blindly.
        if re.search(r"[.!?;]\s+\w", normalized):
            return None

        for reason, patterns in (
            cls.REJECTION_PATTERNS.items()
        ):

            for pattern in patterns:

                if re.search(pattern, normalized):
                    return reason

        return None
    