
import unittest

from types import SimpleNamespace

from app.services.memory_consolidation_generation_service import (
    MemoryConsolidationGenerationService,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
)


class TestMemoryConsolidationGenerationService(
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
            access_count=0,
            importance_score=0.5,
        )

    def setUp(self):

        self.first = self.make_memory(
            1,
            "I am currently learning Redis.",
        )

        self.second = self.make_memory(
            2,
            "I am learning Redis for caching.",
        )

        self.third = self.make_memory(
            3,
            "I am learning Redis for session management.",
        )

    def generate(self, memories):

        return (
            MemoryConsolidationGenerationService
            .generate(
                user_id=1,
                memories=memories,
            )
        )

    def test_two_source_generation(self):

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertTrue(result["success"])

        self.assertEqual(
            result["content"],
            "I am currently learning Redis for caching.",
        )

    def test_three_source_generation(self):

        result = self.generate([
            self.first,
            self.second,
            self.third,
        ])

        self.assertEqual(
            result["content"],
            "I am currently learning Redis "
            "for caching and session management.",
        )

    def test_multiple_purposes(self):

        fourth = self.make_memory(
            4,
            "I am learning Redis for rate limiting.",
        )

        result = self.generate([
            self.first,
            self.second,
            self.third,
            fourth,
        ])

        self.assertEqual(
            result["content"],
            "I am currently learning Redis for "
            "caching, session management, "
            "and rate limiting.",
        )

    def test_source_ids_preserved(self):

        result = self.generate([
            self.third,
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["source_ids"],
            [1, 2, 3],
        )

    def test_source_hashes_preserved(self):

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["source_hashes"][1],
            MemorySourceFingerprint.from_memory(
                self.first
            ),
        )

        self.assertEqual(
            result["source_hashes"][2],
            MemorySourceFingerprint.from_memory(
                self.second
            ),
        )

    def test_memory_type_preserved(self):

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["memory_type"],
            "SKILL",
        )

    def test_deterministic_order(self):

        first_result = self.generate([
            self.first,
            self.second,
            self.third,
        ])

        second_result = self.generate([
            self.third,
            self.second,
            self.first,
        ])

        self.assertEqual(
            first_result,
            second_result,
        )

    def test_generation_method(self):

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["generation_method"],
            "DETERMINISTIC_V1",
        )

    def test_ineligible_group_rejected(self):

        self.second.content = (
            "I am learning PostgreSQL for caching."
        )

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["success"])

        self.assertIsNone(result["content"])

    def test_cross_user_rejected(self):

        self.second.user_id = 2

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["success"])

    def test_inactive_source_rejected(self):

        self.second.status = "SUPERSEDED"

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["success"])

    def test_studying_activity_preserved(self):

        self.first.content = (
            "I am studying Redis."
        )

        self.second.content = (
            "I am studying Redis for caching."
        )

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["content"],
            "I am studying Redis for caching.",
        )

    def test_mixed_activities_rejected(self):

        self.second.content = (
            "I am studying Redis for caching."
        )

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"],
            "MIXED_LEARNING_ACTIVITIES",
        )

    def test_currently_not_invented(self):

        self.first.content = (
            "I am learning Redis."
        )

        result = self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            result["content"],
            "I am learning Redis for caching.",
        )

    def test_original_memories_unchanged(self):

        first_before = vars(self.first).copy()

        second_before = vars(self.second).copy()

        self.generate([
            self.first,
            self.second,
        ])

        self.assertEqual(
            vars(self.first),
            first_before,
        )

        self.assertEqual(
            vars(self.second),
            second_before,
        )


class TestMemorySourceFingerprint(
    unittest.TestCase
):

    def setUp(self):

        self.memory = SimpleNamespace(
            content="I am learning Redis.",
            memory_type="SKILL",
            access_count=0,
            importance_score=0.5,
        )

    def fingerprint(self):

        return MemorySourceFingerprint.from_memory(
            self.memory
        )

    def test_hash_length(self):

        self.assertEqual(
            len(self.fingerprint()),
            64,
        )

    def test_deterministic_hash(self):

        self.assertEqual(
            self.fingerprint(),
            self.fingerprint(),
        )

    def test_content_change(self):

        before = self.fingerprint()

        self.memory.content = (
            "I am learning PostgreSQL."
        )

        self.assertNotEqual(
            before,
            self.fingerprint(),
        )

    def test_type_change(self):

        before = self.fingerprint()

        self.memory.memory_type = "FACT"

        self.assertNotEqual(
            before,
            self.fingerprint(),
        )

    def test_access_count_change(self):

        before = self.fingerprint()

        self.memory.access_count += 1

        self.assertEqual(
            before,
            self.fingerprint(),
        )

    def test_importance_change(self):

        before = self.fingerprint()

        self.memory.importance_score = 0.9

        self.assertEqual(
            before,
            self.fingerprint(),
        )

    def test_invalid_content(self):

        self.memory.content = ""

        with self.assertRaises(ValueError):

            self.fingerprint()

    def test_invalid_type(self):

        self.memory.memory_type = ""

        with self.assertRaises(ValueError):

            self.fingerprint()


if __name__ == "__main__":

    unittest.main()
