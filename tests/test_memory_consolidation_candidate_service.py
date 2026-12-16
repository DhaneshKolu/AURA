
import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.memory_consolidation_candidate_service import (
    MemoryConsolidationCandidateService,
)


class TestMemoryConsolidationCandidateService(
    unittest.TestCase
):

    def make_memory(
        self,
        memory_id,
        content="I am learning Redis.",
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
        )

    def setUp(self):

        self.memory_service = MagicMock()

        self.anchor = self.make_memory(1)

        self.related = self.make_memory(
            2,
            "I am learning Redis for distributed caching.",
        )

        self.related_two = self.make_memory(
            3,
            "I am studying Redis eviction policies.",
        )

        self.records = {
            1: self.anchor,
            2: self.related,
            3: self.related_two,
        }

        self.memory_service.get_memory.side_effect = (
            lambda user_id, memory_id:
            self.records.get(memory_id)
        )

        self.memory_service.get_active_memories.return_value = [
            self.anchor,
            self.related,
            self.related_two,
        ]

        self.memory_service.embedding_service.generate_embedding.return_value = [
            0.1, 0.2, 0.3
        ]

        self.memory_service.qdrant_service.search_memories.return_value = [
            {"memory_id": 2, "score": 0.90},
            {"memory_id": 3, "score": 0.80},
        ]

        self.service = (
            MemoryConsolidationCandidateService(
                self.memory_service
            )
        )

    def select(self, **kwargs):

        return self.service.select_candidates(
            user_id=1,
            anchor_memory_id=1,
            **kwargs,
        )

    def test_valid_candidates(self):

        results = self.select()

        self.assertEqual(len(results), 2)

        self.assertEqual(
            results[0]["memory"].id,
            2,
        )

    def test_anchor_excluded(self):

        self.memory_service.qdrant_service.search_memories.return_value = [
            {"memory_id": 1, "score": 1.0},
            {"memory_id": 2, "score": 0.90},
        ]

        results = self.select()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            2,
        )

    def test_allowed_ids_passed_to_qdrant(self):

        self.select()

        arguments = (
            self.memory_service.qdrant_service
            .search_memories.call_args.kwargs
        )

        self.assertEqual(
            arguments["allowed_memory_ids"],
            [2, 3],
        )

    def test_cross_user_candidate_excluded(self):

        self.related.user_id = 2

        results = self.select()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            3,
        )

    def test_cross_user_anchor_excluded(self):

        self.anchor.user_id = 2

        self.assertEqual(self.select(), [])

    def test_different_memory_type_excluded(self):

        self.related.memory_type = "PREFERENCE"

        results = self.select()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            3,
        )

    def test_inactive_anchor_excluded(self):

        self.anchor.status = "SUPERSEDED"

        self.assertEqual(self.select(), [])

    def test_inactive_candidates_excluded(self):

        for status in [
            "SUPERSEDED",
            "CONFLICTED",
            "ARCHIVED",
        ]:

            with self.subTest(status=status):

                self.related.status = status

                results = self.select()

                self.assertEqual(len(results), 1)

                self.assertEqual(
                    results[0]["memory"].id,
                    3,
                )

    def test_similarity_threshold(self):

        results = self.select(
            similarity_threshold=0.85
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            2,
        )

    def test_duplicate_candidates_removed(self):

        self.memory_service.qdrant_service.search_memories.return_value = [
            {"memory_id": 2, "score": 0.80},
            {"memory_id": 2, "score": 0.95},
            {"memory_id": 3, "score": 0.85},
        ]

        results = self.select()

        self.assertEqual(len(results), 2)

        self.assertEqual(
            results[0]["score"],
            0.95,
        )

    def test_candidates_ranked_by_similarity(self):

        self.memory_service.qdrant_service.search_memories.return_value = [
            {"memory_id": 3, "score": 0.75},
            {"memory_id": 2, "score": 0.95},
        ]

        results = self.select()

        self.assertEqual(
            [item["memory"].id for item in results],
            [2, 3],
        )

    def test_top_k_limit(self):

        results = self.select(top_k=1)

        self.assertEqual(len(results), 1)

    def test_missing_anchor(self):

        del self.records[1]

        self.assertEqual(self.select(), [])

    def test_missing_candidate(self):

        del self.records[2]

        results = self.select()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            3,
        )

    def test_no_eligible_candidates(self):

        self.memory_service.get_active_memories.return_value = [
            self.anchor
        ]

        self.assertEqual(self.select(), [])

        self.memory_service.embedding_service.generate_embedding.assert_not_called()

        self.memory_service.qdrant_service.search_memories.assert_not_called()

    def test_invalid_scores(self):

        self.memory_service.qdrant_service.search_memories.return_value = [
            {"memory_id": 2, "score": float("nan")},
            {"memory_id": 3, "score": float("inf")},
            {"memory_id": 2, "score": None},
            {"memory_id": 3, "score": "invalid"},
        ]

        self.assertEqual(self.select(), [])

    def test_invalid_threshold(self):

        for threshold in [
            1.5,
            -1.5,
            float("nan"),
        ]:

            with self.subTest(threshold=threshold):

                with self.assertRaises(ValueError):

                    self.select(
                        similarity_threshold=threshold
                    )

    def test_no_access_tracking_or_writes(self):

        self.select()

        self.assertEqual(
            self.anchor.access_count,
            0,
        )

        self.assertEqual(
            self.related.access_count,
            0,
        )

        self.memory_service.db.commit.assert_not_called()

        self.memory_service.db.add.assert_not_called()

        self.memory_service.db.delete.assert_not_called()


if __name__ == "__main__":

    unittest.main()
