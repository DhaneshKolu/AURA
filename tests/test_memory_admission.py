import unittest

from app.services.memory_admission import (
    MemoryAdmissionService,
)


class TestMemoryAdmission(unittest.TestCase):

    def test_hypothetical_statements(self):

        messages = [
            "Suppose I prefer Python.",
            "Imagine I am learning Java.",
            "Pretend I am building a chatbot.",
            "Hypothetically, I prefer Rust.",
            "If I prefer Python, which framework should I use?",
        ]

        for message in messages:

            with self.subTest(message=message):

                self.assertEqual(
                    MemoryAdmissionService.rejection_reason(
                        message
                    ),
                    "HYPOTHETICAL",
                )

    def test_external_attribution(self):

        messages = [
            'The document says "I prefer Java".',
            'The article states "I prefer Python".',
            'The book mentions "I am learning Rust".',
            'The assistant said "I prefer Go".',
        ]

        for message in messages:

            with self.subTest(message=message):

                self.assertEqual(
                    MemoryAdmissionService.rejection_reason(
                        message
                    ),
                    "EXTERNAL_ATTRIBUTION",
                )

    def test_valid_personal_statements(self):

        messages = [
            "I prefer Java.",
            "I no longer prefer Java.",
            "I am currently learning Kubernetes.",
            "My goal is to become an SDE.",
            "Remember that I prefer Rust.",
            "I am building AURA.",
            "What is my preference? I now prefer Go.",
            "I am studying document processing.",
            "I prefer Python if performance is not critical.",
        ]

        for message in messages:

            with self.subTest(message=message):

                self.assertIsNone(
                    MemoryAdmissionService.rejection_reason(
                        message
                    )
                )

    def test_mixed_statements(self):

        messages = [
            "Suppose I prefer Python. I actually prefer Java.",
            'The document says "I prefer Java". I prefer Rust.',
        ]

        for message in messages:

            with self.subTest(message=message):

                self.assertIsNone(
                    MemoryAdmissionService.rejection_reason(
                        message
                    )
                )

    def test_invalid_input(self):

        self.assertEqual(
            MemoryAdmissionService.rejection_reason(None),
            "INVALID_INPUT",
        )

        self.assertEqual(
            MemoryAdmissionService.rejection_reason(""),
            "EMPTY_INPUT",
        )


if __name__ == "__main__":
    unittest.main()