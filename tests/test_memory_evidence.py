import unittest

from app.services.memory_evidence import (
    MemoryEvidenceService,
)


class TestMemoryEvidence(unittest.TestCase):

    def test_valid_evidence(self):

        self.assertTrue(
            MemoryEvidenceService.validate(
                "I enjoy working with databases.",
                "I enjoy working with databases.",
            )
        )

    def test_memory_instruction(self):

        self.assertTrue(
            MemoryEvidenceService.validate(
                "Remember that I enjoy coding.",
                "I enjoy coding.",
            )
        )

    def test_hallucinated_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "My goal is to become an SDE.",
                "I am learning distributed systems.",
            )
        )

    def test_hypothetical_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "Suppose I prefer Python.",
                "I prefer Python.",
            )
        )

    def test_quoted_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                'The document says "I prefer Java".',
                "I prefer Java",
            )
        )

    def test_partial_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "I no longer prefer Java.",
                "I prefer Java.",
            )
        )

    def test_conditional_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "If I prefer Python, what should I use?",
                "I prefer Python",
            )
        )

    def test_empty_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "I prefer Java.",
                "",
            )
        )

    def test_third_person_evidence(self):

        self.assertFalse(
            MemoryEvidenceService.validate(
                "My friend prefers Rust.",
                "I prefer Rust.",
            )
        )


if __name__ == "__main__":
    unittest.main()