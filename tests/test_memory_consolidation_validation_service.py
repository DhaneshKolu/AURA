
import unittest

from types import SimpleNamespace

from app.services.memory_consolidation_generation_service import (
    MemoryConsolidationGenerationService,
)

from app.services.memory_consolidation_validation_service import (
    MemoryConsolidationValidationService,
)


class TestMemoryConsolidationValidationService(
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
            "I am learning Redis.",
        )

        self.second = self.make_memory(
            2,
            "I am learning Redis for caching.",
        )

        self.third = self.make_memory(
            3,
            "I am learning Redis for sessions.",
        )

        self.memories = [
            self.first,
            self.second,
            self.third,
        ]

        self.generated = self.generate()

    def generate(self):

        return (
            MemoryConsolidationGenerationService
            .generate(
                user_id=1,
                memories=self.memories,
            )
        )

    def validate(self):

        return (
            MemoryConsolidationValidationService
            .validate(
                user_id=1,
                memories=self.memories,
                generated=self.generated,
            )
        )

    def test_valid_consolidation(self):

        result = self.validate()

        self.assertTrue(result["valid"])

        self.assertEqual(
            result["preservation_rate"],
            100.0,
        )

        self.assertEqual(
            result["unsupported_information_rate"],
            0.0,
        )

    def test_missing_purpose(self):

        self.generated["content"] = (
            "I am learning Redis for caching."
        )

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertEqual(
            result["reason"],
            "INFORMATION_LOSS",
        )

        self.assertEqual(
            result["missing_assertions"],
            [
                (
                    "PURPOSE",
                    "learning",
                    "Redis",
                    "sessions",
                )
            ],
        )

    def test_hallucinated_purpose(self):

        self.generated["content"] = (
            "I am learning Redis for caching, "
            "sessions, and analytics."
        )

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertEqual(
            result["reason"],
            "UNSUPPORTED_INFORMATION",
        )

    def test_topic_substitution(self):

        self.generated["content"] = (
            "I am learning PostgreSQL "
            "for caching and sessions."
        )

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertEqual(
            result["preservation_rate"],
            0.0,
        )

    def test_activity_substitution(self):

        self.generated["content"] = (
            "I am studying Redis "
            "for caching and sessions."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_invented_temporal_qualifier(self):

        self.generated["content"] = (
            "I am currently learning Redis "
            "for caching and sessions."
        )

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertGreater(
            result["unsupported_information_rate"],
            0,
        )

    def test_temporal_scope_expansion(self):

        self.first.content = (
            "I am currently learning Redis."
        )

        self.generated = self.generate()

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertEqual(
            result["preservation_rate"],
            100.0,
        )

        self.assertGreater(
            result["unsupported_information_rate"],
            0,
        )

    def test_valid_temporal_preservation(self):

        for memory in self.memories:

            memory.content = memory.content.replace(
                "I am learning",
                "I am currently learning",
            )

        self.generated = self.generate()

        result = self.validate()

        self.assertTrue(result["valid"])

    def test_missing_temporal_information(self):

        for memory in self.memories:

            memory.content = memory.content.replace(
                "I am learning",
                "I am currently learning",
            )

        self.generated = self.generate()

        self.generated["content"] = (
            "I am learning Redis "
            "for caching and sessions."
        )

        result = self.validate()

        self.assertFalse(result["valid"])

        self.assertLess(
            result["preservation_rate"],
            100,
        )

    def test_source_id_mismatch(self):

        self.generated["source_ids"] = [
            1, 2, 99
        ]

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_ID_MISMATCH",
        )

    def test_source_hash_mismatch(self):

        self.generated["source_hashes"][1] = (
            "0" * 64
        )

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_FINGERPRINT_MISMATCH",
        )

    def test_modified_source(self):

        self.second.content = (
            "I am learning Redis for analytics."
        )

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_FINGERPRINT_MISMATCH",
        )

    def test_memory_type_mismatch(self):

        self.generated["memory_type"] = "FACT"

        self.assertEqual(
            self.validate()["reason"],
            "MEMORY_TYPE_MISMATCH",
        )

    def test_inactive_source(self):

        self.second.status = "SUPERSEDED"

        self.assertEqual(
            self.validate()["reason"],
            "INACTIVE_MEMORY",
        )

    def test_cross_user_source(self):

        self.second.user_id = 2

        self.assertEqual(
            self.validate()["reason"],
            "CROSS_USER_MEMORY",
        )

    def test_failed_generation(self):

        self.generated["success"] = False

        self.assertEqual(
            self.validate()["reason"],
            "GENERATION_NOT_SUCCESSFUL",
        )

    def test_invalid_generation_result(self):

        self.generated = None

        self.assertEqual(
            self.validate()["reason"],
            "INVALID_GENERATION_RESULT",
        )

    def test_empty_output(self):

        self.generated["content"] = ""

        self.assertEqual(
            self.validate()["reason"],
            "OUTPUT_PARSE_FAILED",
        )

    def test_duplicate_output_purpose(self):

        self.generated["content"] = (
            "I am learning Redis for caching, "
            "caching, and sessions."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_negated_output(self):

        self.generated["content"] = (
            "I am not learning Redis."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_uncertain_output(self):

        self.generated["content"] = (
            "I might be learning Redis."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_reordered_purposes(self):

        self.generated["content"] = (
            "I am learning Redis "
            "for sessions and caching."
        )

        self.assertTrue(
            self.validate()["valid"]
        )

    def test_extra_sentence(self):

        self.generated["content"] = (
            "I am learning Redis for caching "
            "and sessions. I also know Java."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_original_sources_unchanged(self):

        before = [
            vars(memory).copy()
            for memory in self.memories
        ]

        self.validate()

        after = [
            vars(memory).copy()
            for memory in self.memories
        ]

        self.assertEqual(
            before,
            after,
        )


if __name__ == "__main__":

    unittest.main()
