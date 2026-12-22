
import json
import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock

from app.models.user import User
from app.models.memory import Memory

from app.models.memory_consolidation import (
    MemoryConsolidation,
)

from app.models.memory_consolidation_source import (
    MemoryConsolidationSource,
)

from app.services.memory_consolidation_service import (
    MemoryConsolidationService,
)


class TestMemoryConsolidationService(
    unittest.TestCase
):

    def setUp(self):

        self.db = MagicMock()

        self.service = MemoryConsolidationService(
            self.db
        )

        self.user = SimpleNamespace(id=1)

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

        self.user_query = MagicMock()

        self.user_query.filter.return_value = (
            self.user_query
        )

        self.user_query.with_for_update.return_value = (
            self.user_query
        )

        self.user_query.first.return_value = (
            self.user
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

        self.memory_query.with_for_update.return_value = (
            self.memory_query
        )

        self.memory_query.all.return_value = [
            self.first,
            self.second,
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

        self.consolidation_query.all.return_value = []

        self.source_query = MagicMock()

        self.source_query.filter.return_value = (
            self.source_query
        )

        self.source_query.populate_existing.return_value = (
            self.source_query
        )

        self.source_query.all.return_value = []

        self.db.query.side_effect = {
            User: self.user_query,
            Memory: self.memory_query,
            MemoryConsolidation: self.consolidation_query,
            MemoryConsolidationSource: self.source_query,
        }.__getitem__

        self.added = []

        def add_record(record):

            self.added.append(record)

        self.db.add.side_effect = add_record

        def flush_records():

            for record in self.added:

                if isinstance(
                    record,
                    MemoryConsolidation,
                ):

                    record.id = 100

        self.db.flush.side_effect = flush_records

    def create(self, source_ids=None):

        if source_ids is None:

            source_ids = [1, 2]

        return self.service.create_consolidation(
            user_id=1,
            source_ids=source_ids,
        )

    def test_successful_creation(self):

        result = self.create()

        self.assertTrue(result["success"])

        self.assertEqual(
            result["action"],
            "CREATE",
        )

        self.assertEqual(
            result["consolidation_id"],
            100,
        )

        self.db.commit.assert_called_once()

    def test_consolidated_content(self):

        result = self.create()

        self.assertEqual(
            result["content"],
            "I am learning Redis for caching.",
        )

    def test_active_status(self):

        self.create()

        consolidation = self.added[0]

        self.assertEqual(
            consolidation.status,
            "ACTIVE",
        )

        self.assertIsNotNone(
            consolidation.validated_at
        )

    def test_source_count(self):

        self.create()

        self.assertEqual(
            self.added[0].source_count,
            2,
        )

    def test_generation_method(self):

        self.create()

        self.assertEqual(
            self.added[0].generation_method,
            "DETERMINISTIC_V1",
        )

    def test_provenance_records_created(self):

        self.create()

        sources = [
            record
            for record in self.added
            if isinstance(
                record,
                MemoryConsolidationSource,
            )
        ]

        self.assertEqual(
            len(sources),
            2,
        )

        self.assertEqual(
            [
                source.source_memory_id
                for source in sources
            ],
            [1, 2],
        )

        for source in sources:

            self.assertEqual(
                source.consolidation_id,
                100,
            )

            self.assertEqual(
                source.user_id,
                1,
            )

            self.assertEqual(
                len(source.source_content_hash),
                64,
            )

    def test_validation_details(self):

        self.create()

        details = json.loads(
            self.added[0].validation_details
        )

        self.assertTrue(details["valid"])

        self.assertEqual(
            details["preservation_rate"],
            100.0,
        )

        self.assertEqual(
            details["unsupported_information_rate"],
            0.0,
        )

        self.assertEqual(
            details["source_ids"],
            [1, 2],
        )

        self.assertEqual(
            set(details["source_hashes"]),
            {"1", "2"},
        )

    def test_invalid_user_id(self):

        result = self.service.create_consolidation(
            user_id=0,
            source_ids=[1, 2],
        )

        self.assertFalse(result["success"])

        self.db.query.assert_not_called()

    def test_missing_user(self):

        self.user_query.first.return_value = None

        result = self.create()

        self.assertEqual(
            result["reason"],
            "USER_NOT_FOUND",
        )

        self.db.rollback.assert_called_once()

    def test_duplicate_source_ids(self):

        result = self.create([1, 1])

        self.assertEqual(
            result["reason"],
            "DUPLICATE_SOURCE_ID",
        )

        self.db.add.assert_not_called()

    def test_invalid_source_id(self):

        result = self.create([1, -2])

        self.assertEqual(
            result["reason"],
            "INVALID_SOURCE_ID",
        )

    def test_invalid_group_size(self):

        result = self.create([1])

        self.assertEqual(
            result["reason"],
            "INVALID_GROUP_SIZE",
        )

    def test_missing_source(self):

        self.memory_query.all.return_value = [
            self.first
        ]

        result = self.create()

        self.assertEqual(
            result["reason"],
            "SOURCE_NOT_FOUND_OR_NOT_OWNED",
        )

        self.db.commit.assert_not_called()

    def test_cross_user_source(self):

        self.second.user_id = 2

        result = self.create()

        self.assertFalse(result["success"])

        self.db.add.assert_not_called()

    def test_inactive_source(self):

        self.second.status = "SUPERSEDED"

        result = self.create()

        self.assertEqual(
            result["reason"],
            "INACTIVE_MEMORY",
        )

        self.db.commit.assert_not_called()

    def test_incompatible_sources(self):

        self.second.content = (
            "I am learning PostgreSQL for caching."
        )

        result = self.create()

        self.assertFalse(result["success"])

        self.db.add.assert_not_called()

    def test_temporal_expansion_rejected(self):

        self.first.content = (
            "I am currently learning Redis."
        )

        result = self.create()

        self.assertFalse(result["success"])

        self.assertEqual(
            result["reason"],
            "UNSUPPORTED_INFORMATION",
        )

        self.db.add.assert_not_called()

        self.db.rollback.assert_called_once()

    def test_source_order_normalized(self):

        result = self.create([2, 1])

        self.assertEqual(
            result["source_ids"],
            [1, 2],
        )

    def test_existing_consolidation_reused(self):

        from app.services.memory_source_fingerprint import (
            MemorySourceFingerprint,
        )

        existing = SimpleNamespace(
            id=200,
            content="I am learning Redis for caching.",
            source_count=2,
            validated_at=True,
        )

        self.consolidation_query.all.return_value = [
            existing
        ]

        self.source_query.all.return_value = [
            SimpleNamespace(
                source_memory_id=memory.id,

                source_content_hash=(
                    MemorySourceFingerprint
                    .from_memory(memory)
                ),
            )
            for memory in [
                self.first,
                self.second,
            ]
        ]
        existing.validation_details = json.dumps({
            "valid": True,
            "validation_method": "STRUCTURED_VALIDATION_V1",
            "source_ids": [1, 2],
            "source_hashes": {
                str(memory.id):
                    MemorySourceFingerprint.from_memory(memory)
                for memory in [self.first, self.second]
            },
        })

        result = self.create()

        self.assertEqual(
            result["action"],
            "REUSE",
        )

        self.assertEqual(
            result["consolidation_id"],
            200,
        )

        self.db.add.assert_not_called()

    def test_incomplete_provenance_not_reused(self):

        existing = SimpleNamespace(
            id=200,
            content="I am learning Redis for caching.",
            source_count=2,
            validated_at=True,
        )

        self.consolidation_query.all.return_value = [
            existing
        ]

        self.source_query.all.return_value = []

        result = self.create()

        self.assertEqual(
            result["action"],
            "CREATE",
        )

    def test_original_memories_unchanged(self):

        before = [
            vars(self.first).copy(),
            vars(self.second).copy(),
        ]

        self.create()

        after = [
            vars(self.first).copy(),
            vars(self.second).copy(),
        ]

        self.assertEqual(
            before,
            after,
        )

    def test_database_failure_rolls_back(self):

        self.db.flush.side_effect = RuntimeError(
            "Database failure"
        )

        with self.assertLogs("app.services.memory_consolidation_service", level="ERROR") as logs:
            with self.assertRaisesRegex(RuntimeError, "Database failure"):
                self.create()
        self.assertIn("Persistence failed", logs.output[0])

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    def test_provenance_failure_rolls_back(self):

        def add_record(record):

            if isinstance(
                record,
                MemoryConsolidationSource,
            ):

                raise RuntimeError(
                    "Provenance failure"
                )

            self.added.append(record)

        self.db.add.side_effect = add_record

        with self.assertLogs("app.services.memory_consolidation_service", level="ERROR") as logs:
            with self.assertRaisesRegex(RuntimeError, "Provenance failure"):
                self.create()
        self.assertIn("Persistence failed", logs.output[0])

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    def test_user_and_sources_locked(self):

        self.create()

        self.user_query.with_for_update.assert_called_once()

        self.memory_query.with_for_update.assert_called_once()


if __name__ == "__main__":

    unittest.main()
