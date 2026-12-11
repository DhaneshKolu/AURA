
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from app.services.memory_decision_service import (
    MemoryDecisionService,
)

from app.services.memory_relationship import (
    MemoryRelationship,
)


class TestMemoryDecisionService(unittest.TestCase):

    def setUp(self):

        self.classifier = Mock()

        self.classifier.classify.return_value = (
            MemoryRelationship.INDEPENDENT
        )

        self.service = MemoryDecisionService(
            relationship_service=self.classifier
        )

    @staticmethod
    def candidate(
        memory_id=1,
        content="I prefer Java.",
        memory_type="PREFERENCE",
        score=0.95,
        user_id=1,
    ):

        return {
            "memory": SimpleNamespace(
                id=memory_id,
                user_id=user_id,
                content=content,
                memory_type=memory_type,
            ),
            "score": score,
        }

    def test_no_candidates(self):

        result = self.service.decide(
            1, "I prefer Java.", "PREFERENCE", []
        )

        self.assertEqual(result["action"], "CREATE")

        self.classifier.classify.assert_not_called()

    def test_verified_duplicate(self):

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(
            result["action"], "REUSE_CANDIDATE"
        )

        self.assertEqual(
            result["verified_memory_ids"], [1]
        )

        self.classifier.classify.assert_not_called()

    def test_unverified_duplicate(self):

        self.classifier.classify.return_value = (
            MemoryRelationship.DUPLICATE
        )

        result = self.service.decide(
            1,
            "Java is my preferred language.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(result["action"], "CREATE")

    def test_conflict(self):

        self.classifier.classify.return_value = (
            MemoryRelationship.CONFLICT
        )

        result = self.service.decide(
            1,
            "I no longer prefer Java.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(
            result["action"], "REVIEW_CONFLICT"
        )

        self.assertEqual(
            result["conflict_memory_ids"], [1]
        )

    def test_related_memory(self):

        self.classifier.classify.return_value = (
            MemoryRelationship.RELATED
        )

        result = self.service.decide(
            1,
            "I prefer Java for backend development.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(result["action"], "CREATE")

    def test_uncertain_memory(self):

        self.classifier.classify.return_value = (
            MemoryRelationship.UNCERTAIN
        )

        result = self.service.decide(
            1,
            "I might prefer Go.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(result["action"], "CREATE")

    def test_conflict_takes_priority(self):

        self.classifier.classify.return_value = (
            MemoryRelationship.CONFLICT
        )

        candidates = [
            self.candidate(memory_id=1),
            self.candidate(
                memory_id=2,
                content="I no longer prefer Java.",
            ),
        ]

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            candidates,
        )

        self.assertEqual(
            result["action"], "REVIEW_CONFLICT"
        )

        self.assertEqual(
            result["verified_memory_ids"], [1]
        )

        self.assertEqual(
            result["conflict_memory_ids"], [2]
        )

    def test_classification_budget(self):

        candidates = [
            self.candidate(
                memory_id=i,
                content=f"Memory {i}",
            )
            for i in range(1, 6)
        ]

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            candidates,
        )

        self.assertEqual(
            result["relationship_checks"], 2
        )

        self.assertEqual(
            self.classifier.classify.call_count, 2
        )

    def test_user_isolation(self):

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            [self.candidate(user_id=2)],
        )

        self.assertEqual(result["action"], "CREATE")

        self.classifier.classify.assert_not_called()

    def test_learning_equivalence(self):

        result = self.service.decide(
            1,
            "I am learning Redis.",
            "SKILL",
            [
                self.candidate(
                    content="I am currently learning Redis.",
                    memory_type="SKILL",
                )
            ],
        )

        self.assertEqual(
            result["action"], "REUSE_CANDIDATE"
        )

        self.classifier.classify.assert_not_called()

    def test_low_similarity_skips_llm(self):

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            [
                self.candidate(
                    content="I enjoy playing badminton.",
                    memory_type="INTEREST",
                    score=0.45,
                )
            ],
        )

        self.assertEqual(result["action"], "CREATE")

        self.assertEqual(
            result["relationship_checks"], 0
        )

        self.assertEqual(
            result["skipped_memory_ids"], [1]
        )

        self.classifier.classify.assert_not_called()

    def test_rule_based_conflict_skips_llm(self):

        result = self.service.decide(
            1,
            "I no longer prefer Java.",
            "PREFERENCE",
            [self.candidate()],
        )

        self.assertEqual(
            result["action"], "REVIEW_CONFLICT"
        )

        self.assertEqual(
            result["conflict_memory_ids"], [1]
        )

        self.classifier.classify.assert_not_called()

    def test_verified_duplicate_with_weak_candidates(self):

        candidates = [
            self.candidate(memory_id=1),
            self.candidate(
                memory_id=2,
                content="I enjoy swimming.",
                memory_type="INTEREST",
                score=0.50,
            ),
        ]

        result = self.service.decide(
            1,
            "I prefer Java.",
            "PREFERENCE",
            candidates,
        )

        self.assertEqual(
            result["action"], "REUSE_CANDIDATE"
        )

        self.assertEqual(
            result["verified_memory_ids"], [1]
        )

        self.classifier.classify.assert_not_called()

    def test_low_similarity_rule_conflict(self):

        result = self.service.decide(
            1,
            "I no longer prefer Java.",
            "PREFERENCE",
            [
                self.candidate(
                    score=0.45,
                )
            ],
        )

        self.assertEqual(
            result["action"], "REVIEW_CONFLICT"
        )

        self.classifier.classify.assert_not_called()


if __name__ == "__main__":

    unittest.main()
