"""Offline checks of reranking, passage scoping and Ollama evidence budgets."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_memory_flow import StudyCase

from app.models import DocumentChunk
from app.services.passage_ranking import (
    PassageQuery,
    candidate_limit,
    prompt_passages,
    rerank,
)
from app.services.retrieval_service import RetrievalService


class PassageTests(unittest.TestCase):
    def test_reranking_respects_negation_and_preserves_raw_similarity(self):
        rows = [
            {"score": 0.36, "content": "A reliable connection guarantees receipt."},
            {"score": 0.29, "content": "A datagram has no guarantee of receipt."},
        ]
        self.assertEqual(rerank("Which does not guarantee receipt?", rows, 1), rows[1:])
        self.assertEqual(rerank("Which guarantees receipt?", rows, 1), rows[:1])
        self.assertEqual(rows[1]["score"], 0.29)

    def test_negation_in_another_sentence_does_not_count(self):
        rows = [
            {
                "score": 0.69,
                "content": "No node is removed. Traversal requires a queue.",
            },
            {"score": 0.65, "content": "Traversal does not require a queue."},
        ]
        self.assertEqual(
            rerank("Which traversal does not need a queue?", rows, 1), rows[1:]
        )

    def test_multiple_identifiers_and_ties(self):
        rows = [
            {"score": 0.6, "content": "HTTP uses requests."},
            {"score": 0.51, "content": "HTTPS sends a request."},
        ]
        self.assertEqual(rerank("Explain HTTPS", rows, 1), rows[1:])
        self.assertEqual(
            PassageQuery.parse("B+ and C++ vs C#").identifiers, {"b+", "c++", "c#"}
        )
        self.assertEqual(rerank("Why?", rows, 2), rows)
        self.assertEqual(rerank("Why?", [], 1), [])
        self.assertEqual(candidate_limit(1), 8)
        self.assertEqual(candidate_limit(20), 36)

    def test_prompt_budget_is_shared_without_changing_originals(self):
        rows = [{"content": "Very short.", "chunk_id": 1}] + [
            {
                "content": "An unrelated fact. " * 52
                + f"TCP retransmits the packet in section {i}.",
                "chunk_id": i,
            }
            for i in range(2, 7)
        ]
        limited = prompt_passages("How does TCP recover a packet?", rows)
        self.assertEqual([r["chunk_id"] for r in limited], list(range(1, 7)))
        self.assertLessEqual(sum(len(r["content"]) for r in limited), 3200)
        self.assertEqual(limited[0], rows[0])
        for row in limited[1:]:
            self.assertIn("TCP retransmits", row["content"])
        self.assertTrue(all(len(row["content"]) > 900 for row in rows[1:]))
        self.assertEqual(prompt_passages("Hello", []), [])

    def test_short_prompts_preserve_equations_and_punctuation(self):
        short = [{"content": "E[X + Y] = E[X] + E[Y]."}]
        self.assertIs(prompt_passages("explain", short), short)


class RankingIntegration(StudyCase):
    def test_rerank_only_owned_ready_hits_and_reuse_vector(self):
        doc = self.study_document(n=3)
        private = self.study_document(user=2, text="L1 private data.")
        other = self.study_document(text="L1 from a different file.")
        service = RetrievalService()
        service.embedding_service = Mock()
        service.qdrant_service = Mock()
        with self.sessions() as db:
            rows = db.query(DocumentChunk).order_by(DocumentChunk.id).all()
            rows[0].content = "The L2 penalty shrinks large weights."
            rows[1].content = "L1 creates sparse weights."
            rows[2].content = "L1 penalty below threshold."
            db.commit()
            self.assertEqual(
                [x.document_id for x in rows], [doc, doc, doc, private, other]
            )
            service.qdrant_service.search.return_value = [
                SimpleNamespace(
                    payload={"chunk_id": rows[i].id, "content": "L1 fake payload"},
                    score=score,
                )
                for i, score in [(3, 1.0), (4, 0.95), (0, 0.61), (1, 0.39), (2, 0.19)]
            ]
            vector = [1.0] + [0.0] * 383
            hits = service.search(
                db, "What does the L1 penalty do?", 1, doc, top_k=1, query_vector=vector
            )
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["content"], rows[1].content)
            self.assertEqual(hits[0]["score"], 0.39)
            service.embedding_service.embed_text.assert_not_called()
            service.qdrant_service.search.assert_called_once_with(
                query_vector=vector, limit=8, user_id=1, document_id=doc, ids_only=True
            )

    def test_compact_ollama_prompt_full_citations(self):
        doc = self.study_document(
            n=5,
            text="Start of a very long paragraph about leaves. " * 22
            + "PCA reduces dimensions.",
        )
        with self.sessions() as db:
            rows = RetrievalService().get_all_user_chunks(db, 1, doc)
        self.generate.return_value = "PCA reduces dimensions. [1]"
        with patch.object(RetrievalService, "search", return_value=rows):
            r = self.client.post(
                "chat", json={"question": "How does PCA work?", "document_id": doc}
            )
        self.assertEqual(r.status_code, 200, r.text)
        prompt = self.generate.call_args.args[0]
        self.assertLess(len(prompt), 4000)
        self.assertEqual(prompt.count("PCA reduces dimensions."), 5)
        self.assertEqual(
            [s["content"] for s in r.json()["sources"]], [s["content"] for s in rows]
        )

    def test_reject_unrelated_or_out_of_range_answers_without_an_extra_call(self):
        text = "PCA reduces the dimensionality of data by projecting it onto principal components."
        doc = self.study_document(text=text)
        with self.sessions() as db:
            rows = RetrievalService().get_all_user_chunks(db, 1, doc)
        with patch.object(RetrievalService, "search", return_value=rows):
            for unrelated in [
                "Intuition comes from a feeling that something is right.",
                "PCA reduces dimensionality [9].",
                "PCA reduces dimensionality [Source 9].",
                "I cannot discuss the provided JSON data.",
            ]:
                self.generate.return_value = unrelated
                r = self.client.post(
                    "chat", json={"question": "What is PCA?", "document_id": doc}
                )
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(r.json()["steps"][-1]["method"], "context_fallback")
                self.assertEqual(r.json()["steps"][-1]["chars"], len(text))
                self.assertNotIn(unrelated, r.json()["answer"])
                self.assertIn(text, r.json()["answer"])
                self.assertIn("[1]", r.json()["answer"])
            self.assertEqual(self.generate.call_count, 4)
            self.generate.return_value = "PCA uses principal components [1]."
            response = self.client.post(
                "chat", json={"question": "What is PCA?", "document_id": doc}
            )
            self.assertEqual(response.json()["answer"], self.generate.return_value)
