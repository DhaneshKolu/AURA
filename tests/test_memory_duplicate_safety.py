
import unittest

from unittest.mock import patch

from app.services.memory_duplicate_safety import (
    MemoryDuplicateSafetyService,
)

from app.services.memory_relationship import (
    MemoryRelationship,
    MemoryRelationshipService,
)


class TestMemoryDuplicateSafety(unittest.TestCase):

    def test_same_preference(self):

        self.assertTrue(
            MemoryDuplicateSafetyService.validate(
                "I prefer Java.",
                "I prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_different_preference_values(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I prefer Java.",
                "I prefer Python.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_different_preference_contexts(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I prefer Java for backend development.",
                "I prefer Java for Android development.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_general_specific_preference(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I prefer Rust for systems programming.",
                "I prefer Rust.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_preference_negation(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I prefer Java.",
                "I no longer prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_same_learning_topic(self):

        self.assertTrue(
            MemoryDuplicateSafetyService.validate(
                "I am currently learning Kubernetes.",
                "I am learning Kubernetes.",
                "SKILL",
                "SKILL",
            )
        )

    def test_different_learning_topics(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I am learning distributed databases.",
                "I am learning database replication.",
                "SKILL",
                "SKILL",
            )
        )

    def test_different_project_states(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I am building a project called AURA.",
                "I have completed my project called AURA.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_different_projects(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "I am building a project called AURA.",
                "I am building a project called NAVIGEN.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_invalid_input(self):

        self.assertFalse(
            MemoryDuplicateSafetyService.validate(
                "",
                "I prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_block_unsafe_llm_duplicate(
        self,
        mock_generate,
    ):

        mock_generate.return_value = (
            '{"relationship": "DUPLICATE"}'
        )

        service = MemoryRelationshipService()

        with self.assertLogs("uvicorn.error", level="WARNING") as logs:
            result = service.classify(
                "I am learning distributed databases.",
                "I am learning database replication.",
                "SKILL",
                "SKILL",
            )
        self.assertIn("Unsupported duplicate prediction blocked", logs.output[0])

        self.assertEqual(
            result,
            MemoryRelationship.UNCERTAIN,
        )

        mock_generate.assert_called_once()

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_preserve_semantic_duplicate(
        self,
        mock_generate,
    ):

        mock_generate.return_value = (
            '{"relationship": "DUPLICATE"}'
        )

        service = MemoryRelationshipService()

        result = service.classify(
            "I prefer Java.",
            "Java is my preferred language.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(
            result,
            MemoryRelationship.DUPLICATE,
        )

        mock_generate.assert_called_once()


if __name__ == "__main__":

    unittest.main()
