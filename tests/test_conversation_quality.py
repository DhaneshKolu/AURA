"""Student-facing chat regressions with synthetic notes and no live model dependency."""

from unittest.mock import patch
from uuid import uuid4

from test_memory_flow import StudyCase

from app.agent.planner import AgentPlanner
from app.models import DocumentChunk, Memory
from app.services.conversation_intents import document_intent, introduction, small_talk
from app.services.quiz_practice import practice, practice_request
from app.services.retrieval_service import RetrievalService
from app.services.study_text import facts, outline, usable_rewrite
from app.workers import tasks

# Include an overlap, flattened table, equation, trailing fragment and a
# late section continuing across a chunk boundary, as in a PDF extraction.
NOTES = [
    "Computing Revision Notes Formulas and Theorems 1. Data Structures\n"
    "Heaps: Building a binary heap takes O(n) ; extract-min/insert takes O(log n) . "
    "Cost: Δx = Δy + ∇f(x) + λ. A short fragment that ends in",
    "gment that ends in a table. 2. Database Systems\n"
    "Locks: Strict locking prevents cascading rollbacks. ",
    "overlap. 3. Networking Concepts\n"
    "Transport: TCP delivers ordered data over connections.",
    "end. 4. Operating Systems\nScheduling: Aging prevents starvation of waiting processes.",
    "continued. 5. Storage Devices\nAllocation: A block table",
    "ck table shows the next block. Replication protects files from disk failures.",
]


