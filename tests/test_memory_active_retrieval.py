
import unittest

from unittest.mock import MagicMock
from types import SimpleNamespace

from app.services.memory_service import MemoryService


class TestMemoryActiveRetrieval(unittest.TestCase):

    def setUp(self):

        self.service = MemoryService.__new__(
            MemoryService
        )

        self.service.db = MagicMock()
        self.service.embedding_service = MagicMock()
        self.service.qdrant_service = MagicMock()

        self.service.get_active_memory_ids = MagicMock(
            return_value=[1, 2]
        )

        self.active = SimpleNamespace(
            id=1,
            user_id=10,
            status="ACTIVE",
            access_count=0,
            last_accessed_at=None,
        )

        self.inactive = SimpleNamespace(
            id=2,
            user_id=10,
            status="SUPERSEDED",
            access_count=0,
            last_accessed_at=None,
        )

        self.service.get_memory = MagicMock(
            side_effect=lambda user_id, memory_id: {
                1: self.active,
                2: self.inactive,
            }.get(memory_id)
        )

        self.service.qdrant_service.search_memories.return_value = [
            {
                "memory_id": 1,
                "score": 0.95,
            },
            {
                "memory_id": 2,
                "score": 0.94,
            },
        ]

    def search(self, **kwargs):

        return self.service.search_memories(
            user_id=10,
            query="What do I prefer?",
            **kwargs,
        )

    def test_active_memory_returned(self):

        results = self.search()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["memory"].id,
            1,
        )

    def test_superseded_memory_excluded(self):

        results = self.search()

        ids = [
            result["memory"].id
            for result in results
        ]

        self.assertNotIn(2, ids)

    def test_conflicted_memory_excluded(self):

        self.inactive.status = "CONFLICTED"

        results = self.search()

        self.assertEqual(len(results), 1)

    def test_archived_memory_excluded(self):

        self.inactive.status = "ARCHIVED"

        results = self.search()

        self.assertEqual(len(results), 1)

    def test_active_ids_passed_to_qdrant(self):

        self.search()

        arguments = (
            self.service.qdrant_service
            .search_memories.call_args.kwargs
        )

        self.assertEqual(
            arguments["allowed_memory_ids"],
            [1, 2],
        )

        self.assertEqual(
            arguments["user_id"],
            10,
        )

    def test_no_active_memories(self):

        self.service.get_active_memory_ids.return_value = []

        results = self.search()

        self.assertEqual(results, [])

        self.service.embedding_service.generate_embedding.assert_not_called()

        self.service.qdrant_service.search_memories.assert_not_called()

    def test_historical_search(self):

        results = self.search(
            active_only=False,
            track_access=False,
        )

        self.assertEqual(len(results), 2)

        self.service.get_active_memory_ids.assert_not_called()

    def test_active_access_tracking(self):

        self.search()

        self.assertEqual(
            self.active.access_count,
            1,
        )

        self.assertIsNotNone(
            self.active.last_accessed_at
        )

    def test_inactive_access_not_incremented(self):

        self.search()

        self.assertEqual(
            self.inactive.access_count,
            0,
        )

    def test_candidate_search_does_not_track_access(self):

        self.search(track_access=False)

        self.assertEqual(
            self.active.access_count,
            0,
        )

        self.service.db.commit.assert_not_called()

    def test_missing_database_record(self):

        self.service.get_memory = MagicMock(
            return_value=None
        )

        results = self.search()

        self.assertEqual(results, [])

        self.service.db.commit.assert_not_called()

    def test_similarity_threshold(self):

        results = self.search(
            similarity_threshold=0.99,
        )

        self.assertEqual(results, [])


if __name__ == "__main__":

    unittest.main()
