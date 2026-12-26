"""A requested output format is independent of document scope and model votes."""

from unittest.mock import patch
from uuid import uuid4

from test_memory_flow import StudyCase

from app.agent.planner import AgentPlanner
from app.agent.semantic import Decision, semantic_planner
from app.core.config import settings
from app.services.conversation_intents import document_intent
from app.services.qdrant_service import QdrantService
from app.services.retrieval_service import RetrievalService
from evaluation.check_semantic_chat import OUTLINE, check_outline


class OutlineRequests(StudyCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(settings, "SEMANTIC_ROUTING", True))
        self.decide = self.enterContext(
            patch.object(
                semantic_planner,
                "decide",
                return_value=Decision("overview", 0.45, 0.13, [1.0] + [0.0] * 383),
            )
        )
        # Reproduce the old resolver disagreement if the direct path regresses.
        self.generate.return_value = '{"intent":"lesson"}'
        self.notes = self.study_document(
            text=(
                "A matrix determinant equals the product of its eigenvalues. "
                "Building a binary heap takes linear time. "
                "Strict locking prevents cascading rollbacks."
            )
        )
        self.other = self.study_document(
            text="Chlorophyll in plants absorbs light for photosynthesis."
        )

    def ask(self, question, **options):
        options.setdefault("document_id", self.notes)
        options.setdefault("mode", "study")
        response = self.client.post("chat", json={"question": question, **options})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_reported_request_summarizes_and_replays_without_model(self):
        params = {"request_id": str(uuid4()), "top_k": 2}
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            reply = self.ask(OUTLINE, **params)
            check_outline(self, reply)
            self.assertEqual([s["document_id"] for s in reply["sources"]], [self.notes])
            self.assertEqual(self.ask(OUTLINE, **params), reply)
        self.decide.assert_not_called()
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_short_formats_use_the_selected_file_even_while_indexing(self):
        doc = self.study_document(
            status="PROCESSING",
            text=(
                "Chlorophyll absorbs light in plant leaves. Water enters through the roots. "
                "Photosynthesis converts sunlight into chemical energy. Plants release oxygen during photosynthesis."
            ),
        )
        for question in (
            "Could you please give me a brief outline of this PDF?",
            "Write a concise recap of the key ideas from my notes.",
            "Show a quick overview of the main topics in here",
            "A brief outline in this file",
            "Make a short summary of the important points",
            "Prepare a short synopsis of this file.",
        ):
            with self.subTest(question=question):
                reply = self.ask(question, document_id=doc, mode="auto")
                self.assertEqual(reply["steps"][-1]["tool"], "summarize")
                self.assertLessEqual(reply["answer"].count("•"), 3)
                self.assertEqual([s["document_id"] for s in reply["sources"]], [doc])
                self.assertNotIn("matrix", reply["answer"])
        self.decide.assert_not_called()
        self.generate.assert_not_called()

    def test_named_topic_stays_in_search_and_literal_fallback(self):
        with (
            patch.object(RetrievalService, "search", return_value=[]) as lookup,
            patch.object(
                RetrievalService, "get_all_user_chunks", side_effect=AssertionError
            ),
        ):
            reply = self.ask("Make a brief outline of binary heap in this PDF")
            self.assertEqual(lookup.call_args.kwargs["query"], "binary heap")
            self.assertEqual(lookup.call_args.kwargs["document_id"], self.notes)
            self.assertEqual(reply["steps"][0]["method"], "literal")
            self.assertIn("binary heap", reply["answer"])
            self.assertNotIn("matrix", reply["answer"].lower())
            self.assertNotIn("locking", reply["answer"].lower())
            miss = self.ask(
                "Give me a short outline of chlorophyll from this document", mode="auto"
            )
            self.assertEqual(lookup.call_args.kwargs["query"], "chlorophyll")
            self.assertFalse(miss["sources"])
            self.assertNotIn("matrix", miss["answer"])
        self.generate.assert_not_called()

    def test_outline_uses_the_subject_for_dense_retrieval(self):
        network = self.study_document(
            text="TCP delivers bytes in order. UDP does not guarantee delivery."
        )
        service = QdrantService()
        service.create_collection()
        vector = [1.0] + [0.0] * 383
        with self.sessions() as db:
            for doc in (network, self.notes):
                (source,) = RetrievalService().get_all_user_chunks(db, 1, doc)
                service.upsert_chunk(
                    source["chunk_id"], vector, {**source, "user_id": 1}
                )
        with patch("app.services.retrieval_service.EmbeddingService") as encoder:
            embed = encoder.return_value.embed_text
            embed.return_value = vector
            for question in (
                "Outline TCP",
                "Give me a quick outline of the main points about TCP from my notes",
            ):
                with self.subTest(question=question):
                    embed.reset_mock()
                    reply = self.ask(question, document_id=network)
                    embed.assert_called_once_with("TCP")
                    self.assertEqual(
                        [s["document_id"] for s in reply["sources"]], [network]
                    )
                    self.assertEqual(reply["steps"][-1]["tool"], "summarize")
                    self.assertIn("TCP delivers bytes in order. [1]", reply["answer"])
                    self.assertNotIn("UDP", reply["answer"])
        self.generate.assert_not_called()

    def test_named_outline_without_files_preserves_auto_chat(self):
        self.login(2)
        self.generate.return_value = "A talk about the oceans."
        reply = self.ask(
            "Write a short outline of marine biology", mode="auto", document_id=None
        )
        self.assertEqual(reply["steps"][-1]["tool"], "general_chat")
        self.assertFalse(reply["sources"])

    def test_explicit_general_mode_cannot_read_file(self):
        reply = self.ask(OUTLINE, mode="general")
        self.assertEqual(reply["steps"][-1]["tool"], "mode_hint")
        self.assertEqual(reply["sources"], [])
        self.generate.assert_not_called()

    def test_describing_a_format_is_not_requesting_it(self):
        for question in (
            "What is an outline?",
            "How do I write a synopsis?",
            "Does the report have a summary?",
            "Explain why the outline matters.",
        ):
            self.assertIsNone(document_intent(question))
            self.assertEqual(
                AgentPlanner().plan(question).steps[-1].tool_name, "generate"
            )

    def test_real_lessons_are_still_lessons(self):
        self.generate.return_value = "Building a binary heap takes linear time. [1]"
        reply = self.ask("Can you explain the things somewhat deeper?")
        self.assertEqual(reply["steps"][-1]["tool"], "explain")
        self.assertIn("binary heap", reply["answer"])
        self.generate.assert_called_once()
