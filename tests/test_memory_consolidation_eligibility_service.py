
import unittest

from types import SimpleNamespace

from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)


class TestMemoryConsolidationEligibilityService(
    unittest.TestCase
):

    def make_memory(
        self,
        memory_id,
        content,
        user_id=1,
        memory_type="SKILL",
        status="ACTIVE",
    ):

        return SimpleNamespace(
            id=memory_id,
            content=content,
            user_id=user_id,
            memory_type=memory_type,
            status=status,
        )

    def setUp(self):

        self.first = self.make_memory(
            1,
            "I am currently learning Redis.",
        )

        self.second = self.make_memory(
            2,
            "I am learning Redis for distributed caching.",
        )

        self.third = self.make_memory(
            3,
            "I am learning Redis for session management.",
        )

    def evaluate(self, memories):

        return (
            MemoryConsolidationEligibilityService
            .evaluate(
                user_id=1,
                memories=memories,
            )
        )

    def test_valid_group(self):

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertTrue(result["eligible"])

        self.assertEqual(
            result["shared_topic"],
            "Redis",
        )

        self.assertEqual(
            result["source_ids"],
            [1, 2],
        )

    def test_three_source_group(self):

        result = self.evaluate([
            self.third,
            self.first,
            self.second,
        ])

        self.assertTrue(result["eligible"])

        self.assertEqual(
            result["source_ids"],
            [1, 2, 3],
        )

    def test_distinct_learning_purposes(self):

        result = self.evaluate([
            self.second,
            self.third,
        ])

        self.assertTrue(result["eligible"])

    def test_empty_group(self):

        result = self.evaluate([])

        self.assertFalse(result["eligible"])

    def test_single_memory(self):

        result = self.evaluate([
            self.first
        ])

        self.assertFalse(result["eligible"])

    def test_maximum_group_size(self):

        memories = [
            self.make_memory(
                i,
                f"I am learning Redis for topic{i}.",
            )
            for i in range(1, 7)
        ]

        result = self.evaluate(memories)

        self.assertFalse(result["eligible"])

    def test_cross_user_memory(self):

        self.second.user_id = 2

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "CROSS_USER_MEMORY",
        )

    def test_inactive_memories(self):

        for status in [
            "SUPERSEDED",
            "ARCHIVED",
            "CONFLICTED",
        ]:

            with self.subTest(status=status):

                self.second.status = status

                result = self.evaluate([
                    self.first,
                    self.second,
                ])

                self.assertEqual(
                    result["reason"],
                    "INACTIVE_MEMORY",
                )

    def test_mixed_memory_types(self):

        self.second.memory_type = "FACT"

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "MIXED_MEMORY_TYPES",
        )

    def test_unsupported_memory_type(self):

        self.first.memory_type = "PREFERENCE"

        self.second.memory_type = "PREFERENCE"

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "UNSUPPORTED_MEMORY_TYPE",
        )

    def test_duplicate_source_id(self):

        result = self.evaluate([
            self.first,
            self.first,
        ])

        self.assertEqual(
            result["reason"],
            "DUPLICATE_SOURCE_ID",
        )

    def test_duplicate_content(self):

        self.second.content = self.first.content

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "VERIFIED_DUPLICATE",
        )

    def test_different_topics(self):

        self.second.content = (
            "I am learning PostgreSQL for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "DIFFERENT_TOPICS",
        )

    def test_case_sensitive_topic(self):

        self.second.content = (
            "I am learning redis for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_negation_rejected(self):

        self.second.content = (
            "I am not learning Redis."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_uncertainty_rejected(self):

        self.second.content = (
            "I might be learning Redis for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_conditional_rejected(self):

        self.second.content = (
            "If I am learning Redis for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_compound_statement_rejected(self):

        self.second.content = (
            "I am learning Redis for caching "
            "and PostgreSQL."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_historical_statement_rejected(self):

        self.second.content = (
            "I was learning Redis for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["eligible"])

    def test_redundant_information(self):

        self.second.content = (
            "I am learning Redis for caching."
        )

        self.third.content = (
            "I am studying Redis for caching."
        )

        result = self.evaluate([
            self.second,
            self.third,
        ])

        self.assertEqual(
            result["reason"],
            "REDUNDANT_INFORMATION",
        )

    def test_incompatible_third_memory(self):

        self.third.content = (
            "I am learning PostgreSQL for caching."
        )

        result = self.evaluate([
            self.first,
            self.second,
            self.third,
        ])

        self.assertFalse(result["eligible"])

    def test_missing_memory(self):

        result = self.evaluate([
            self.first,
            None,
        ])

        self.assertEqual(
            result["reason"],
            "MISSING_MEMORY",
        )

    def test_invalid_content(self):

        self.second.content = ""

        result = self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["reason"],
            "INVALID_CONTENT",
        )

    def test_original_memories_unchanged(self):

        original = vars(self.first).copy()

        self.evaluate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            vars(self.first),
            original,
        )


if __name__ == "__main__":

    unittest.main()
