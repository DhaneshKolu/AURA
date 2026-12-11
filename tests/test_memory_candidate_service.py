
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from app.services.memory_candidate_service import (
    MemoryCandidateService,
)


class TestMemoryCandidateService(unittest.TestCase):

    def setUp(self):

        self.memory_service = Mock()

        self.service = MemoryCandidateService(
            self.memory_service
        )

    @staticmethod
    def candidate(
        memory_id,
        score,
        user_id=1,
        memory_type="PREFERENCE",
    ):

        return {
            "memory": SimpleNamespace(
                id=memory_id,
                user_id=user_id,
                content=f"Memory {memory_id}",
                memory_type=memory_type,
            ),
            "score": score,
        }

    def test_candidate_retrieval(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.85),
            self.candidate(2, 0.72),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(len(results), 2)

        self.memory_service.search_memories.assert_called_once_with(
            user_id=1,
            query="I prefer Java.",
            top_k=5,
            track_access=False,
            similarity_threshold=0.40,
        )

    def test_similarity_ranking(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.60),
            self.candidate(2, 0.95),
            self.candidate(3, 0.80),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(
            [item["memory"].id for item in results],
            [2, 3, 1],
        )

    def test_similarity_threshold(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.80),
            self.candidate(2, 0.30),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["memory"].id, 1)

    def test_user_isolation(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.80, user_id=1),
            self.candidate(2, 0.99, user_id=2),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["memory"].user_id, 1)

    def test_duplicate_candidate_ids(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.70),
            self.candidate(1, 0.90),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["score"], 0.90)

    def test_top_k_limit(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, 0.90),
            self.candidate(2, 0.80),
            self.candidate(3, 0.70),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
            top_k=2,
        )

        self.assertEqual(len(results), 2)

    def test_empty_content(self):

        results = self.service.select_candidates(
            user_id=1,
            content=" ",
        )

        self.assertEqual(results, [])

        self.memory_service.search_memories.assert_not_called()

    def test_no_candidates(self):

        self.memory_service.search_memories.return_value = []

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(results, [])

    def test_cross_category_candidates(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(
                1, 0.90, memory_type="FACT"
            ),
            self.candidate(
                2, 0.85, memory_type="SKILL"
            ),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I am learning Kubernetes.",
        )

        self.assertEqual(len(results), 2)

    def test_invalid_similarity_scores(self):

        self.memory_service.search_memories.return_value = [
            self.candidate(1, float("nan")),
            self.candidate(2, float("inf")),
            self.candidate(3, 0.80),
        ]

        results = self.service.select_candidates(
            user_id=1,
            content="I prefer Java.",
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["memory"].id, 3)


if __name__ == "__main__":

    unittest.main()
