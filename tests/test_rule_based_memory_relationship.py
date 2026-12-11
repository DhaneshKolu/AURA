
import unittest

from app.services.rule_based_memory_relationship import (
    RuleBasedMemoryRelationship,
)


class TestRuleBasedMemoryRelationship(unittest.TestCase):

    def test_general_specific_preference(self):

        result = RuleBasedMemoryRelationship.classify(
            "I prefer Rust for systems programming.",
            "I prefer Rust.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(result, "RELATED")

    def test_preference_negation(self):

        result = RuleBasedMemoryRelationship.classify(
            "I prefer Java for backend development.",
            "I no longer prefer Java for backend development.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(result, "CONFLICT")

    def test_additional_preference(self):

        result = RuleBasedMemoryRelationship.classify(
            "I prefer Java for backend development.",
            "I also prefer Kotlin for backend development.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(result, "RELATED")

    def test_uncertain_preference(self):

        result = RuleBasedMemoryRelationship.classify(
            "I prefer Java.",
            "I might prefer Go in the future.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertEqual(result, "UNCERTAIN")

    def test_project_completion(self):

        result = RuleBasedMemoryRelationship.classify(
            "I am building a project called AURA.",
            "I have completed my project called AURA.",
            "PROJECT",
            "PROJECT",
        )

        self.assertEqual(result, "CONFLICT")

    def test_different_projects(self):

        result = RuleBasedMemoryRelationship.classify(
            "I am building a project called AURA.",
            "I have completed my project called NAVIGEN.",
            "PROJECT",
            "PROJECT",
        )

        self.assertIsNone(result)

    def test_same_learning_topic(self):

        result = RuleBasedMemoryRelationship.classify(
            "I am currently learning Kubernetes.",
            "I am learning Kubernetes.",
            "SKILL",
            "SKILL",
        )

        self.assertEqual(result, "DUPLICATE")

    def test_different_learning_topics(self):

        result = RuleBasedMemoryRelationship.classify(
            "I am learning distributed databases.",
            "I am learning database replication.",
            "SKILL",
            "SKILL",
        )

        self.assertIsNone(result)

    def test_different_preference_contexts(self):

        result = RuleBasedMemoryRelationship.classify(
            "I prefer Java for backend development.",
            "I prefer Python for machine learning.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertIsNone(result)

    def test_negated_additional_preference(self):

        result = RuleBasedMemoryRelationship.classify(
            "I no longer prefer Java.",
            "I also prefer Kotlin.",
            "PREFERENCE",
            "PREFERENCE",
        )

        self.assertIsNone(result)

if __name__ == "__main__":

    unittest.main()
        