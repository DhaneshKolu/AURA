
import unittest

from app.services.memory_duplicate_verification import (
    MemoryDuplicateVerificationService,
)


class TestMemoryDuplicateVerification(unittest.TestCase):

    def setUp(self):

        self.service = (
            MemoryDuplicateVerificationService()
        )

    def test_exact_duplicate(self):

        self.assertTrue(
            self.service.verify(
                "I prefer Java.",
                "I prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_whitespace_normalization(self):

        self.assertTrue(
            self.service.verify(
                "I prefer Java.",
                "  I  prefer Java.  ",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_semantic_duplicate_requires_review(self):

        self.assertFalse(
            self.service.verify(
                "I prefer Java.",
                "Java is my preferred language.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_specificity_difference(self):

        self.assertFalse(
            self.service.verify(
                "I enjoy reading novels.",
                "I enjoy reading historical novels.",
                "INTEREST",
                "INTEREST",
            )
        )

    def test_project_attribute_difference(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "My project Atlas uses FastAPI.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_quantitative_difference(self):

        self.assertFalse(
            self.service.verify(
                "I have experience with Java.",
                "I have three years of experience with Java.",
                "SKILL",
                "SKILL",
            )
        )

    def test_different_memory_types(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Kubernetes.",
                "I am learning Kubernetes.",
                "FACT",
                "SKILL",
            )
        )

    def test_negation(self):

        self.assertFalse(
            self.service.verify(
                "I prefer Java.",
                "I no longer prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_case_sensitive_values(self):

        self.assertFalse(
            self.service.verify(
                "I use variable X.",
                "I use variable x.",
                "FACT",
                "FACT",
            )
        )

    def test_invalid_input(self):

        self.assertFalse(
            self.service.verify(
                "",
                "I prefer Java.",
                "PREFERENCE",
                "PREFERENCE",
            )
        )

    def test_learning_equivalence(self):

        self.assertTrue(
            self.service.verify(
                "I am currently learning Docker.",
                "I am learning Docker.",
                "SKILL",
                "SKILL",
            )
        )

    def test_different_learning_topics(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Docker.",
                "I am learning Kubernetes.",
                "SKILL",
                "SKILL",
            )
        )

    def test_learning_negation(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Docker.",
                "I am no longer learning Docker.",
                "SKILL",
                "SKILL",
            )
        )

    def test_learning_additional_context(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Docker.",
                "I am learning Docker for deployment.",
                "SKILL",
                "SKILL",
            )
        )

    def test_learning_uncertainty(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Docker.",
                "I might start learning Docker.",
                "SKILL",
                "SKILL",
            )
        )

    def test_project_equivalence(self):

        self.assertTrue(
            self.service.verify(
                "I am building a project called Atlas.",
                "I am developing a project called Atlas.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_different_project_names(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "I am developing a project called Orion.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_project_completion(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "I have completed my project called Atlas.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_project_case_sensitivity(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "I am developing a project called atlas.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_project_additional_information(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "I am developing a project called Atlas using FastAPI.",
                "PROJECT",
                "PROJECT",
            )
        )

    def test_learning_additional_topic(self):

        self.assertFalse(
            self.service.verify(
                "I am learning Docker.",
                "I am learning Docker and Kubernetes.",
                "SKILL",
                "SKILL",
            )
        )

    def test_project_additional_state(self):

        self.assertFalse(
            self.service.verify(
                "I am building a project called Atlas.",
                "I am developing a project called Atlas but it is paused.",
                "PROJECT",
                "PROJECT",
            )
        )


if __name__ == "__main__":

    unittest.main()
