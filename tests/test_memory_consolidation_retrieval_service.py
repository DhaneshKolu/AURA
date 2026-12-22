
import json
import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.models.memory import Memory

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.services.memory_source_fingerprint import (
    MemorySourceFingerprint,
)

from app.services.memory_consolidation_retrieval_service import (
    MemoryConsolidationRetrievalService,
)


class TestMemoryConsolidationRetrievalService(
    unittest.TestCase
):

    def setUp(self):

        self.db = MagicMock()

        self.service = (
            MemoryConsolidationRetrievalService(
                self.db
            )
        )

        self.first = SimpleNamespace(
            id=1,
            user_id=1,
            content="I am learning Redis.",
            memory_type="SKILL",
            status="ACTIVE",
        )

        self.second = SimpleNamespace(
            id=2,
            user_id=1,
            content="I am learning Redis for caching.",
            memory_type="SKILL",
            status="ACTIVE",
        )

        self.memories = [
            self.first,
            self.second,
        ]

        self.sources = [
            SimpleNamespace(
                source_memory_id=memory.id,

                source_content_hash=(
                    MemorySourceFingerprint
                    .from_memory(memory)
                ),
            )
            for memory in self.memories
        ]

        self.consolidation = SimpleNamespace(
            id=100,
            user_id=1,
            status="ACTIVE",
            validated_at=True,
            memory_type="SKILL",
            content="I am learning Redis for caching.",
            source_count=2,
            generation_method="DETERMINISTIC_V1",
            validation_details=json.dumps({
                "valid": True,

                "validation_method":
                    "STRUCTURED_VALIDATION_V1",

                "source_ids": [1, 2],

                "source_hashes": {
                    str(source.source_memory_id):
                        source.source_content_hash
                    for source in self.sources
                },
            }),
        )

        self.memory_query = MagicMock()

        self.memory_query.filter.return_value = (
            self.memory_query
        )

        self.memory_query.order_by.return_value = (
            self.memory_query
        )

        self.memory_query.populate_existing.return_value = (
            self.memory_query
        )

        self.memory_query.all.return_value = (
            self.memories
        )

        self.source_query = MagicMock()

        self.source_query.filter.return_value = (
            self.source_query
        )

        self.source_query.order_by.return_value = (
            self.source_query
        )

        self.source_query.populate_existing.return_value = (
            self.source_query
        )

        self.source_query.all.return_value = (
            self.sources
        )

        def query_model(model):

            if model is Memory:

                return self.memory_query

            return self.source_query

        self.db.query.side_effect = query_model

        self.service.get_candidates = MagicMock(
            return_value=[self.consolidation]
        )

        self.retrieved = [
            {
                "id": memory.id,
                "content": memory.content,
                "memory_type": memory.memory_type,
                "importance_score": 0.5,
                "access_count": 2,
                "score": 0.8,
            }
            for memory in self.memories
        ]

    def validate(self):

        return self.service.validate_consolidation(
            user_id=1,
            consolidation=self.consolidation,
        )

    def optimize(self):

        return self.service.optimize_context(
            user_id=1,
            retrieved=self.retrieved,
        )

    def test_valid_consolidation(self):

        self.assertTrue(
            self.validate()["valid"]
        )

    def test_cross_user_consolidation(self):

        self.consolidation.user_id = 2

        self.assertEqual(
            self.validate()["reason"],
            "OWNERSHIP_MISMATCH",
        )

    def test_invalidated_consolidation(self):

        self.consolidation.status = "INVALIDATED"

        self.assertEqual(
            self.validate()["reason"],
            "INACTIVE_CONSOLIDATION",
        )

    def test_missing_validation_timestamp(self):

        self.consolidation.validated_at = None

        self.assertEqual(
            self.validate()["reason"],
            "MISSING_VALIDATION_TIMESTAMP",
        )

    def test_unsupported_generation_method(self):

        self.consolidation.generation_method = "UNKNOWN"

        self.assertEqual(
            self.validate()["reason"],
            "UNSUPPORTED_GENERATION_METHOD",
        )

    def test_invalid_source_count(self):

        self.consolidation.source_count = 1

        self.assertEqual(
            self.validate()["reason"],
            "INVALID_SOURCE_COUNT",
        )

    def test_invalid_manifest(self):

        self.consolidation.validation_details = "{"

        self.assertEqual(
            self.validate()["reason"],
            "INVALID_VALIDATION_MANIFEST",
        )

    def test_missing_source_link(self):

        self.source_query.all.return_value = [
            self.sources[0]
        ]

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_COUNT_MISMATCH",
        )

    def test_source_manifest_mismatch(self):

        self.sources[1].source_memory_id = 3

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_MANIFEST_MISMATCH",
        )

    def test_fingerprint_manifest_mismatch(self):

        self.sources[1].source_content_hash = "a" * 64

        self.assertEqual(
            self.validate()["reason"],
            "FINGERPRINT_MANIFEST_MISMATCH",
        )

    def test_deleted_source(self):

        self.memory_query.all.return_value = [
            self.first
        ]

        self.assertEqual(
            self.validate()["reason"],
            "MISSING_SOURCE_MEMORY",
        )

    def test_superseded_source(self):

        self.second.status = "SUPERSEDED"

        self.assertEqual(
            self.validate()["reason"],
            "INACTIVE_SOURCE_MEMORY",
        )

    def test_archived_source(self):

        self.second.status = "ARCHIVED"

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_conflicted_source(self):

        self.second.status = "CONFLICTED"

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_modified_source_content(self):

        self.second.content = (
            "I am learning Redis for sessions."
        )

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_CONTENT_CHANGED",
        )

    def test_modified_source_type(self):

        self.second.memory_type = "FACT"

        self.assertEqual(
            self.validate()["reason"],
            "SOURCE_TYPE_CHANGED",
        )

    def test_modified_consolidated_content(self):

        self.consolidation.content = (
            "I am learning Redis for gaming."
        )

        self.assertFalse(
            self.validate()["valid"]
        )

    def test_successful_context_optimization(self):

        optimized, metadata = self.optimize()

        self.assertEqual(len(optimized), 1)

        self.assertTrue(
            optimized[0]["is_consolidated"]
        )

        self.assertEqual(
            optimized[0]["source_memory_ids"],
            [1, 2],
        )

        self.assertEqual(
            metadata["consolidations_used"],
            1,
        )

    def test_word_reduction(self):

        _, metadata = self.optimize()

        self.assertEqual(
            metadata["original_word_count"],
            10,
        )

        self.assertEqual(
            metadata["optimized_word_count"],
            6,
        )

        self.assertEqual(
            metadata["word_reduction_percentage"],
            40.0,
        )

    def test_invalid_consolidation_fallback(self):

        self.consolidation.status = "INVALIDATED"

        optimized, metadata = self.optimize()

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_partial_source_retrieval(self):

        self.retrieved[1] = {
            **self.retrieved[1],
            "id": 99,
        }

        optimized, metadata = self.optimize()

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_no_size_benefit(self):

        self.service.estimate_size = MagicMock(
            side_effect=[4, 6, 4, 6, 10, 4, 6]
        )

        optimized, metadata = self.optimize()

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_overlapping_consolidations(self):

        self.service.get_candidates.return_value = [
            self.consolidation,
            self.consolidation,
        ]

        optimized, metadata = self.optimize()

        self.assertEqual(len(optimized), 1)

        self.assertEqual(
            metadata["consolidations_used"],
            1,
        )

    def test_original_results_unchanged(self):

        before = [
            item.copy()
            for item in self.retrieved
        ]

        self.optimize()

        self.assertEqual(
            self.retrieved,
            before,
        )

    def test_empty_retrieval(self):

        self.retrieved = []

        optimized, metadata = self.optimize()

        self.assertEqual(optimized, [])

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_no_database_writes(self):

        self.optimize()

        self.db.add.assert_not_called()

        self.db.delete.assert_not_called()

        self.db.commit.assert_not_called()

        self.db.flush.assert_not_called()

    
    def test_stale_retrieved_content(self):

        self.retrieved[1]["content"] = (
            "I am learning Redis for sessions."
        )

        # Current database sources remain valid.
        self.assertTrue(self.validate()["valid"])

        with self.assertLogs("app.services.memory_consolidation_retrieval_service", level="WARNING") as logs:
            optimized, metadata = self.optimize()
        self.assertIn("Retrieved source snapshot mismatch", logs.output[0])

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

        self.assertEqual(
            metadata["word_reduction_percentage"],
            0.0,
        )

    def test_stale_retrieved_memory_type(self):

        self.retrieved[1]["memory_type"] = "FACT"

        # Current database sources remain valid.
        self.assertTrue(self.validate()["valid"])

        with self.assertLogs("app.services.memory_consolidation_retrieval_service", level="WARNING") as logs:
            optimized, metadata = self.optimize()
        self.assertIn("Retrieved source snapshot mismatch", logs.output[0])

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_missing_validation_source_hashes(self):

        self.service.validate_consolidation = MagicMock(
            return_value={
                "valid": True,
                "reason": "REVALIDATION_PASSED",
                "source_ids": [1, 2],
            }
        )

        with self.assertLogs("app.services.memory_consolidation_retrieval_service", level="WARNING") as logs:
            optimized, metadata = self.optimize()
        self.assertIn("Retrieved source snapshot mismatch", logs.output[0])

        self.assertEqual(
            optimized,
            self.retrieved,
        )

        self.assertEqual(
            metadata["consolidations_used"],
            0,
        )

    def test_matching_retrieved_source_hashes(self):

        validation = self.validate()

        self.assertTrue(validation["valid"])

        expected_hashes = {
            item["id"]: MemorySourceFingerprint.generate(
                content=item["content"],
                memory_type=item["memory_type"],
            )
            for item in self.retrieved
        }

        self.assertEqual(
            validation["source_hashes"],
            expected_hashes,
        )

        optimized, metadata = self.optimize()

        self.assertEqual(len(optimized), 1)

        self.assertTrue(
            optimized[0]["is_consolidated"]
        )

        self.assertEqual(
            optimized[0]["source_memory_ids"],
            [1, 2],
        )

        self.assertEqual(
            metadata["consolidations_used"],
            1,
        )

        self.assertEqual(
            metadata["word_reduction_percentage"],
            40.0,
        )



if __name__ == "__main__":

    unittest.main()
