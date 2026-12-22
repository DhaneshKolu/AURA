
import unittest

from unittest.mock import patch

from app.services.memory_relationship import (
    MemoryRelationship,
    MemoryRelationshipService,
)


class TestMemoryRelationship(unittest.TestCase):

    def setUp(self):

        self.service = MemoryRelationshipService()

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_exact_duplicate(self, mock_generate):

        result = self.service.classify(
            "I prefer Java.",
            "I prefer Java.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(
            result,
            MemoryRelationship.DUPLICATE,
        )

        mock_generate.assert_not_called()

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_semantic_duplicate(self, mock_generate):

        mock_generate.return_value = (
            '{"relationship": "DUPLICATE"}'
        )

        result = self.service.classify(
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

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_conflict(self, mock_generate):

        result = self.service.classify(
            "I prefer Java.",
            "I no longer prefer Java.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(
            result,
            MemoryRelationship.CONFLICT,
        )

        mock_generate.assert_not_called()

    def test_valid_relationships(self):

        for relationship in MemoryRelationship:

            with self.subTest(relationship=relationship):

                response = (
                    '{"relationship": "'
                    + relationship.value
                    + '"}'
                )

                self.assertEqual(
                    self.service._parse_response(response),
                    relationship,
                )

    def test_invalid_json(self):

        self.assertEqual(
            self.service._parse_response("invalid json"),
            MemoryRelationship.UNCERTAIN,
        )

    def test_unknown_relationship(self):

        self.assertEqual(
            self.service._parse_response(
                '{"relationship": "DELETE"}'
            ),
            MemoryRelationship.UNCERTAIN,
        )

    def test_missing_relationship(self):

        self.assertEqual(
            self.service._parse_response("{}"),
            MemoryRelationship.UNCERTAIN,
        )

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_invalid_input(self, mock_generate):

        result = self.service.classify(
            "",
            "I prefer Java.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(
            result,
            MemoryRelationship.UNCERTAIN,
        )

        mock_generate.assert_not_called()

    @patch(
        "app.services.memory_relationship.LLMService.generate"
    )
    def test_llm_failure(self, mock_generate):

        mock_generate.side_effect = RuntimeError(
            "Ollama unavailable"
        )

        with self.assertLogs("uvicorn.error", level="ERROR") as logs:
            result = self.service.classify(
                "I prefer Java.",
                "I prefer Python.",
                "PREFERENCE",
                "PREFERENCE",
            )
        self.assertIn("Classification failed", logs.output[0])

        self.assertEqual(
            result,
            MemoryRelationship.UNCERTAIN,
        )


if __name__ == "__main__":

    unittest.main()

