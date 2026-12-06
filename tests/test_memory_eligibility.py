import unittest

from app.services.memory_eligibility import (
    MemoryEligibilityService,
)


class TestMemoryEligibility(unittest.TestCase):

    def test_trivial_messages(self):

        messages = [
            "",
            " ",
            "Hello",
            "HELLO!",
            "Thank you",
            "Okay",
            "Good morning",
        ]

        for message in messages:
            with self.subTest(message=message):
                self.assertFalse(
                    MemoryEligibilityService.should_process(
                        message
                    )
                )

    def test_recall_queries(self):

        messages = [
            "What is my preference?",
            "What are my goals?",
            "What am I currently learning?",
            "What skills am I learning?",
            "What am I currently studying?",
            "Do you remember what I am currently learning?",
            "What do you know about me?",
        ]

        for message in messages:
            with self.subTest(message=message):
                self.assertFalse(
                    MemoryEligibilityService.should_process(
                        message
                    )
                )

    def test_potential_memories(self):

        messages = [
            "I prefer Rust for systems programming.",
            "I am currently learning Kubernetes.",
            "Remember that I prefer Rust.",
            "My goal is to become an SDE.",
            "What is my preference? I now prefer Go.",
            "I no longer prefer Java.",
        ]

        for message in messages:
            with self.subTest(message=message):
                self.assertTrue(
                    MemoryEligibilityService.should_process(
                        message
                    )
                )


if __name__ == "__main__":
    unittest.main()