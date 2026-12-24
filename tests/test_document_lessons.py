"""Follow-ups should be about the material in front of the student."""

from unittest.mock import patch
from uuid import uuid4

from test_memory_flow import StudyCase

from app.chat.lessons import checked_explanation
from app.models import DocumentChunk, Message
from app.services.conversation_intents import lesson_request, literal_topic
from app.services.retrieval_service import RetrievalService

DEEPER = "can you explain the things somewhat deeper"
NETWORK = "TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees."
PLANTS = "Plants convert sunlight into energy through photosynthesis. Chlorophyll absorbs light in the leaves."


class DocumentLessons(StudyCase):
    def ask(self, question, **options):
        r = self.client.post("chat", json={"question": question, **options})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_same_request_two_files_two_different_prompts(self):
        self.study_document(
            user=2, text="Do not share this passage with other accounts."
        )
        a = self.study_document(text=NETWORK)
        b = self.study_document(text=PLANTS, status="PROCESSING")
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            for doc, text, absent, reply in [
                (a, NETWORK, "Chlorophyll", "TCP keeps the data in order. [1]"),
                (b, PLANTS, "TCP", "Chlorophyll helps plants absorb sunlight. [1]"),
            ]:
                self.generate.return_value = reply
                answer = self.ask(DEEPER, document_id=doc)
                self.assertEqual(answer["answer"], reply)
                self.assertEqual(answer["steps"][-1]["tool"], "explain")
                self.assertEqual(answer["steps"][-1]["method"], "lesson")
                self.assertEqual([s["document_id"] for s in answer["sources"]], [doc])
                prompt = self.generate.call_args.args[0]
                self.assertIn(text, prompt)
                self.assertIn(DEEPER, prompt)
                self.assertNotIn(absent, prompt)
                self.assertNotIn("other accounts", prompt)
                self.assertNotIn("intuition", prompt)
                self.assertLess(len(prompt), 3400)
        self.assertEqual(self.generate.call_count, 2)
        self.delay.assert_not_called()

    def test_cited_followup_uses_only_authorized_recent_evidence(self):
        doc = self.study_document(n=2)
        with self.sessions() as db:
            rows = (
                db.query(DocumentChunk)
                .filter_by(document_id=doc)
                .order_by(DocumentChunk.chunk_index)
                .all()
            )
            rows[0].content, rows[1].content = NETWORK, PLANTS
            db.commit()
            first = RetrievalService().get_all_user_chunks(db, 1, doc)[0]
        with patch.object(RetrievalService, "search", return_value=[first]) as lookup:
            self.generate.return_value = "Earlier assistant prose is not a source. [1]"
            previous = self.ask("What is TCP?", document_id=doc)
            cid = previous["conversation_id"]
            self.generate.return_value = (
                "TCP preserves the order of data in a connection. [1]"
            )
            request = dict(conversation_id=cid, request_id=str(uuid4()))
            with patch.object(
                RetrievalService, "get_all_user_chunks", side_effect=AssertionError
            ):
                answer = self.ask(
                    "Could you unpack those ideas step by step?", **request
                )
                prompt = self.generate.call_args.args[0]
                self.assertIn("What is TCP?", prompt)
                self.assertIn(NETWORK, prompt)
                self.assertNotIn("Earlier assistant", prompt)
                self.assertNotIn(PLANTS, prompt)
                self.assertEqual(answer["sources"], previous["sources"])
                self.assertEqual(
                    answer,
                    self.ask("Could you unpack those ideas step by step?", **request),
                )
                self.assertGreaterEqual(
                    answer["processing_ms"], answer["steps"][-1]["duration_ms"]
                )
                saved = self.client.get(f"conversations/{cid}").json()["messages"]
                self.assertEqual(len(saved), 4)
                self.assertEqual(saved[-1]["processing_ms"], answer["processing_ms"])
                quiz = self.ask("Quiz me on that", conversation_id=cid)
                self.assertTrue(quiz["quiz"])
                self.assertEqual(quiz["sources"], answer["sources"])
            lookup.assert_called_once()
        self.assertEqual(self.generate.call_count, 2)

    def test_unavailable_evidence_cannot_be_replaced_by_unrelated_passages(self):
        doc = self.study_document(text=NETWORK)
        self.study_document(text=PLANTS)
        previous = self.ask("Summarize this document", document_id=doc)
        with self.sessions() as db:
            db.query(DocumentChunk).filter_by(document_id=doc).delete()
            db.commit()
        answer = self.ask(DEEPER, conversation_id=previous["conversation_id"])
        self.assertIn("unavailable", answer["answer"])
        self.assertFalse(answer["sources"])
        self.generate.assert_not_called()

    def test_misdirected_model_and_timeout_leave_real_evidence(self):
        doc = self.study_document(text=NETWORK)
        self.generate.side_effect = [
            "You just get a gut feeling about someone you meet.",
            "Sometimes you have a gut feeling about someone. [1]",
            "TCP delivers data. [55]",
            "TCP delivers data. [1]\n\nA feeling is intuition. [1]",
            TimeoutError(),
        ]
        for _ in range(5):
            answer = self.ask("Please go deeper into these concepts", document_id=doc)
            self.assertEqual(answer["steps"][-1]["method"], "lesson_fallback")
            self.assertIn("TCP delivers", answer["answer"])
            self.assertIn("[1]", answer["answer"])
            self.assertNotIn("feeling", answer["answer"])
            self.assertNotIn("[55]", answer["answer"])
            self.assertEqual(answer["sources"][0]["content"], NETWORK)
        self.assertEqual(self.generate.call_count, 5)
        self.assertIsNone(
            checked_explanation(
                "Chlorophyll absorbs sunlight. [1]",
                [{"content": NETWORK}, {"content": PLANTS}],
            )
        )

    def test_missing_context_asks_and_general_conversation_stays_general(self):
        with patch.object(RetrievalService, "search", side_effect=AssertionError):
            for mode in ("auto", "study", "general"):
                self.assertIn("Which topic", self.ask(DEEPER, mode=mode)["answer"])
            self.generate.assert_not_called()
            doc = self.study_document(text=PLANTS)
            self.generate.return_value = "A story about two sailboats."
            start = self.ask("Write a story", document_id=doc)
            next_turn = self.ask(DEEPER, conversation_id=start["conversation_id"])
            self.assertEqual(next_turn["steps"][-1]["tool"], "general_chat")
            self.assertIn("sailboats", self.generate.call_args.args[0])
            self.assertNotIn(PLANTS, self.generate.call_args.args[0])
            self.generate.return_value = "Plants absorb light using chlorophyll. [1]"
            actual = self.ask(
                "Explain this document in more depth",
                conversation_id=start["conversation_id"],
            )
            self.assertEqual(actual["steps"][-1]["method"], "lesson")
            self.assertNotIn("sailboats", self.generate.call_args.args[0])

    def test_old_unanchored_response_does_not_poison_retry(self):
        doc = self.study_document(text=NETWORK)
        cid = self.ask("Hello", document_id=doc)["conversation_id"]
        with self.sessions() as db:
            db.add_all(
                [
                    Message(conversation_id=cid, role="user", content=DEEPER),
                    Message(
                        conversation_id=cid,
                        role="assistant",
                        content="This is about intuition.",
                        study_data={
                            "scope": doc,
                            "refs": [],
                            "steps": [
                                {
                                    "tool": "general_chat",
                                    "method": "general_after_search",
                                }
                            ],
                        },
                    ),
                ]
            )
            db.commit()
        self.generate.return_value = "TCP delivers data in order. [1]"
        reply = self.ask(DEEPER, conversation_id=cid)
        self.assertEqual(reply["steps"][-1]["tool"], "explain")
        self.assertNotIn("intuition", self.generate.call_args.args[0])
        self.assertIn(NETWORK, self.generate.call_args.args[0])

    def test_wording_varies_and_named_subjects_are_preserved(self):
        for text in (
            DEEPER,
            "Go deeper",
            "Break it down for me",
            "Can u give me a real-life example?",
            "Dive a little deeper into the ideas you mentioned",
            "Walk me through this step by step",
            "Could you elaborate further on the above?",
            "Go deeper and walk me through an example",
        ):
            self.assertTrue(lesson_request(text), text)
        for text in (
            "Explain deep learning",
            "Could you go deeper into PCA?",
            "Discuss page 2",
            "Can you explain C++ in more detail?",
            "Explain TCP",
            "Quiz me on that",
            "What is intuition?",
            "Describe how recursion works",
        ):
            self.assertFalse(lesson_request(text), text)
        self.assertEqual(literal_topic("Could you go deeper into PCA?"), "PCA")
        self.assertEqual(literal_topic("Explain deep learning"), "deep learning")
        doc = self.study_document(text="PCA projects data onto principal components.")
        with patch.object(RetrievalService, "search", return_value=[]):
            self.generate.return_value = (
                "PCA projects data onto principal components. [1]"
            )
            exact = self.ask("Can you explain PCA in more detail?", document_id=doc)
            self.assertEqual(exact["steps"][0]["method"], "literal")
            unknown = self.ask(
                "How would those unusual parts fit together?", document_id=doc
            )
            self.assertEqual(unknown["steps"][-1]["method"], "no_match")
            self.generate.assert_called_once()

    def test_headings_across_overlaps_and_inside_the_same_chunk(self):
        doc = self.study_document(n=5)
        sample = [
            "1. Programming Basics\nVariables: A variable holds a value. "
            + "More detail. " * 60
            + "2. Data Str",
            "overlap. 2. Data Structures\nTrees: A heap has an ordering property. "
            + "Other detail. " * 58
            + "3. Database Systems\nTransactions: Strict locking prevents cascading rollbacks.",
            "overlap. 4. Machine Learning\nClassifiers: A classifier predicts a label.",
            "overlap. 5. Operating Systems\nTasks: Aging prevents starvation of waiting processes.",
            "overlap. 6. Computer Networks\nTCP delivers data in order.",
        ]
        with self.sessions() as db:
            rows = (
                db.query(DocumentChunk)
                .filter_by(document_id=doc)
                .order_by(DocumentChunk.chunk_index)
            )
            for row, content in zip(rows, sample, strict=True):
                row.content = content
            db.commit()
        self.generate.return_value = "Strict locking prevents cascading rollbacks. [2]"
        overview = self.ask("say about the document", document_id=doc)
        deeper = self.ask(DEEPER, conversation_id=overview["conversation_id"])
        prompt = self.generate.call_args.args[0]
        for title in (
            "Programming Basics",
            "Data Structures",
            "Database Systems",
            "Machine Learning",
            "Operating Systems",
            "Computer Networks",
        ):
            self.assertIn(title, overview["answer"])
            self.assertIn(title, prompt)
        self.assertIn("Strict locking prevents cascading rollbacks.", prompt)
        self.assertEqual(deeper["steps"][-1]["method"], "lesson")
        self.assertLess(len(prompt), 3400)
