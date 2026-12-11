
import unittest

from types import SimpleNamespace

from app.services.memory_temporal_service import (
    MemoryTemporalService,
)


class TestMemoryTemporalService(unittest.TestCase):

    def setUp(self):

        self.service = MemoryTemporalService()

    @staticmethod
    def memory(memory_id, user_id=1):

        return SimpleNamespace(
            id=memory_id,
            user_id=user_id,
        )

    def test_latest_duplicate_can_be_reused(self):

        self.assertTrue(
            self.service.can_reuse(
                1,
                self.memory(10),
                self.memory(10),
            )
        )

    def test_historical_duplicate_cannot_be_reused(self):

        self.assertFalse(
            self.service.can_reuse(
                1,
                self.memory(10),
                self.memory(12),
            )
        )

    def test_missing_candidate(self):

        self.assertFalse(
            self.service.can_reuse(
                1,
                None,
                self.memory(10),
            )
        )

    def test_missing_latest_memory(self):

        self.assertFalse(
            self.service.can_reuse(
                1,
                self.memory(10),
                None,
            )
        )

    def test_cross_user_candidate(self):

        self.assertFalse(
            self.service.can_reuse(
                1,
                self.memory(10, user_id=2),
                self.memory(10),
            )
        )

    def test_cross_user_latest_memory(self):

        self.assertFalse(
            self.service.can_reuse(
                1,
                self.memory(10),
                self.memory(10, user_id=2),
            )
        )


if __name__ == "__main__":

    unittest.main()
