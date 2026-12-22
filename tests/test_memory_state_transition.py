
import unittest

from types import SimpleNamespace
from datetime import datetime, timezone, timedelta

from app.memory.constants import MemoryStatus

from app.services.memory_state_transition import (
    MemoryStateTransitionService,
)


class TestMemoryStateTransition(unittest.TestCase):

    def setUp(self):

        self.service = MemoryStateTransitionService()

        self.now = datetime.now(timezone.utc)

        self.old = self.make_memory(
            memory_id=1,
            content="I prefer Java for backend development.",
            created_at=self.now - timedelta(minutes=1),
        )

        self.new = self.make_memory(
            memory_id=2,
            content=(
                "I no longer prefer Java "
                "for backend development."
            ),
            created_at=self.now,
        )

    def make_memory(
        self,
        memory_id,
        content,
        created_at,
        user_id=1,
        memory_type="PREFERENCE",
        status="ACTIVE",
    ):

        return SimpleNamespace(
            id=memory_id,
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            status=status,
            created_at=created_at,
            superseded_by_id=None,
            superseded_at=None,
            confirmation_count=1,
            last_confirmed_at=created_at,
            access_count=0,
        )

    def test_mixed_utc_timestamps_keep_instant_and_id_order(self):
        # SQLite returns UTC without tzinfo. A freshly flushed value retains it.
        self.old.created_at = self.now.replace(tzinfo=None)
        offset = timezone(timedelta(hours=5, minutes=30))
        self.new.created_at = self.now.astimezone(offset)
        self.assertTrue(self.service.can_supersede(self.old, self.new))
        self.new.created_at -= timedelta(seconds=1)
        self.assertFalse(self.service.can_supersede(self.old, self.new))
        self.old.created_at = self.now.astimezone(offset)
        self.new.created_at = (self.now + timedelta(seconds=1)).replace(tzinfo=None)
        self.assertTrue(self.service.can_supersede(self.old, self.new))

    def test_verified_supersession(self):

        self.assertTrue(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

        self.assertEqual(
            self.old.status,
            MemoryStatus.SUPERSEDED.value,
        )

        self.assertEqual(
            self.old.superseded_by_id,
            self.new.id,
        )

        self.assertIsNotNone(
            self.old.superseded_at
        )

        self.assertEqual(
            self.new.status,
            MemoryStatus.ACTIVE.value,
        )

    def test_cross_user_supersession(self):

        self.new.user_id = 2

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

        self.assertEqual(self.old.status, "ACTIVE")

    def test_self_supersession(self):

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.old,
            )
        )

    def test_historical_replacement_rejected(self):

        self.new.created_at = (
            self.old.created_at - timedelta(minutes=1)
        )

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_already_superseded_memory(self):

        self.old.status = "SUPERSEDED"

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_inactive_replacement(self):

        self.new.status = "ARCHIVED"

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_unverified_conflict(self):

        self.new.content = (
            "I prefer Python for backend development."
        )

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

        self.assertIsNone(
            self.old.superseded_by_id
        )

    def test_missing_memory(self):

        self.assertFalse(
            self.service.supersede(
                None,
                self.new,
            )
        )

    def test_missing_memory_id(self):

        self.new.id = None

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_existing_supersession_link(self):

        self.old.superseded_by_id = 10

        self.assertFalse(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_confirmation(self):

        previous_confirmation = (
            self.old.last_confirmed_at
        )

        self.assertTrue(
            self.service.confirm(
                memory=self.old,
                user_id=1,
                incoming_content=self.old.content,
                incoming_type="PREFERENCE",
            )
        )

        self.assertEqual(
            self.old.confirmation_count,
            2,
        )

        self.assertGreater(
            self.old.last_confirmed_at,
            previous_confirmation,
        )

        self.assertEqual(
            self.old.access_count,
            0,
        )

    def test_cross_user_confirmation(self):

        self.assertFalse(
            self.service.confirm(
                memory=self.old,
                user_id=2,
                incoming_content=self.old.content,
                incoming_type="PREFERENCE",
            )
        )

        self.assertEqual(
            self.old.confirmation_count,
            1,
        )

    def test_historical_confirmation(self):

        self.old.status = "SUPERSEDED"

        self.assertFalse(
            self.service.confirm(
                memory=self.old,
                user_id=1,
                incoming_content=self.old.content,
                incoming_type="PREFERENCE",
            )
        )

    def test_conflicting_confirmation(self):

        self.assertFalse(
            self.service.confirm(
                memory=self.old,
                user_id=1,
                incoming_content=self.new.content,
                incoming_type="PREFERENCE",
            )
        )

        self.assertEqual(
            self.old.confirmation_count,
            1,
        )

    def test_original_content_preserved(self):

        original_content = self.old.content

        self.assertTrue(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

        self.assertEqual(
            self.old.content,
            original_content,
        )

    def test_same_timestamp_higher_id(self):

        self.new.created_at = self.old.created_at

        self.assertTrue(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

    def test_preference_restoration(self):

        self.assertTrue(
            self.service.supersede(
                self.old,
                self.new,
            )
        )

        restored = self.make_memory(
            memory_id=3,
            content=self.old.content,
            created_at=(
                self.now + timedelta(minutes=1)
            ),
        )

        self.assertTrue(
            self.service.supersede(
                self.new,
                restored,
            )
        )

        self.assertEqual(self.old.status, "SUPERSEDED")
        self.assertEqual(self.new.status, "SUPERSEDED")
        self.assertEqual(restored.status, "ACTIVE")

        self.assertEqual(self.old.superseded_by_id, 2)
        self.assertEqual(self.new.superseded_by_id, 3)


if __name__ == "__main__":

    unittest.main()