class ConversationQuality(StudyCase):
    def ask(self, question, **fields):
        response = self.client.post("chat", json={"question": question, **fields})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def notes(self):
        doc = self.study_document(n=len(NOTES))
        with self.sessions() as db:
            rows = (
                db.query(DocumentChunk)
                .filter_by(document_id=doc)
                .order_by(DocumentChunk.chunk_index)
            )
            for row, text in zip(rows, NOTES, strict=True):
                row.content = text
            db.commit()
        return doc

    def test_introduction_replay_and_active_name_are_scoped(self):
        text = "Hello, my name is mira"
        key = str(uuid4())
        with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
            self.ask("Hello!")
            self.ask("Thank you.")
            self.delay.assert_not_called()
            reply = self.ask(text, request_id=key)
            self.assertIn("Hi Mira!", reply["answer"])
            self.assertEqual(self.ask(text, request_id=key), reply)
            self.assertIn(
                "Mira",
                self.ask("What's my name?", conversation_id=reply["conversation_id"])[
                    "answer"
                ],
            )
            self.delay.assert_called_once_with(user_id=1, user_message=text)
            self.assertEqual(tasks.process_memory.run(1, text)["status"], "completed")
            self.assertIn("Mira", self.ask("Do you remember my name?")["answer"])
            self.login(2)
            self.assertNotIn("Mira", self.ask("What is my name?")["answer"])
            self.login(1)
            with self.sessions() as db:
                row = db.query(Memory).one()
                self.assertEqual(row.content, "My name is Mira.")
                key = row.id
            self.assertEqual(
                self.client.post(f"memories/{key}/archive").status_code, 200
            )
            self.assertNotIn("Mira", self.ask("What is my name?")["answer"])
        self.generate.assert_not_called()

    def test_routing_keeps_topical_and_mixed_questions(self):
        for q in (
            "Hey, my name is Mira and I need help",
            "Hello! Explain TCP",
            "Call me later",
            "My name is Mira. Quiz me!",
        ):
            self.assertIsNone(introduction(q))
            self.assertIsNone(small_talk(q))
        for q in (
            "what is this pdf says about?",
            "what's this PDF about?",
            "what does this document say?",
            "What is in my notes?",
            "What topics are covered in this file?",
            "Can you tell me what this pdf is about?",
            "What does the uploaded paper cover?",
            "what’s this about?",
        ):
            self.assertEqual(document_intent(q), "overview", q)
        for q in (
            "summarize this pdf",
            "Summarise the selected file.",
            "Write a detailed summary of my documents.",
        ):
            self.assertEqual(document_intent(q), "summary", q)
        for q in (
            "What does this PDF say about TCP?",
            "What is TCP?",
            "Explain the document section on heaps",
            "summarize TCP",
        ):
            first = AgentPlanner().plan(q).steps[0]
            self.assertEqual(first.tool_name, "document_search")
            self.assertNotEqual(first.metadata.get("retrieval_mode"), "general")
            self.assertIsNone(document_intent(q))

    def test_pdf_conversation_end_to_end(self):
        doc = self.notes()
        self.study_document(text="A different document describes birds and migration.")
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            hello = self.ask("hello my name is mira")
            scope = dict(document_id=doc, conversation_id=hello["conversation_id"])
            overview = self.ask("what is this pdf says about?", **scope)
            summary = self.ask("summarize this pdf", **scope)
            simpler = self.ask("Explain that more simply", **scope)
            quiz = self.ask("Quiz me on that", **scope)
            self.generate.assert_not_called()
            self.generate.return_value = "I cannot provide a detailed summary of your documents. Please provide more context."
            detailed = self.ask("Write a detailed summary of my documents.", **scope)
            self.generate.assert_called_once()
            self.delay.assert_called_once()
        for answer in (overview, summary, simpler, detailed):
            self.assertEqual(
                [s["chunk_index"] for s in answer["sources"]], list(range(6))
            )
            self.assertEqual({s["document_id"] for s in answer["sources"]}, {doc})
            for phrase in (
                "Data Structures",
                "Database Systems",
                "Networking Concepts",
                "Operating Systems",
                "Storage Devices",
            ):
                self.assertIn(phrase, answer["answer"])
            self.assertNotIn("cannot provide", answer["answer"])
            self.assertNotIn("extract-min/insert", answer["answer"])
            self.assertNotIn("∇", answer["answer"])
        self.assertIn("Replication protects files", summary["answer"])
        self.assertIn("linear time", simpler["answer"])
        self.assertEqual(detailed["steps"][-1]["method"], "source_fallback")
        self.assertEqual(len(quiz["quiz"]), 5)
        for item in quiz["quiz"]:
            self.assertNotIn("____", item["question"])
            self.assertEqual(item["options"], [])
            self.assertTrue(
                any(item["explanation"] in s["content"] for s in quiz["sources"])
            )
        self.assertIn("O(n)", [item["correct_answer"] for item in quiz["quiz"]])

    def test_no_documents_and_foreign_document(self):
        other = self.study_document(user=2)
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            self.assertIn(
                "Attach a readable file", self.ask("what's this PDF about?")["answer"]
            )
            self.assertEqual(
                self.client.post(
                    "chat",
                    json={"question": "summarize this PDF", "document_id": other},
                ).status_code,
                404,
            )
        self.generate.assert_not_called()

    def test_plain_notes_rewrite_and_format_refusal(self):
        doc = self.study_document(text="DNS maps domain names to numeric addresses.")
        self.generate.return_value = "DNS resolves domain names to addresses. [1]"
        detail = self.ask("Give me a detailed summary of this file", document_id=doc)
        self.assertEqual(detail["steps"][-1]["method"], "model")
        self.generate.return_value = (
            "The provided JSON data is untrusted. I lack the context to answer."
        )
        result = self.ask(
            "Explain that more simply", conversation_id=detail["conversation_id"]
        )
        self.assertNotIn("JSON", result["answer"])
        self.assertIn("DNS maps domain names", result["answer"])
        self.assertNotIn("untrusted", self.generate.call_args.args[0])
        self.assertNotIn("DNS resolves", self.generate.call_args.args[0])

    def test_unsupported_rewrites(self):
        sources = [{"content": "TCP delivers ordered data."}]
        for answer in (
            "TCP delivers ordered data [2].",
            "TCP delivers ordered data.",
            "I'm sorry, I cannot read TCP documents. [1]",
            "Solar cells generate electricity [1].",
            "The provided JSON data mentions TCP [1].",
        ):
            self.assertFalse(
                usable_rewrite(answer, sources, require_citations=True), answer
            )

    def test_reject_table_fragments_and_allow_keyboard_spacing(self):
        text = "O(n) ; extract-min/insert takes O(log n) . Building a binary heap takes"
        self.assertEqual(facts(text), [])
        chunks = [{"chunk_id": 1, "content": text, "chunk_index": 0}]
        self.assertEqual(practice(chunks, practice_request("quiz me")), ([], []))
        self.assertIsNone(outline(chunks))
        doc = self.study_document(
            text="Building a binary heap takes O(n) ; insert takes O(log n)."
        )
        reply = self.ask("Quiz me", document_id=doc)
        self.assertEqual(
            reply["quiz"][0]["question"],
            "What is the time complexity of building a binary heap?",
        )
        scored = self.client.put(
            f"goals/practice/{reply['message_id']}",
            json={"version": 0, "index": 0, "action": "answer", "choice": "O( n )"},
        )
        self.assertTrue(scored.json()["answers"][0]["correct"])
        self.generate.assert_not_called()

    def test_selected_document_literal_term_after_empty_semantic_result(self):
        doc = self.study_document(text="TCP delivers ordered data over connections.")
        self.study_document(text="TCP secretly belongs to a different account.", user=2)
        self.study_document(text="TCP in a file that was not selected.")
        self.generate.return_value = "TCP delivers ordered data. [1]"
        with patch.object(RetrievalService, "search", return_value=[]) as search:
            result = self.ask("What does this PDF say about TCP?", document_id=doc)
            self.assertEqual(result["steps"][0]["method"], "literal")
            self.assertEqual([s["document_id"] for s in result["sources"]], [doc])
            prompt = self.generate.call_args.args[0]
            self.assertLess(len(prompt), 800)
            self.assertIn("TCP delivers ordered data over connections.", prompt)
            self.assertNotIn("different account", prompt)
            self.assertNotIn("not selected", prompt)
            wrong = self.ask("What is CP?", document_id=doc)
            self.assertEqual(wrong["sources"], [])
            self.assertIn("matching passage", wrong["answer"])
            self.assertEqual(search.call_count, 2)
            self.generate.assert_called_once()
        with self.sessions() as db:
            self.assertEqual(
                RetrievalService().literal_passages(db, 2, doc, "TCP", 5), []
            )
