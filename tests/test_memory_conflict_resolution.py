
import unittest

from app.services.memory_conflict_resolution import (
    MemoryConflictResolutionService,
)


class TestMemoryConflictResolution(unittest.TestCase):

    def setUp(self):

        self.service = MemoryConflictResolutionService()

    def verify(
        self,
        existing,
        incoming,
        memory_type="PREFERENCE",
        incoming_type=None,
    ):

        return self.service.verify(
            existing_content=existing,
            incoming_content=incoming,
            existing_type=memory_type,
            incoming_type=(
                incoming_type or memory_type
            ),
        )

    def test_explicit_preference_negation(self):

        self.assertTrue(self.verify(
            "I prefer Java for backend development.",
            "I no longer prefer Java for backend development.",
        ))

    def test_preference_restoration(self):

        self.assertTrue(self.verify(
            "I no longer prefer Java for backend development.",
            "I prefer Java for backend development.",
        ))

    def test_explicit_now_preference(self):

        self.assertTrue(self.verify(
            "I no longer prefer Java.",
            "I now prefer Java.",
        ))

    def test_duplicate_not_conflict(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I prefer Java.",
        ))

    def test_different_preference_value(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I prefer Python.",
        ))

    def test_additional_preference(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I also prefer Python.",
        ))

    def test_different_preference_context(self):

        self.assertFalse(self.verify(
            "I prefer Java for backend development.",
            "I no longer prefer Java for Android development.",
        ))

    def test_missing_context(self):

        self.assertFalse(self.verify(
            "I prefer Java for backend development.",
            "I no longer prefer Java.",
        ))

    def test_uncertain_preference(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I might no longer prefer Java.",
        ))

    def test_conditional_preference(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I no longer prefer Java if Python is available.",
        ))

    def test_compound_statement(self):

        self.assertFalse(self.verify(
            "I prefer Java and Python.",
            "I no longer prefer Java and Python.",
        ))

    def test_project_completion(self):

        self.assertTrue(self.verify(
            "I am building a project called AURA.",
            "I have completed a project called AURA.",
            memory_type="PROJECT",
        ))

    def test_different_projects(self):

        self.assertFalse(self.verify(
            "I am building a project called AURA.",
            "I have completed a project called NAVIGEN.",
            memory_type="PROJECT",
        ))

    def test_project_restart_not_automatically_resolved(self):

        self.assertFalse(self.verify(
            "I have completed a project called AURA.",
            "I am building a project called AURA.",
            memory_type="PROJECT",
        ))

    def test_different_memory_types(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I no longer prefer Java.",
            memory_type="PREFERENCE",
            incoming_type="FACT",
        ))

    def test_learning_different_topics(self):

        self.assertFalse(self.verify(
            "I am learning Redis.",
            "I am learning Kafka.",
            memory_type="SKILL",
        ))

    def test_goal_change_not_automatically_resolved(self):

        self.assertFalse(self.verify(
            "My career goal is to become an SDE.",
            "My career goal is to become a cloud architect.",
            memory_type="GOAL",
        ))

    def test_empty_statement(self):

        self.assertFalse(self.verify(
            "",
            "I no longer prefer Java.",
        ))

    def test_entity_case_preserved(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I no longer prefer JAVA.",
        ))

    def test_multiple_sentences(self):

        self.assertFalse(self.verify(
            "I prefer Java.",
            "I no longer prefer Java. I prefer Python.",
        ))


if __name__ == "__main__":

    unittest.main()
