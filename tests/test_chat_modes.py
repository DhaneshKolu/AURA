"""Normal conversation, source boundaries and recovery using the real /chat route."""

from unittest.mock import patch
from uuid import uuid4

from test_memory_flow import StudyCase

from app.services.conversation_intents import document_intent
from app.services.retrieval_service import RetrievalService


class ChatModes(StudyCase):
    def ask(self, question, **options):
        r = self.client.post("chat", json={"question": question, **options})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_informal_requests_need_no_search_terms(self):
        doc = self.study_document(text="TCP delivers ordered data over connections.")
        self.study_document(text="Dolphins use sound to navigate at sea.")
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            for q in (
                "say about the document",
                "say something about this PDF",
                "Can u pls tell me about my documnet?",
                "Brief me on the uploaded file",
                "what is written in the attached pdf?",
                "Talk about my notes",
                "Can you help me understand this file?",
                "I want to know about this document",
                "What can I learn from this PDF?",
            ):
                with self.subTest(q=q):
                    reply = self.ask(q, document_id=doc)
                    self.assertIn("TCP delivers", reply["answer"])
                    self.assertEqual(reply["starter_topic"], "TCP")
                    self.assertEqual(
                        [s["document_id"] for s in reply["sources"]], [doc]
                    )
            self.generate.assert_not_called()
        for q in (
            "what does this file say about hashing?",
            "tell me about TCP in this PDF",
            "say something about the document's conclusion",
            "What is a PDF?",
            "How do I create a file?",
            "Teach me SQL from scratch",
            "Where should I start learning Python?",
        ):
            self.assertIsNone(document_intent(q), q)

    def test_beginner_orientation_and_transition_to_a_lesson(self):
        doc = self.study_document(
            text=(
                "Computing Revision Notes 1. Data Structures\n"
                "Heaps: Building a binary heap takes O(n). "
                "2. Operating Systems\nLocks: Strict locking prevents cascading rollbacks."
            )
        )
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            for q in (
                "Where should I start with this document?",
                "I don't know anything about this. Where do I begin?",
                "Walk me through this from scratch",
                "I'm new to this",
            ):
                initial = self.ask(q, document_id=doc)
                self.assertEqual(initial["starter_topic"], "Heaps", initial)
                self.assertIn("Start with Heaps [1]", initial["answer"])
                self.assertIn("Operating Systems", initial["answer"])
            self.generate.assert_not_called()
            self.generate.return_value = "Think of a heap as a tree."
            lesson = self.ask(
                "Explain Heaps from scratch with one simple example.",
                conversation_id=initial["conversation_id"],
                mode="general",
            )
            self.assertEqual(lesson["sources"], [])
            self.assertEqual(lesson["steps"][-1]["tool"], "general_chat")
            prompt = self.generate.call_args.args[0]
            self.assertIn("Heaps", prompt)
            self.assertNotIn("cascading rollbacks", prompt)
            self.assertNotIn("Building a binary heap", prompt)

    def test_no_documents_skips_encoder_general_followups_and_replay(self):
        self.study_document(user=2)
        self.store("I live in Mumbai.", "FACT")
        self.generate.return_value = "Plants use sunlight to make sugar."
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            initial = self.ask("What is photosynthesis?")
            self.assertEqual(initial["mode"], "auto")
            self.assertEqual(initial["sources"], [])
            self.assertEqual([s["tool"] for s in initial["steps"]], ["general_chat"])
            cid = initial["conversation_id"]
            self.generate.return_value = "A bean plant makes sugar in a sunny window."
            request = dict(conversation_id=cid, request_id=str(uuid4()))
            follow = self.ask("Give me an example", **request)
            self.assertEqual(follow, self.ask("Give me an example", **request))
            self.assertEqual(self.generate.call_count, 2)
            prompt = self.generate.call_args.args[0]
            self.assertIn("What is photosynthesis?", prompt)
            self.assertIn("Plants use sunlight", prompt)
            self.assertNotIn("Mumbai", prompt)
            self.assertNotIn("Evidence:", prompt)
            self.assertNotIn("Use only the evidence", prompt)
            conflict = self.client.post(
                "chat",
                json={**request, "question": "Give me an example", "mode": "study"},
            )
            self.assertEqual(conflict.status_code, 409)
            self.delay.assert_not_called()
            self.login(2)
            self.assertEqual(
                self.client.post(
                    "chat",
                    json={
                        "question": "Why?",
                        "mode": "general",
                        "conversation_id": cid,
                    },
                ).status_code,
                404,
            )
            self.assertEqual(self.generate.call_count, 2)

    def test_explicit_file_requests_and_study_mode_never_guess(self):
        doc = self.study_document()
        with patch.object(RetrievalService, "search", return_value=[]):
            for q in (
                "According to my notes, why do stars shine?",
                "What does this PDF say about photosynthesis?",
                "What's on page 4?",
                "Does it mention planets?",
                "Using only the file, explain DNA",
                "Explain photosynthesis from the document",
                "Which year is mentioned in my slides?",
            ):
                reply = self.ask(q, document_id=doc)
                self.assertEqual(reply["steps"][-1]["method"], "no_match", q)
            strict = self.ask("Tell me a story", mode="study", document_id=doc)
            self.assertEqual(strict["steps"][-1]["method"], "no_match")
            self.generate.assert_not_called()

    def test_auto_miss_is_labelled_and_search_failure_is_never_a_miss(self):
        doc = self.study_document()
        self.generate.return_value = "The Earth rotates on its axis."
        with patch.object(RetrievalService, "search", return_value=[]):
            first = self.ask("Why do we have day and night?", document_id=doc)
        self.assertEqual(first["sources"], [])
        self.assertEqual(
            [s["tool"] for s in first["steps"]], ["document_search", "general_chat"]
        )
        self.assertEqual(first["steps"][-1]["method"], "general_after_search")
        with patch.object(
            RetrievalService, "search", side_effect=RuntimeError("offline")
        ):
            response = self.client.post(
                "chat", json={"question": "What is rotation?", "document_id": doc}
            )
            self.assertEqual(response.status_code, 502)
        self.generate.assert_called_once()

    def test_normal_chat_with_selected_file_then_back_to_files(self):
        doc = self.study_document(
            status="PROCESSING", text="TCP delivers ordered data over connections."
        )
        self.generate.return_value = "Here is a draft about the beach."
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            first = self.ask("Can you write a story?", document_id=doc)
            cid = first["conversation_id"]
            second = self.ask("Make it shorter", conversation_id=cid)
            self.assertIn("beach", self.generate.call_args.args[0])
            self.assertEqual(second["steps"][-1]["tool"], "general_chat")
            reply = self.ask("say about the document", conversation_id=cid)
            self.assertEqual(reply["sources"][0]["document_id"], doc)
            self.assertNotIn("beach", reply["answer"])
            self.ask("Can we just chat?", conversation_id=cid)
            self.assertNotIn("beach", self.generate.call_args.args[0])
            self.assertNotIn("TCP", self.generate.call_args.args[0])
            self.assertEqual(self.generate.call_count, 3)

    def test_general_excludes_study_tools_and_respects_scope(self):
        doc = self.study_document()
        other = self.study_document(user=2)
        self.generate.return_value = "Answer only visible in the first scope."
        with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
            first = self.ask("Explain trees", document_id=doc, mode="general")
            cid = first["conversation_id"]
            self.ask("Why?", mode="general", conversation_id=cid, document_id=None)
            self.assertNotIn("first scope", self.generate.call_args.args[0])
            hint = self.ask("Summarize my files", mode="general", conversation_id=cid)
            self.assertEqual(hint["steps"][-1]["tool"], "mode_hint")
            self.assertEqual(hint["sources"], [])
            saved = self.client.get(f"conversations/{cid}").json()["messages"]
            self.assertEqual(saved[1]["mode"], "general")
            self.assertEqual(saved[1]["steps"][-1]["tool"], "general_chat")
            self.assertEqual(
                self.client.post(
                    "chat",
                    json={
                        "question": "Explain trees",
                        "mode": "general",
                        "document_id": other,
                    },
                ).status_code,
                404,
            )
            self.assertEqual(self.generate.call_count, 2)
            self.delay.assert_not_called()

    def test_history_window_is_bounded_and_thread_local(self):
        self.generate.return_value = "x" * 2000
        cid = None
        for i in range(5):
            res = self.ask(
                f"Unique topic {i} " + "z" * 1000, conversation_id=cid, mode="general"
            )
            cid = res["conversation_id"]
        prompt = self.generate.call_args.args[0]
        self.assertNotIn("Unique topic 0", prompt)
        self.assertIn("Unique topic 1", prompt)
        self.assertLess(len(prompt), 4000)
        self.ask("Another topic", mode="general")
        self.assertNotIn("Unique topic", self.generate.call_args.args[0])

    def test_no_file_guidance_and_empty_input(self):
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            self.assertIn(
                "Tell me a topic", self.ask("Where should I start?")["answer"]
            )
            self.assertIn(
                "Attach a readable file",
                self.ask("According to my notes, explain tides.")["answer"],
            )
            for fields in (
                {"question": "   "},
                {"question": "hello", "mode": "unknown"},
            ):
                self.assertEqual(self.client.post("chat", json=fields).status_code, 422)
            self.generate.assert_not_called()

    def test_model_failure_saves_nothing_retry_commits_once(self):
        payload = {"question": "Tell me a joke", "request_id": str(uuid4())}
        self.generate.side_effect = [
            TimeoutError(),
            RuntimeError("offline"),
            " ",
            "A short joke.",
        ]
        for _ in range(3):
            response = self.client.post("chat", json=payload)
            self.assertEqual(response.status_code, 503)
            self.assertIn("Ollama", response.json()["detail"])
            self.assertEqual(self.client.get("conversations").json(), [])
        saved = self.client.post("chat", json=payload).json()
        self.assertEqual(saved, self.client.post("chat", json=payload).json())
        self.assertEqual(len(self.client.get("conversations").json()), 1)
        self.assertEqual(self.generate.call_count, 4)

    def test_general_continuations_do_not_summarize_the_selected_document(self):
        doc = self.study_document(text="SQL databases store structured records.")
        self.generate.return_value = "Ideas for a packing list."
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            conversation = self.ask("Can you write a packing list?", document_id=doc)
            cid = conversation["conversation_id"]
            for q in (
                "Summarize it",
                "Where should I start?",
                "Give me another example",
            ):
                reply = self.ask(q, conversation_id=cid)
                self.assertEqual(reply["steps"][-1]["tool"], "general_chat")
                prompt = self.generate.call_args.args[0]
                self.assertIn("packing list", prompt)
                self.assertNotIn("SQL", prompt)
            file = self.ask("Summarize this file", conversation_id=cid)
            self.assertEqual(file["steps"][-1]["tool"], "summarize")
            self.assertIn("SQL", file["answer"])
            self.assertEqual(self.generate.call_count, 4)

    def test_mode_guidance_avoids_guessing_saved_profile(self):
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            self.assertIn("Start here", self.ask("What can you do?")["answer"])
            for q in (
                "What is my name?",
                "What are my goals?",
                "What did my notes say?",
            ):
                reply = self.ask(q, mode="general")
                self.assertEqual(reply["steps"][-1]["tool"], "mode_hint")
                self.assertIn("Auto", reply["answer"])
            self.generate.assert_not_called()
            self.delay.assert_not_called()
