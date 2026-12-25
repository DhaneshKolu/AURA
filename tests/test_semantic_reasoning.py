"""Intent decisions, grounded multi-turn behavior and privacy through /chat."""

import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from test_memory_flow import StudyCase

from app.agent.semantic import Decision, SemanticPlanner, semantic_planner
from app.agent.intent_classifier import ENCODER, INTENTS, load_weights, scores
from app.core.config import settings
from app.models import DocumentChunk
from app.services.qdrant_service import QdrantService
from app.services.retrieval_service import RetrievalService


VECTOR = [1.0] + [0.0] * 383
TCP = "TCP ensures ordered delivery using sequence numbers. TCP retransmits dropped packets."
UDP = "UDP sends datagrams without guaranteeing delivery. UDP can lose packets."


class PlannerTests(unittest.TestCase):
    def test_classifier_embeds_once_per_request_including_cold_start(self):
        load_weights.cache_clear()
        with patch("app.agent.semantic.EmbeddingService") as cls:
            encoder = cls.return_value
            encoder.MODEL_NAME = ENCODER
            encoder.embed_text.return_value = VECTOR
            planner = SemanticPlanner()
            first = planner.decide("first")
            second = planner.decide("second")
            self.assertEqual(first.vector, VECTOR)
            self.assertIn(second.intent, INTENTS)
            encoder.embed_texts.assert_not_called()
            self.assertEqual(encoder.embed_text.call_count, 2)
            self.assertEqual(load_weights.cache_info().misses, 1)
            self.assertEqual(load_weights.cache_info().hits, 1)
            self.assertFalse(Decision("quiz", 0.30, 0.20, VECTOR).confident)
            self.assertFalse(Decision("compare", 0.75, 0.01, VECTOR).confident)

    def test_classifier_rejects_incompatible_input(self):
        for vector in [[0], [float("nan")] * 384, [float("inf")] * 384]:
            with self.assertRaises(ValueError):
                scores("example", vector)
        with patch("app.agent.semantic.EmbeddingService") as cls:
            cls.return_value.MODEL_NAME = "different-model"
            with self.assertRaises(ValueError):
                SemanticPlanner().decide("example")
            cls.return_value.embed_text.assert_not_called()

    def test_training_is_separate_from_evaluation(self):
        from evaluation.train_intent import EXAMPLES
        from evaluation.evaluate_semantic import CASES, CHALLENGE, HOLDOUT
        from evaluation.semantic_validation import VALIDATION

        groups = json.loads(EXAMPLES.read_text(encoding="utf-8"))
        train = {q.casefold().strip() for cases in groups.values() for q in cases}
        for dataset in (CASES, CHALLENGE, HOLDOUT, VALIDATION):
            held = {q.casefold().strip() for cases in dataset.values() for q in cases}
            self.assertFalse(train & held)
        self.assertEqual(set(groups), set(INTENTS))

    def test_rejects_unknown_actions_and_extra_fields(self):
        for output in (
            '{"intent":"memory_search"}',
            '{"intent":"overview","user_id":2}',
            "hello",
        ):
            with patch("app.agent.semantic.LLMService.generate", return_value=output):
                with self.assertRaises(ValueError):
                    SemanticPlanner.resolve("what now?", [])


