import re

from app.services.memory_admission import (
    MemoryAdmissionService,
)


class MemoryEvidenceService:

    @staticmethod
    def normalize(text: str) -> str:

        return " ".join(text.split()).casefold()

    @classmethod
    def validate(
        cls,
        user_message: str,
        evidence: str,
    ) -> bool:

        if not isinstance(user_message, str):
            return False

        if not isinstance(evidence, str):
            return False

        source = cls.normalize(user_message)
        candidate = cls.normalize(evidence)

        if not source or not candidate:
            return False

        # Require an exact source span with word boundaries.
        pattern = (
            r"(?<!\w)"
            + re.escape(candidate)
            + r"(?!\w)"
        )

        if not re.search(pattern, source):
            return False

        # Reject explicitly inadmissible evidence.
        if MemoryAdmissionService.rejection_reason(
            evidence
        ) is not None:

            return False

        # Conservative initial policy:
        # evidence must represent the complete message,
        # apart from an optional memory instruction.
        source = re.sub(
            r"^remember that\s+",
            "",
            source,
        )

        source = source.rstrip(".").strip()
        candidate = candidate.rstrip(".").strip()

        if source != candidate:
            return False

        # Require an explicit first-person statement.
        if not re.match(
            r"^(?:i\b|my\b|i'm\b|i’ve\b|i've\b)",
            candidate,
        ):
            return False

        # Reject questions and multiple sentences.
        if re.search(r"[?!;]", candidate):
            return False

        if re.search(r"\.\s+", candidate):
            return False

        # Avoid ambiguous conditional or quoted evidence.
        if re.search(
            r"\b(?:if|suppose|imagine|pretend|hypothetically)\b",
            candidate,
        ):
            return False

        if any(
            char in evidence
            for char in ('"', '“', '”', '`')
        ):
            return False

        return True