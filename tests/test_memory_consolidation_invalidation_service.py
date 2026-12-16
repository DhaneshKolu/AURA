
import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.services.memory_consolidation_invalidation_service import (
    MemoryConsolidationInvalidationService,
)


class TestMemoryConsolidationInvalidationService(
    unittest.TestCase
):

    def setUp(self):

        self.db = MagicMock()

        self.service = (
            MemoryConsolidationInvalidationService(
                self.db
            )
        )

        self.first = SimpleNamespace(
            id=101,
            user_id=1,
            status="ACTIVE",
            invalidated_at=None,
            invalidation_reason=None,
            updated_at=None,
        )

        self.second = SimpleNamespace(
            id=102,
            user_id=1,
            status="ACTIVE",
            invalidated_at=None,
            invalidation_reason=None,
            updated_at=None,
        )

        self.source_query = MagicMock()

        self.source_query.filter.return_value = (
            self.source_query
        )

        self.source_query.distinct.return_value = (
            self.source_query
        )

        self.source_query.all.return_value = [
            (101,),
            (102,),
        ]

        self.consolidation_query = MagicMock()

        self.consolidation_query.filter.return_value = (
            self.consolidation_query
        )

        self.consolidation_query.order_by.return_value = (
            self.consolidation_query
        )

        self.consolidation_query.populate_existing.return_value = (
            self.consolidation_query
        )

        self.consolidation_query.with_for_update.return_value = (
            self.consolidation_query
        )

        self.consolidation_query.all.return_value = [
            self.first,
            self.second,
        ]

        def query_model(model):

            if model is MemoryConsolidation:

                return self.consolidation_query

            return self.source_query

        self.db.query.side_effect = query_model

    def invalidate(self):

        return self.service.invalidate_by_source(
            user_id=1,
            source_memory_id=10,
            reason="SOURCE_KNOWLEDGE_CHANGED",
        )

    def test_dependent_consolidations_invalidated(self):

        result = self.invalidate()

        self.assertEqual(
            result,
            [101, 102],
        )

        self.assertEqual(
            self.first.status,
            "INVALIDATED",
        )

        self.assertEqual(
            self.second.status,
            "INVALIDATED",
        )

    def test_invalidation_timestamp(self):

        self.invalidate()

        self.assertIsNotNone(
            self.first.invalidated_at
        )

    def test_invalidation_reason(self):

        self.invalidate()

        self.assertEqual(
            self.first.invalidation_reason,
            "SOURCE_KNOWLEDGE_CHANGED",
        )

    def test_updated_timestamp(self):

        self.invalidate()

        self.assertEqual(
            self.first.updated_at,
            self.first.invalidated_at,
        )

    def test_cross_user_consolidation_excluded(self):

        self.second.user_id = 2

        result = self.invalidate()

        self.assertEqual(
            result,
            [101],
        )

        self.assertEqual(
            self.second.status,
            "ACTIVE",
        )

    def test_already_invalidated_unchanged(self):

        self.first.status = "INVALIDATED"

        self.first.invalidation_reason = (
            "ORIGINAL_REASON"
        )

        result = self.invalidate()

        self.assertEqual(
            result,
            [102],
        )

        self.assertEqual(
            self.first.invalidation_reason,
            "ORIGINAL_REASON",
        )

    def test_rejected_consolidation_unchanged(self):

        self.first.status = "REJECTED"

        result = self.invalidate()

        self.assertEqual(
            result,
            [102],
        )

        self.assertEqual(
            self.first.status,
            "REJECTED",
        )

    def test_pending_consolidation_unchanged(self):

        self.first.status = "PENDING"

        result = self.invalidate()

        self.assertEqual(
            result,
            [102],
        )

    def test_no_dependent_consolidations(self):

        self.source_query.all.return_value = []

        result = self.invalidate()

        self.assertEqual(result, [])

        self.db.flush.assert_not_called()

    def test_empty_source_list(self):

        result = self.service.invalidate_by_sources(
            user_id=1,
            source_memory_ids=[],
            reason="SOURCE_DELETED",
        )

        self.assertEqual(result, [])

        self.db.query.assert_not_called()

    def test_multiple_sources(self):

        result = self.service.invalidate_by_sources(
            user_id=1,
            source_memory_ids=[10, 11, 12],
            reason="SOURCE_SUPERSEDED",
        )

        self.assertEqual(
            result,
            [101, 102],
        )

    def test_duplicate_source_ids(self):

        result = self.service.invalidate_by_sources(
            user_id=1,
            source_memory_ids=[10, 10, 11],
            reason="SOURCE_SUPERSEDED",
        )

        self.assertEqual(
            result,
            [101, 102],
        )

    def test_invalid_source_id(self):

        with self.assertRaises(ValueError):

            self.service.invalidate_by_source(
                user_id=1,
                source_memory_id=-1,
                reason="SOURCE_DELETED",
            )

        self.db.query.assert_not_called()

    def test_invalid_user_id(self):

        with self.assertRaises(ValueError):

            self.service.invalidate_by_source(
                user_id=0,
                source_memory_id=10,
                reason="SOURCE_DELETED",
            )

    def test_invalid_reason(self):

        with self.assertRaises(ValueError):

            self.service.invalidate_by_source(
                user_id=1,
                source_memory_id=10,
                reason="",
            )

    def test_no_independent_transaction_commit(self):

        self.invalidate()

        self.db.commit.assert_not_called()

        self.db.rollback.assert_not_called()

    def test_changes_flushed(self):

        self.invalidate()

        self.db.flush.assert_called_once()

    def test_consolidations_locked(self):

        self.invalidate()

        self.consolidation_query \
            .with_for_update.assert_called_once()

    def test_database_failure_propagated(self):

        self.db.flush.side_effect = RuntimeError(
            "Database failure"
        )

        with self.assertRaises(RuntimeError):

            self.invalidate()

        self.db.commit.assert_not_called()

        self.db.rollback.assert_not_called()

    def test_repeated_invalidation(self):

        first_result = self.invalidate()

        second_result = self.invalidate()

        self.assertEqual(
            first_result,
            [101, 102],
        )

        self.assertEqual(
            second_result,
            [],
        )


if __name__ == "__main__":

    unittest.main()