class ReasoningTests(StudyCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(settings, "SEMANTIC_ROUTING", True))
        self.decide = self.enterContext(patch.object(semantic_planner, "decide"))
        self.decision("question", 0.25, 0.01)
        self.doc = self.study_document(n=2)
        with self.sessions() as db:
            rows = (
                db.query(DocumentChunk)
                .filter_by(document_id=self.doc)
                .order_by(DocumentChunk.chunk_index)
                .all()
            )
            rows[0].content, rows[1].content = TCP, UDP
            db.commit()
            self.tcp, self.udp = RetrievalService().get_all_user_chunks(db, 1, self.doc)

    def decision(self, name, score=0.7, margin=0.2):
        self.decide.return_value = Decision(name, score, margin, VECTOR)

    def ask(self, question, **fields):
        fields.setdefault("document_id", self.doc)
        response = self.client.post("chat", json={"question": question, **fields})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def prior(self, question="What is TCP?", source=None, **fields):
        self.generate.return_value = "Unverified earlier assistant content [1]"
        with patch.object(
            RetrievalService, "search", return_value=[source or self.tcp]
        ):
            first = self.ask(question, **fields)
        self.generate.reset_mock()
        self.delay.reset_mock()
        return first["conversation_id"]

    def test_fast_paths_do_not_invoke_semantic_planning(self):
        for q in (
            "Hello, my name is Dhanesh",
            "Summarize this PDF",
            "quiz me",
            "What am I learning?",
        ):
            self.assertIsNone(self.ask(q)["routing"])
        self.generate.return_value = "Here is a general answer."
        self.ask("Why do leaves change colour?", mode="general")
        self.decide.assert_not_called()

    def test_vector_reused_against_real_embedded_qdrant(self):
        service = QdrantService()
        service.create_collection()
        for source in (self.tcp, self.udp):
            service.upsert_chunk(source["chunk_id"], VECTOR, {**source, "user_id": 1})
        self.generate.return_value = "TCP uses sequence numbers. [1]"
        with patch(
            "app.services.retrieval_service.EmbeddingService",
            side_effect=AssertionError,
        ):
            reply = self.ask("What is TCP?", top_k=1)
        self.assertEqual(len(reply["sources"]), 1)
        self.assertEqual(reply["routing"]["intent"], "question")
        self.assertNotIn("vector", json.dumps(reply["routing"]))
        self.generate.assert_called_once()

    def test_close_call_uses_constrained_decision_no_file_text_and_replays(self):
        self.decision("quiz", 0.57, 0.01)
        self.generate.return_value = '{"intent":"overview"}'
        params = {"request_id": str(uuid4())}
        q = "Give me a bird's eye view of the reading"
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            reply = self.ask(q, **params)
            self.assertEqual(self.ask(q, **params), reply)
        self.assertEqual(reply["routing"]["via"], "ollama")
        self.assertEqual(reply["steps"][-1]["tool"], "summarize")
        self.assertIn("TCP", reply["answer"])
        self.assertIsNone(reply["quiz"])
        self.generate.assert_called_once()
        call = self.generate.call_args
        self.assertNotIn("TCP", call.args[0])
        self.assertEqual(call.kwargs["max_tokens"], 24)
        self.assertFalse(call.kwargs["schema"]["additionalProperties"])

    def test_semantic_tool_selection_uses_actual_file(self):
        for intent, question, tool in [
            ("overview", "What should I take away from reading this?", "summarize"),
            ("quiz", "Put my knowledge to the test", "quiz"),
            ("flashcards", "Build a spaced repetition deck", "flashcards"),
            ("lesson", "I can't wrap my head around the explanation", "explain"),
        ]:
            with self.subTest(intent=intent):
                self.decision(intent)
                self.generate.return_value = "TCP ensures ordered delivery. [1]"
                reply = self.ask(question)
                self.assertEqual(reply["routing"]["via"], "encoder")
                self.assertEqual(reply["steps"][-1]["tool"], tool)
                self.assertTrue(reply["sources"])
                self.assertEqual(
                    {s["document_id"] for s in reply["sources"]}, {self.doc}
                )

    def test_resolved_followup_combines_verified_evidence_with_new_hits(self):
        cid = self.prior()
        self.decision("lesson", 0.28, 0.01)
        self.generate.side_effect = [
            '{"intent":"follow"}',
            "TCP retransmits dropped packets [1]. UDP can lose packets [2].",
        ]
        q = "Suppose some packets never arrived?"
        with patch.object(
            RetrievalService, "search", return_value=[self.udp, self.tcp]
        ) as lookup:
            reply = self.ask(q, conversation_id=cid)
        self.assertEqual(reply["routing"]["via"], "ollama")
        self.assertEqual(reply["steps"][-1]["method"], "contextual")
        self.assertEqual([s["content"] for s in reply["sources"]], [TCP, UDP])
        self.assertIn("What is TCP?", lookup.call_args.args[1])
        classify, answer = [call.args[0] for call in self.generate.call_args_list]
        self.assertIn("What is TCP?", classify)
        self.assertNotIn(TCP, classify)
        for text in (q, TCP, UDP):
            self.assertIn(text, answer)
        self.assertNotIn("Unverified earlier", classify + answer)
        self.delay.assert_not_called()

    def test_comparison_requires_both_sources_and_two_real_topics(self):
        cid = self.prior()
        self.decision("compare")
        q = "How do those two stack up against each other?"
        self.assertEqual(
            self.ask(q, conversation_id=cid)["steps"][-1]["method"], "clarify"
        )
        self.generate.assert_not_called()
        self.decision("question")
        cid = self.prior()
        self.prior("What is UDP?", self.udp, conversation_id=cid)
        self.decision("compare")
        self.generate.return_value = "UDP can lose packets. [1]"
        reply = self.ask(q, conversation_id=cid)
        self.assertEqual(reply["steps"][-1]["method"], "context_fallback")
        self.assertIn(TCP, reply["answer"])
        self.assertIn(UDP, reply["answer"])
        self.generate.return_value = (
            "UDP may lose packets [1]. TCP retransmits dropped packets [2]."
        )
        accepted = self.ask(q, conversation_id=cid)
        self.assertEqual(accepted["steps"][-1]["method"], "contextual")
        self.assertEqual(accepted["answer"], self.generate.return_value)

    def test_no_earlier_file_or_deleted_citation_may_reach_the_model(self):
        for change in ["switch", "deleted", "ownership"]:
            with self.subTest(change=change):
                self.decision("question")
                doc = self.study_document(text=TCP)
                with self.sessions() as db:
                    source = RetrievalService().get_all_user_chunks(db, 1, doc)[0]
                cid = self.prior(source=source, document_id=doc)
                self.decision("follow")
                if change == "switch":
                    doc = self.doc
                else:
                    with self.sessions.begin() as db:
                        row = db.get(DocumentChunk, source["chunk_id"])
                        if change == "deleted":
                            db.delete(row)
                        else:
                            row.document_id = self.study_document(user=2)
                reply = self.ask(
                    "Then why is it used?", document_id=doc, conversation_id=cid
                )
                self.assertEqual(reply["sources"], [])
                self.assertEqual(reply["steps"][-1]["method"], "clarify")
                self.generate.assert_not_called()

    def test_standalone_new_subject_does_not_inherit_context(self):
        cid = self.prior()
        self.decision("follow", 0.27, 0.05)
        self.generate.return_value = "UDP sends datagrams [1]."
        with patch.object(RetrievalService, "search", return_value=[self.udp]):
            reply = self.ask("What is UDP?", conversation_id=cid)
        self.assertEqual(reply["routing"]["intent"], "question")
        self.generate.assert_called_once()
        self.assertNotIn("TCP", self.generate.call_args.args[0])

    def test_uncertainty_and_model_outage_never_invent_a_topic(self):
        for failure in (TimeoutError(), ValueError()):
            self.generate.side_effect = None
            cid = self.prior()
            self.generate.side_effect = failure
            reply = self.ask("Suppose the assumption fails?", conversation_id=cid)
            self.assertEqual(reply["routing"]["via"], "fallback")
            self.assertEqual(reply["steps"][-1]["method"], "clarify")
            self.assertEqual(reply["sources"], [])

    def test_unrelated_output_wrong_citation_or_timeout_shows_evidence(self):
        for output in (
            "Intuition is a gut feeling [1].",
            "TCP handles delivery [8].",
            TimeoutError(),
        ):
            self.generate.side_effect = None
            self.decision("question")
            cid = self.prior()
            self.decision("follow")
            self.generate.side_effect = [output]
            reply = self.ask("Then why is it used?", conversation_id=cid, top_k=1)
            self.assertEqual(reply["steps"][-1]["method"], "context_fallback")
            self.assertNotIn("Intuition", reply["answer"])
            self.assertIn(TCP, reply["answer"])

    def test_study_terms_in_information_requests_do_not_start_exercises(self):
        self.decision("question")
        with patch.object(RetrievalService, "search", return_value=[]):
            for question in (
                "What is a quiz?",
                "What does the summary say about TCP?",
                "Why are flashcards useful?",
            ):
                answer = self.ask(question, mode="study")
                self.assertEqual(answer["steps"][-1]["tool"], "generate")
                self.assertIsNone(answer["quiz"])
                self.assertIsNone(answer["flashcards"])
                self.assertFalse(answer["sources"])
        self.generate.assert_not_called()

    def test_model_failure_on_ambiguous_first_turn_clarifies_without_general_chat(self):
        for intent, score in [("quiz", 0.47), ("overview", 0.48)]:
            self.decision(intent, score, 0.11)
            self.generate.return_value = '{"intent":"memory_search"}'
            reply = self.ask("Could we do a knowledge check on the chapter?")
            self.assertEqual(reply["routing"]["via"], "fallback")
            self.assertEqual(reply["steps"][-1]["method"], "clarify")
            self.assertFalse(reply["sources"])

    def test_followup_after_followup_retains_last_constraint_during_outage(self):
        cid = self.prior()
        self.decision("follow")
        self.generate.return_value = "TCP retransmits dropped packets [1]."
        with patch.object(
            RetrievalService, "search", side_effect=RuntimeError("unavailable")
        ):
            self.ask("Suppose some packets never arrived?", conversation_id=cid)
            reply = self.ask("Then why is it used?", conversation_id=cid)
        self.assertEqual(reply["steps"][-1]["method"], "contextual")
        prompt = self.generate.call_args.args[0]
        self.assertIn("Suppose some packets never arrived?", prompt)
        self.assertIn("What is TCP?", prompt)
        self.assertNotIn("Unverified earlier", prompt)
        self.assertEqual(reply["sources"][0]["content"], TCP)

    def test_unavailable_planner_uses_regular_retrieval_and_respects_study_scope(self):
        self.decide.side_effect = RuntimeError("encoder unavailable")
        with patch.object(RetrievalService, "search", return_value=[]) as lookup:
            response = self.ask("How is the signal propagated?", mode="study")
        self.assertIsNone(response["routing"])
        self.assertEqual(response["steps"][-1]["method"], "no_match")
        self.assertEqual(lookup.call_args.kwargs["document_id"], self.doc)
        self.generate.assert_not_called()

    def test_no_anchor_does_not_trigger_a_comparison_or_unrelated_general_answer(self):
        with patch.object(RetrievalService, "search", return_value=[]):
            for label, score in (("compare", 0.8), ("follow", 0.7), ("lesson", 0.36)):
                self.decision(label, score, 0.2)
                reply = self.ask("How would those unusual parts fit together?")
                self.assertEqual(reply["steps"][-1]["method"], "no_match")
                self.assertFalse(reply["sources"])
        self.generate.assert_not_called()

    def test_first_turn_file_facts_precede_ambiguous_intents(self):
        with patch.object(RetrievalService, "search", return_value=[]):
            for label in (
                "follow",
                "compare",
                "overview",
                "lesson",
                "quiz",
                "flashcards",
            ):
                self.decision(label, 0.39, 0.02)
                for q in (
                    "According to my notes, why do stars shine?",
                    "What does this PDF say about photosynthesis?",
                    "What's on page 4?",
                    "Does it mention planets?",
                    "Using only the file, explain DNA",
                    "Explain photosynthesis from the document",
                    "Which year is mentioned in my slides?",
                ):
                    reply = self.ask(q)
                    self.assertEqual(reply["steps"][-1]["method"], "no_match", q)
                self.assertEqual(
                    self.ask("Tell me a story", mode="study")["steps"][-1]["method"],
                    "no_match",
                )
        self.generate.assert_not_called()

    def test_inferred_practice_is_scoped_to_previous_answer(self):
        for label, question in [
            ("quiz", "Put my knowledge to the test"),
            ("flashcards", "Build a spaced repetition deck"),
        ]:
            self.decision("question")
            cid = self.prior()
            self.decision(label)
            with patch.object(
                RetrievalService, "get_all_user_chunks", side_effect=AssertionError
            ):
                reply = self.ask(question, conversation_id=cid)
            self.assertTrue(reply[label])
            self.assertEqual([s["content"] for s in reply["sources"]], [TCP])
            self.assertNotIn("UDP", reply["answer"])
            self.generate.assert_not_called()

    def test_long_phrase_after_what_is_can_be_an_overview(self):
        cid = self.prior()
        self.decision("overview", 0.47, 0.26)
        self.generate.return_value = '{"intent":"overview"}'
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            reply = self.ask(
                "What's covered from start to finish?", conversation_id=cid
            )
        self.assertEqual(reply["routing"]["via"], "ollama")
        self.assertEqual(reply["steps"][-1]["tool"], "summarize")
        self.generate.assert_called_once()

    def test_selected_file_is_available_for_exercises_after_a_greeting(self):
        first = self.ask("Hello")
        self.decision("quiz")
        reply = self.ask(
            "Put my knowledge to the test", conversation_id=first["conversation_id"]
        )
        self.assertTrue(reply["quiz"])
        self.assertEqual({s["document_id"] for s in reply["sources"]}, {self.doc})
