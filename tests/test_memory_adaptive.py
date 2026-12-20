import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from app.agent.planner import AgentPlanner
from app.core.config import settings
from app.services.adaptive_memory import archive_suggested, priority, select
from app.services.context_service import ContextService
from app.services.memory_intent import MemoryIntentService
from app.workers.tasks import schedule_consolidation

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def memory(id=1, **fields):
    return SimpleNamespace(
        **dict(
            {
                "id": id,
                "user_id": 1,
                "status": "ACTIVE",
                "content": "I prefer Java.",
                "memory_type": "PREFERENCE",
                "access_count": 0,
                "confirmation_count": 1,
                "created_at": NOW,
                "updated_at": NOW,
                "last_confirmed_at": None,
                "last_accessed_at": None,
                "importance_score": 0.5,
            },
            **fields,
        )
    )


def rank(*rows, **kwargs):
    options = dict(
        user_id=1,
        query="What do I prefer?",
        category="PREFERENCE",
        top_k=2,
        now=NOW,
        adaptive=True,
    )
    options.update(kwargs)
    return select([dict(memory=m, score=s) for m, s in rows], **options)


class PolicyTests(unittest.TestCase):
    def test_cold_start_and_half_life(self):
        self.assertAlmostEqual(priority(memory(), NOW), 0.5)
        self.assertAlmostEqual(
            priority(memory(created_at=NOW - timedelta(days=30)), NOW), 0.35
        )

    def test_confirmation_and_future_clamp(self):
        old = NOW - timedelta(days=120)
        self.assertEqual(
            priority(memory(created_at=old, last_confirmed_at=NOW), NOW),
            priority(memory(created_at=NOW + timedelta(days=1)), NOW),
        )
        self.assertGreater(priority(memory(confirmation_count=2), NOW), 0.5)

    def test_frequency_is_bounded_and_cannot_refresh(self):
        a = priority(
            memory(
                created_at=NOW - timedelta(days=300),
                access_count=10**8,
                last_accessed_at=NOW,
            ),
            NOW,
        )
        self.assertLess(a, 0.31)
        self.assertLessEqual(
            priority(
                memory(
                    importance_score=20, access_count=10**9, confirmation_count=10**9
                ),
                NOW,
                1.02,
            ),
            1.0,
        )

    def test_no_boost_below_similarity_gate(self):
        for score in [0.4499, float("inf"), float("nan"), None]:
            self.assertEqual(
                rank(
                    (memory(importance_score=1, access_count=900), score), category=None
                ),
                [],
            )
        self.assertEqual(len(rank((memory(), 0.45), category=None)), 1)

    def test_user_status_and_category_filters(self):
        for field in (
            {"user_id": 2},
            {"status": "SUPERSEDED"},
            {"status": "CONFLICTED"},
            {"status": "ARCHIVED"},
            {"memory_type": "GOAL"},
        ):
            self.assertEqual(rank((memory(**field), None)), [])

    def test_stable_ties_and_unique_sources(self):
        rows = rank((memory(), None), (memory(2), None), (memory(2), None))
        self.assertEqual([r["id"] for r in rows], [2, 1])

    def test_focus_can_outweigh_old_popularity(self):
        rows = rank(
            (memory(importance_score=1, access_count=200), None),
            (memory(2, content="I prefer Go for backend development."), None),
            query="What do I prefer for backend development?",
            top_k=1,
        )
        self.assertEqual(rows[0]["id"], 2)

    def test_exact_budget_skips_whole_rows(self):
        cost = len(
            ContextService().build_context(memories=[{"content": memory().content}])
        )
        rows = rank(
            (memory(2, content="x" * 1000), None), (memory(), None), budget=cost
        )
        self.assertEqual([row["id"] for row in rows], [1])
        self.assertEqual(rank((memory(), None), budget=cost - 1), [])

    def test_legacy_order_for_ablation(self):
        rows = rank(
            (memory(), 0.7),
            (memory(2, importance_score=1), 0.69),
            category=None,
            adaptive=False,
        )
        self.assertEqual(rows[0]["id"], 1)
        self.assertIsNone(rows[0]["priority"])

    def test_stale_review_does_not_archive(self):
        old = NOW - timedelta(days=180)
        m = memory(created_at=old, updated_at=old, importance_score=0.2)
        self.assertTrue(archive_suggested(m, NOW))
        self.assertEqual(m.status, "ACTIVE")
        for key, value in [
            ("confirmation_count", 2),
            ("memory_type", "GOAL"),
            ("importance_score", 0.5),
            ("last_accessed_at", NOW),
            ("last_confirmed_at", NOW),
            ("status", "ARCHIVED"),
        ]:
            with patch.object(m, key, value):
                self.assertFalse(archive_suggested(m, NOW))

    def test_planner_and_category_agree(self):
        for query, kind in [
            ("Do you remember what I am currently learning?", "SKILL"),
            ("What projects am I working on?", "PROJECT"),
            ("What are my interests?", "INTEREST"),
            ("What do I prefer for backend development?", "PREFERENCE"),
            ("What do you know about me?", "PROFILE"),
        ]:
            self.assertEqual(
                AgentPlanner().plan(query).steps[0].tool_name, "memory_search"
            )
            self.assertEqual(MemoryIntentService.category(query), kind)
        self.assertEqual(
            AgentPlanner()
            .plan("What does this document say about me?")
            .steps[0]
            .tool_name,
            "document_search",
        )

    @patch("app.workers.tasks.consolidate_memory.apply_async")
    def test_maintenance_only_after_eligible_writes(self, dispatch):
        with patch.object(settings, "MEMORY_AUTO_CONSOLIDATE", True):
            schedule_consolidation(memory())
            schedule_consolidation(memory(memory_type="SKILL", status="ARCHIVED"))
            dispatch.assert_not_called()
            schedule_consolidation(memory(4, memory_type="SKILL"))
            dispatch.assert_called_once_with(args=(1, 4), retry=False)
        with patch.object(settings, "MEMORY_AUTO_CONSOLIDATE", False):
            schedule_consolidation(memory(memory_type="SKILL"))
        dispatch.assert_called_once()

    @patch("app.workers.tasks.consolidate_memory.apply_async", side_effect=RuntimeError)
    def test_dispatch_failure_does_not_raise(self, dispatch):
        with (
            patch.object(settings, "MEMORY_AUTO_CONSOLIDATE", True),
            self.assertLogs(level="ERROR"),
        ):
            schedule_consolidation(memory(memory_type="SKILL"))

    def test_working_capacity_retains_best_late_match(self):
        pool = [(memory(i), None) for i in range(1, 202)]
        pool.append((memory(202, content="I prefer Java for banking."), None))
        rows = rank(*pool, capacity=100, query="What do I prefer for banking?")
        self.assertEqual(rows[0]["id"], 202)

    def test_budget_bounds_and_inactivity(self):
        from app.services.memory_allocation import allocate

        args = (80, 150, 20, 20, 5)
        regular = allocate(*args, 0)
        self.assertLess(allocate(*args, 90)["depth"], regular["depth"])
        self.assertGreater(
            allocate(*args, 0, "compare my projects")["depth"], regular["depth"]
        )
        with patch.object(settings, "MEMORY_CONTEXT_CHARS", 200):
            self.assertEqual(allocate(*args, 0)["context_chars"], 200)
