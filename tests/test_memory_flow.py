"""Authenticated API and worker integration without touching the application stores."""

import json
import os
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from app.auth.jwt import create_access_token
from app.core.config import settings
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models import Memory, MemoryConsolidation, User
from app.services.memory_consolidation_retrieval_service import (
    MemoryConsolidationRetrievalService,
)
from app.services.memory_maintenance import consolidate_anchor
from app.services.memory_recall import MemoryRecall
from app.workers import tasks


class StudyCase(unittest.TestCase):
    def setUp(self):
        url = os.environ.get("AURA_TEST_DATABASE_URL")
        if url:
            schema = "aura_test_" + uuid4().hex
            engine = create_engine(
                url, execution_options={"schema_translate_map": {None: schema}}
            )
            self.addCleanup(engine.dispose)
            with engine.begin() as con:
                con.execute(CreateSchema(schema))

            def cleanup():
                with engine.begin() as con:
                    con.execute(DropSchema(schema, cascade=True))

            self.addCleanup(cleanup)
        else:
            engine = create_engine(
                "sqlite://",
                poolclass=StaticPool,
                connect_args={"check_same_thread": False},
            )
            self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine, autoflush=False)
        with self.sessions() as db:
            db.add_all(
                [
                    User(email=f"test{i}@example.org", password_hash="unused")
                    for i in (1, 2)
                ]
            )
            db.commit()

        def request_db():
            with self.sessions() as session:
                yield session

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: request_db}))
        self.enterContext(patch.object(tasks, "SessionLocal", self.sessions))
        self.enterContext(patch.object(settings, "MEMORY_AUTO_CONSOLIDATE", True))
        self.enterContext(patch.object(settings, "MEMORY_ADAPTIVE_RANKING", True))
        self.enterContext(patch.object(settings, "MEMORY_CONTEXT_CHARS", 1800))
        vectors = QdrantClient(":memory:")
        self.addCleanup(vectors.close)
        self.enterContext(
            patch("app.services.qdrant_service.QdrantClient", return_value=vectors)
        )
        embeddings = self.enterContext(
            patch("app.services.memory_service.EmbeddingService")
        )
        embeddings.return_value.generate_embedding.return_value = [1.0] + [0.0] * 383
        self.generate = self.enterContext(
            patch(
                "app.services.llm_service.LLMService.generate",
                return_value='{"relationship":"RELATED"}',
            )
        )
        self.dispatch = self.enterContext(
            patch.object(tasks.consolidate_memory, "apply_async")
        )
        self.delay = self.enterContext(patch.object(tasks.process_memory, "delay"))
        # Isolated tests and synthetic benchmarks never warm real model weights.
        self.enterContext(patch.object(settings, "EMBEDDING_WARMUP", False))
        self.enterContext(patch.object(settings, "SEMANTIC_ROUTING", False))
        self.client = self.enterContext(
            TestClient(app, base_url="http://testserver/api/v1/")
        )
        self.login(1)

    def login(self, user_id):
        with self.sessions.begin() as db:
            self.client.headers["Authorization"] = "Bearer " + create_access_token(db,user_id)

    def store(self, content, kind="SKILL"):
        response = self.client.post(
            "memories", json={"content": content, "memory_type": kind}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]


    def study_document(self, user=1, n=1, status="COMPLETED", text=None):
        from app.models import Document, DocumentChunk
        from app.models.document import DocumentStatus

        with self.sessions() as db:
            doc = Document(
                user_id=user,
                filename="notes.txt",
                stored_filename=uuid4().hex,
                file_path="unused",
                file_type=".txt",
                file_size=200,
                status=DocumentStatus[status],
            )
            db.add(doc)
            db.flush()
            doc_id = doc.id
            for i in range(n):
                db.add(
                    DocumentChunk(
                        document_id=doc_id,
                        chunk_index=i,
                        content=text
                        or f"Section {i}. The final protocol for section {i} uses ordered delivery.",
                    )
                )
            db.commit()
            return doc_id


class MemoryFlow(StudyCase):
    def test_worker_reverses_persisted_preference_across_sessions(self):
        self.generate.return_value = '{"relationship":"INDEPENDENT"}'
        original = "I prefer Java for backend development."
        reversal = "I no longer prefer Java for backend development."
        for text in (original, reversal):
            self.assertEqual(tasks.process_memory.run(1, text)["status"], "completed")
        with self.sessions() as db:
            old, new = db.query(Memory).filter_by(user_id=1).order_by(Memory.id).all()
            self.assertEqual((old.content, old.status), (original, "SUPERSEDED"))
            self.assertEqual(old.superseded_by_id, new.id)
            self.assertEqual((new.content, new.status), (reversal, "ACTIVE"))

    def test_worker_to_agent_and_archive(self):
        for text in ["I am learning Redis.", "I am learning Redis for caching."]:
            self.assertEqual(tasks.process_memory.run(1, text)["status"], "completed")
        self.assertEqual(self.dispatch.call_count, 2)
        args = self.dispatch.call_args.kwargs["args"]
        self.assertEqual(tasks.consolidate_memory.run(*args), "CREATE")
        self.assertEqual(tasks.consolidate_memory.run(*args), "REUSE")
        self.generate.reset_mock()
        response = self.client.post(
            "chat", json={"question": "What am I currently learning?"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json()["answer"], "You are learning Redis for caching."
        )
        self.generate.assert_not_called()
        self.delay.assert_not_called()
        rows = self.client.get("memories").json()
        self.assertEqual([r["access_count"] for r in rows], [1, 1])
        self.assertEqual([r["confirmation_count"] for r in rows], [1, 1])
        path = f"memories/{args[1]}"
        self.assertEqual(
            self.client.post(path + "/archive").json()["status"], "ARCHIVED"
        )
        with self.sessions() as db:
            self.assertEqual(db.query(MemoryConsolidation).one().status, "INVALIDATED")
            self.assertEqual(consolidate_anchor(db, *args), "SKIP")
        self.client.post("chat", json={"question": "What are my skills?"})
        self.assertNotIn("Redis for caching", self.generate.call_args.args[0])
        self.assertEqual(self.client.post(path + "/restore").json()["status"], "ACTIVE")
        self.assertEqual(tasks.consolidate_memory.run(*args), "CREATE")

    def test_foreign_user_and_inactive_vectors(self):
        first = self.store("I am learning SQL.")
        self.login(2)
        second = self.store("I am learning Redis.")
        self.assertEqual(self.client.post(f"memories/{first}/archive").status_code, 404)
        self.assertEqual(self.client.post(f"memories/{first}/restore").status_code, 404)
        self.assertEqual(tasks.consolidate_memory.run(2, first), "SKIP")
        response = self.client.post("memories/search", json={"query": "database"})
        self.assertEqual([r["id"] for r in response.json()], [second])
        self.client.post(f"memories/{second}/archive")
        self.assertEqual(
            self.client.post("memories/search", json={"query": "Redis"}).json(), []
        )
        self.login(1)
        self.assertEqual(self.client.get(f"memories/{first}").json()["access_count"], 0)

    def test_restore_prevents_duplicate_or_reversed_preference(self):
        key = self.store("I prefer Java.", "PREFERENCE")
        path = f"memories/{key}"
        self.assertEqual(self.client.post(path + "/archive").status_code, 200)
        self.assertEqual(self.client.post(path + "/archive").status_code, 409)
        peer = self.store("I no longer prefer Java.", "PREFERENCE")
        self.assertEqual(self.client.post(path + "/restore").status_code, 409)
        with self.sessions() as db:
            db.get(Memory, peer).content = "I prefer Java."
            db.commit()
        self.assertEqual(self.client.post(path + "/restore").status_code, 409)
        self.assertEqual(self.client.get(path).json()["status"], "ARCHIVED")

    def test_no_history_reactivation(self):
        key = self.store("I am learning Spanish.")
        for status in ["SUPERSEDED", "CONFLICTED"]:
            with self.sessions() as db:
                db.get(Memory, key).status = status
                db.commit()
            for action in ("archive", "restore"):
                self.assertEqual(
                    self.client.post(f"memories/{key}/{action}").status_code, 409
                )

    def test_budget_and_access(self):
        key = self.store("I am learning Rust.")
        other = self.store("I am learning " + "x" * 200)
        with self.sessions() as db, patch.object(settings, "MEMORY_CONTEXT_CHARS", 64):
            rows, stats = MemoryRecall(db).recall(1, "Rust", 2, agent=True)
            self.assertEqual([row["id"] for row in rows], [key])
            self.assertLessEqual(stats["context_chars"], 64)
            self.assertEqual(stats["candidate_count"], 2)
            self.assertEqual(db.get(Memory, other).access_count, 0)

    def test_stale_source_aborts_access(self):
        key = self.store("I prefer SQL.", "PREFERENCE")
        with self.sessions() as db:
            with self.assertRaises(RuntimeError):
                MemoryRecall(db)._track(
                    1,
                    [{"id": key, "content": "changed", "memory_type": "PREFERENCE"}],
                    datetime.now(UTC),
                )
            self.assertEqual(db.get(Memory, key).access_count, 0)

    def test_optimizer_failure_keeps_ranked_sources(self):
        self.store("I am learning Redis.")
        with (
            self.sessions() as db,
            patch.object(
                MemoryConsolidationRetrievalService,
                "optimize_context",
                side_effect=ValueError,
            ),
            self.assertLogs(level="ERROR"),
        ):
            data, meta = MemoryRecall(db).recall(
                1, "my skills", 1, category="SKILL", agent=True
            )
            self.assertEqual(data[0]["access_count"], 1)
            self.assertTrue(meta["consolidation"]["optimization_failed"])

    def test_stale_suggestion_is_read_only(self):
        key = self.store("I enjoy hiking.", "INTEREST")
        with self.sessions() as db:
            m = db.get(Memory, key)
            m.importance_score = 0.2
            m.last_confirmed_at = m.updated_at = m.created_at = datetime.now(
                UTC
            ) - timedelta(days=181)
            db.commit()
        row = self.client.get("memories").json()[0]
        self.assertTrue(row["suggested_for_archive"])
        self.assertEqual(row["status"], "ACTIVE")

    @patch("app.agent.tools.document_search.RetrievalService")
    def test_study_tools_generate_persisted_text(self, retrieval):
        retrieval.return_value.get_all_user_chunks.return_value = [
            {
                "document_id": 1,
                "chunk_id": 1,
                "chunk_index": 0,
                "filename": "sample.txt",
                "content": "A fact",
                "score": None,
            }
        ]
        for name, item in [
            (
                "quiz",
                {
                    "question": "Which?",
                    "options": ["A", "B", "C", "D"],
                    "correct_answer": "B",
                    "explanation": "B is correct.",
                },
            ),
            ("flashcards", {"question": "Which?", "answer": "B"}),
        ]:
            self.generate.return_value = json.dumps([item] * 5)
            result = self.client.post(
                "chat", json={"question": f"Create {name} from my documents"}
            )
            self.assertEqual(result.status_code, 200, result.text)
            self.assertIn("5. Which?", result.json()["answer"])
            conversation = self.client.get(
                f"conversations/{result.json()['conversation_id']}"
            ).json()
            self.assertEqual(
                conversation["messages"][-1]["content"], result.json()["answer"]
            )

    def test_anonymous_lifecycle_requests(self):
        self.client.headers.pop("Authorization")
        for action in ("archive", "restore"):
            self.assertEqual(self.client.post(f"memories/1/{action}").status_code, 401)

    def test_ranking_beyond_first_candidate(self):
        first = self.store("I prefer Go for backend development.", "PREFERENCE")
        second = self.store("I prefer Rust for systems programming.", "PREFERENCE")
        with self.sessions() as db:
            db.get(Memory, first).importance_score = 0.1
            db.get(Memory, second).importance_score = 0.95
            db.commit()
            hits = [
                {"memory_id": first, "score": 0.8},
                {"memory_id": second, "score": 0.79},
            ]
            with patch(
                "app.services.qdrant_service.QdrantService.search_memories",
                return_value=hits,
            ) as search:
                data, stats = MemoryRecall(db).recall(1, "systems", 1)
                self.assertEqual(search.call_args.kwargs["limit"], 3)
            self.assertEqual(stats["selected_count"], 1)
            self.assertEqual(data[0]["id"], second)
            self.assertEqual(db.get(Memory, first).access_count, 0)
            self.assertEqual(db.get(Memory, second).access_count, 1)

    def test_edit_resets_evidence_and_invalidates_summary(self):
        first = self.store("I am learning Redis.")
        self.store("I am learning Redis for caching.")
        self.assertEqual(tasks.consolidate_memory.run(1, first), "CREATE")
        with self.sessions() as db:
            memory = db.get(Memory, first)
            memory.confirmation_count = 7
            memory.access_count = 10
            db.commit()
        path = f"memories/{first}"
        data = self.client.put(path, json={"importance_score": 0.9}).json()
        self.assertEqual(data["confirmation_count"], 7)
        data = self.client.put(path, json={"content": "I am learning Zig."}).json()
        self.assertEqual(data["confirmation_count"], 1)
        self.assertEqual(data["access_count"], 0)
        with self.sessions() as db:
            self.assertEqual(db.query(MemoryConsolidation).one().status, "INVALIDATED")

    def test_archive_failure_rolls_back(self):
        key = self.store("I am learning Zig.")
        with (
            patch(
                "app.services.memory_maintenance.MemoryConsolidationInvalidationService.invalidate_by_source",
                side_effect=RuntimeError("simulated failure"),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.client.post(f"memories/{key}/archive")
        self.assertEqual(self.client.get(f"memories/{key}").json()["status"], "ACTIVE")

    def test_bad_generation_not_saved_as_empty_answer(self):
        self.store("I am learning Redis.")
        self.generate.return_value = ""
        response = self.client.post("chat", json={"question": "What are my skills?"})
        self.assertEqual(response.status_code, 502)

    def test_register_upload_process_chat_and_owner_boundary(self):
        self.client.headers.pop("Authorization")
        credentials = {"email": "reader@example.org", "password": uuid4().hex}
        self.assertEqual(
            self.client.post("auth/register", json=credentials).status_code, 201
        )
        token = self.client.post("auth/login", json=credentials).json()["access_token"]
        self.client.headers["Authorization"] = "Bearer " + token
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch("app.documents.router.STORAGE_DIR", Path(directory)))
        self.enterContext(
            patch.object(
                tasks.process_document, "delay", side_effect=tasks.process_document.run
            )
        )
        from app.agent.semantic import semantic_planner

        # Keep indexing and query vectors in the same synthetic space.
        self.enterContext(patch.object(settings, "SEMANTIC_ROUTING", True))
        self.enterContext(patch.object(semantic_planner, "_descriptions", None))
        for target in (
            "app.agent.semantic.EmbeddingService",
            "app.workers.tasks.EmbeddingService",
            "app.services.retrieval_service.EmbeddingService",
        ):
            encoder = self.enterContext(patch(target))
            encoder.return_value.embed_texts.side_effect = lambda texts: [
                [1.0] + [0.0] * 383 for _ in texts
            ]
            encoder.return_value.embed_text.return_value = [1.0] + [0.0] * 383
        upload = self.client.post(
            "documents/upload",
            files={"file": ("notes.txt", b"The codec is Opus.", "text/plain")},
        )
        self.assertEqual(upload.status_code, 201, upload.text)
        doc_id = upload.json()["id"]
        self.assertEqual(
            self.client.get(f"documents/{doc_id}").json()["status"], "completed"
        )
        # Every synthetic prototype has the same score, so the constrained
        # decision must break the tie before normal answer generation.
        self.generate.side_effect = ['{"intent":"question"}', "Opus"]
        query = {"question": "Which codec is used?", "document_id": doc_id}
        response = self.client.post("chat", json=query)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["routing"]["via"], "ollama")
        self.assertEqual(response.json()["sources"][0]["document_id"], doc_id)
        self.assertIn("The codec is Opus.", self.generate.call_args.args[0])
        self.login(2)
        self.assertEqual(self.client.post("chat", json=query).status_code, 404)
        self.assertEqual(self.client.get(f"documents/{doc_id}").status_code, 404)

    def test_owner_profile_and_limits(self):
        from app.services.memory_allocation import allocate

        with patch.object(settings, "MEMORY_DYNAMIC_ALLOCATION", True):
            cold = allocate(0, 0, 0, 0, 0, 0)
            busy = allocate(200, 800, 80, 90, 30, 0)
            self.assertEqual(cold["depth"], 3)
            self.assertEqual(busy["capacity"], 1500)
            self.assertLess(busy["maintenance_hours"], cold["maintenance_hours"])
            for i in range(5):
                self.store(f"I am learning Topic{i}.")
            self.generate.return_value = "Your subjects."
            self.client.post("chat", json={"question": "What are my skills?"})
            stats = self.client.get("memories/workspace").json()
            self.assertEqual(
                (stats["active"], stats["messages"], stats["accessed"]), (5, 1, 3)
            )
            self.assertEqual(stats["daily"][-1]["count"], 1)
            self.login(2)
            other = self.client.get("memories/workspace").json()
            self.assertEqual(
                (other["active"], other["messages"], other["recent"]), (0, 0, [])
            )

    def test_store_audit(self):
        from app.services.qdrant_service import QdrantService
        from evaluation.check_stores import differences

        key = self.store("I am learning Redis.")
        service = QdrantService()
        report = differences(
            service.client, service.MEMORY_COLLECTION_NAME, {key: (1,)}, ["user_id"]
        )
        self.assertEqual(sum(report.values()), 0)
        self.assertEqual(
            differences(
                service.client, service.MEMORY_COLLECTION_NAME, {}, ["user_id"]
            )["orphan"],
            1,
        )

    def test_fixed_fallback_and_response_trace(self):
        for i in range(5):
            self.store(f"I am learning Topic{i}.")
        self.generate.return_value = "Your skills."
        with patch.object(settings, "MEMORY_DYNAMIC_ALLOCATION", False):
            answer = self.client.post(
                "chat", json={"question": "What are my skills?"}
            ).json()
            self.assertEqual(answer["steps"][0]["selected"], 5)
            self.assertNotIn("ranked_source_ids", str(answer["steps"]))
            self.assertFalse(self.client.get("memories/workspace").json()["adaptive"])

    def test_periodic_catchup_selects_one_active_skill(self):
        key = self.store("I am learning Redis.")
        self.dispatch.reset_mock()
        with (
            patch.object(settings, "MEMORY_DYNAMIC_ALLOCATION", True),
            patch(
                "app.services.memory_allocation.profile",
                return_value={"maintenance_hours": 6},
            ),
        ):
            tasks.review_skills.run()
            self.dispatch.assert_called_once_with(args=(1, key), retry=False)
            self.client.post(f"memories/{key}/archive")
            self.dispatch.reset_mock()
            tasks.review_skills.run()
            self.dispatch.assert_not_called()

    def test_quiz_me_from_one_document_without_model(self):
        from app.models import Document, DocumentChunk
        from app.models.document import DocumentStatus

        text = (
            "TCP delivers ordered data over connections. "
            "UDP sends datagrams without delivery guarantees. "
            "DNS resolves domain names into addresses. "
            "ARP maps network addresses to hardware addresses. "
            "DHCP distributes network configuration to hosts."
        )
        with self.sessions() as db:
            doc = Document(
                user_id=1,
                filename="network.txt",
                stored_filename="network.txt",
                file_path="network.txt",
                file_type=".txt",
                file_size=len(text),
                status=DocumentStatus.COMPLETED,
            )
            db.add(doc)
            db.flush()
            db.add(DocumentChunk(document_id=doc.id, chunk_index=0, content=text))
            db.commit()
        with (
            patch(
                "app.services.retrieval_service.EmbeddingService",
                side_effect=AssertionError,
            ),
            patch(
                "app.services.retrieval_service.QdrantService",
                side_effect=AssertionError,
            ),
        ):
            response = self.client.post("chat", json={"question": "quiz me"})
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            self.assertEqual(len(data["quiz"]), 5)
            for item in data["quiz"]:
                self.assertEqual(len(set(item["options"])), 4)
                self.assertIn(item["correct_answer"], item["options"])
                self.assertIn(item["explanation"], text)
            self.login(2)
            self.assertIsNone(
                self.client.post("chat", json={"question": "quiz me"}).json()["quiz"]
            )
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    @patch("app.agent.tools.document_search.RetrievalService")
    def test_model_quiz_bounds(self, retrieval):
        retrieval.return_value.get_all_user_chunks.return_value = [
            {
                "document_id": 1,
                "chunk_id": i,
                "chunk_index": i,
                "score": None,
                "filename": "long.txt",
                "content": "x" * 1000,
            }
            for i in range(50)
        ]
        self.generate.return_value = "[]"
        response = self.client.post(
            "chat", json={"question": "Create a quiz from my documents"}
        )
        self.assertEqual(response.status_code, 502)
        self.assertLess(len(self.generate.call_args.args[0]), 3000)
        self.assertEqual(self.generate.call_args.kwargs["schema"]["maxItems"], 5)

    def test_short_notes_keep_available_questions_without_ai(self):
        text = (
            "TCP delivers ordered data over connections. "
            "UDP sends datagrams without delivery guarantees. "
            "DNS resolves domain names into addresses. "
            "ARP maps network addresses to hardware addresses."
        )
        doc = self.study_document(text=text)
        with patch("app.services.retrieval_service.RetrievalService.search") as search:
            for query, kind in [
                ("Can you please quiz me?", "quiz"),
                ("Make a quiz from my notes", "quiz"),
                ("Generate MCQs from this file.", "quiz"),
                ("Please create flash cards", "flashcards"),
            ]:
                with self.subTest(query):
                    response = self.client.post(
                        "chat", json={"question": query, "document_id": doc}
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    data = response.json()
                    self.assertEqual(len(data[kind]), 4)
                    self.assertEqual(len(data["sources"]), 1)
                    for item in data[kind]:
                        if kind == "quiz":
                            self.assertEqual(len(set(item["options"])), 4)
                            self.assertIn(item["correct_answer"], item["options"])
                            self.assertIn(item["explanation"], text)
                        else:
                            self.assertIn(item["answer"], text)
            search.assert_not_called()
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_practice_skips_fragments_and_duplicates_in_overlapping_passages(self):
        from app.services.quiz_practice import practice, practice_request

        first = "DNS maps names to addresses."
        second = "UDP sends independent datagrams."
        chunks = [
            {"chunk_id": 10, "chunk_index": 0, "content": first},
            {
                "chunk_id": 11,
                "chunk_index": 1,
                "content": f"ered packet transmission in a network. {first} {second}",
            },
        ]
        cards, evidence = practice(chunks, practice_request("Make flashcards"))
        self.assertCountEqual([card["answer"] for card in cards], [first, second])
        self.assertCountEqual(evidence, chunks)
        quiz, _ = practice(chunks, practice_request("Create multiple-choice questions"))
        self.assertEqual(quiz, [])

    def test_short_quiz_while_indexing_and_retry_after_ready(self):
        from app.models import Document
        from app.models.document import DocumentStatus

        sentence = "TCP delivers ordered data over connections."
        doc = self.study_document(status="PROCESSING", text=sentence)
        with patch(
            "app.services.retrieval_service.RetrievalService.search", return_value=[]
        ) as search:
            data = self.client.post(
                "chat", json={"question": "Could you test me?", "document_id": doc}
            ).json()
            cid = data["conversation_id"]
            quiz = data["quiz"]
            self.assertEqual(len(quiz), 1)
            self.assertEqual(quiz[0]["options"], [])
            self.assertEqual(quiz[0]["correct_answer"], "TCP")
            self.assertEqual(quiz[0]["explanation"], sentence)
            req = {
                "question": "What is TCP?",
                "conversation_id": cid,
                "request_id": str(uuid4()),
            }
            response = self.client.post("chat", json=req)
            self.assertEqual(response.status_code, 409)
            self.assertIn("indexing", response.json()["detail"])
            search.assert_not_called()
            saved = self.client.get(f"conversations/{cid}").json()["messages"]
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[-1]["quiz"], quiz)
            self.generate.assert_not_called()
            with self.sessions() as db:
                db.get(Document, doc).status = DocumentStatus.COMPLETED
                db.commit()
            self.assertEqual(self.client.post("chat", json=req).status_code, 200)
            search.assert_called_once()

    def test_practice_uses_last_citations_only_and_replays(self):
        from app.services.retrieval_service import RetrievalService

        sentence = "DNS resolves domain names into addresses."
        doc = self.study_document(text=sentence)
        self.study_document(text="TCP delivers ordered data over connections.")
        with self.sessions() as db:
            citations = RetrievalService().get_all_user_chunks(db, 1, doc)
        self.generate.return_value = (
            "Invented information that must never appear in practice."
        )
        for question, kind, field in [
            ("Quiz me on that", "quiz", "explanation"),
            ("Make flashcards from this", "flashcards", "answer"),
        ]:
            with patch.object(RetrievalService, "search", return_value=citations):
                cid = self.client.post(
                    "chat", json={"question": "What is DNS?"}
                ).json()["conversation_id"]
            self.generate.reset_mock()
            self.delay.reset_mock()
            req = {
                "conversation_id": cid,
                "question": question,
                "request_id": str(uuid4()),
            }
            with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
                data = self.client.post("chat", json=req).json()
                self.assertEqual(data["sources"], citations)
                self.assertEqual(len(data[kind]), 1)
                self.assertEqual(data[kind][0][field], sentence)
                self.assertEqual(data["steps"][0]["tool"], kind)
                self.assertEqual(self.client.post("chat", json=req).json(), data)
            saved = self.client.get(f"conversations/{cid}").json()["messages"]
            self.assertEqual(len(saved), 4)
            self.assertEqual(saved[-1][kind], data[kind])
            self.generate.assert_not_called()
            self.delay.assert_not_called()

    def test_practice_stops_on_scope_change_missing_sources_or_intervening_turn(self):
        from app.models import DocumentChunk

        doc = self.study_document()

        def summarize():
            return self.client.post(
                "chat", json={"question": "Summarize", "document_id": doc}
            ).json()["conversation_id"]

        changed, intervening = summarize(), summarize()
        missing_doc = self.study_document()
        missing = self.client.post(
            "chat", json={"question": "Summarize", "document_id": missing_doc}
        ).json()["conversation_id"]
        self.client.post(
            "chat",
            json={"conversation_id": intervening, "question": "I am learning Redis."},
        )
        with self.sessions() as db:
            db.query(DocumentChunk).filter_by(document_id=missing_doc).delete()
            db.commit()
        for params in (
            {},
            {"conversation_id": changed, "document_id": None},
            {"conversation_id": missing},
            {"conversation_id": intervening},
        ):
            data = self.client.post(
                "chat", json={**params, "question": "Quiz me on that"}
            ).json()
            self.assertIsNone(data["quiz"])
            self.assertEqual(data["sources"], [])
            self.assertIn("available sources", data["answer"])
        self.login(2)
        self.assertEqual(
            self.client.post(
                "chat", json={"conversation_id": changed, "question": "Quiz me on that"}
            ).status_code,
            404,
        )
        self.generate.assert_not_called()

    def test_explicit_topic_and_multiple_choice_constraints(self):
        from app.services.retrieval_service import RetrievalService

        doc = self.study_document(text="DNS resolves domain names into addresses.")
        cid = self.client.post(
            "chat", json={"question": "Summarize", "document_id": doc}
        ).json()["conversation_id"]
        result = self.client.post(
            "chat", json={"question": "Make MCQs from this", "conversation_id": cid}
        ).json()
        self.assertIsNone(result["quiz"])
        self.assertIn("enough material", result["answer"])
        self.generate.assert_not_called()
        with patch.object(RetrievalService, "search", return_value=[]) as search:
            for question in ["Quiz me on TCP", "Make flashcards about TCP"]:
                self.client.post(
                    "chat", json={"question": question, "conversation_id": cid}
                )
                self.assertEqual(search.call_args.kwargs["query"], question)
            self.assertEqual(search.call_count, 2)

    def test_plan_without_document_or_embedding(self):
        result = self.client.post(
            "chat", json={"question": "Create a study plan for me"}
        ).json()
        self.assertIn("Day 7", result["answer"])
        self.assertEqual([s["tool"] for s in result["steps"]], ["study_plan"])
        self.delay.assert_not_called()
        self.generate.assert_not_called()

    def test_plan_current_skill_and_owner(self):
        key = self.store("I am learning Redis.")
        self.login(2)
        self.store("I am learning Kubernetes.")
        self.login(1)
        query = {"question": "Create a study plan for me"}
        answer = self.client.post("chat", json=query).json()["answer"]
        self.assertIn("Redis", answer)
        self.assertNotIn("Kubernetes", answer)
        self.client.post(f"memories/{key}/archive")
        self.assertNotIn("Redis", self.client.post("chat", json=query).json()["answer"])

    def test_plan_explicit_topic(self):
        plan = self.client.post(
            "chat", json={"question": "Create a 3-day study plan for networking"}
        ).json()["answer"]
        self.assertIn("networking", plan)
        self.assertIn("Day 3", plan)
        self.assertNotIn("Day 4", plan)

    def test_general_sample_and_account_boundary(self):
        from app.services.retrieval_service import RetrievalService

        doc = self.study_document(n=150)
        self.study_document(user=2)
        self.study_document(status="FAILED")
        with self.sessions() as db:
            chunks = RetrievalService().get_all_user_chunks(db, 1)
            self.assertEqual({c["document_id"] for c in chunks}, {doc})
            self.assertEqual(len(chunks), 32)
            self.assertEqual(
                [chunks[0]["chunk_index"], chunks[-1]["chunk_index"]], [0, 149]
            )

    def test_text_available_while_indexing(self):
        doc = self.study_document(status="PROCESSING")
        self.assertTrue(self.client.get(f"documents/{doc}").json()["text_ready"])
        for question in [
            "Summarize",
            "Summary",
            "Summarise it",
            "Summarize my documents.",
            "Create a study plan for me",
        ]:
            data = self.client.post(
                "chat", json={"question": question, "document_id": doc}
            ).json()
            self.assertIn("ordered delivery", data["answer"])
            self.assertEqual(data["sources"][0]["document_id"], doc)
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_summary_fallback_and_bounds(self):
        doc = self.study_document(n=80)
        self.generate.side_effect = TimeoutError()
        data = self.client.post(
            "chat",
            json={
                "question": "Write a detailed summary of my documents.",
                "document_id": doc,
            },
        ).json()
        self.assertIn("unavailable", data["answer"])
        self.assertLess(len(self.generate.call_args.args[0]), 2600)
        self.assertEqual(self.generate.call_args.kwargs["max_tokens"], 160)
        self.assertLessEqual(len(data["sources"]), 6)

    def test_attach_switch_detach(self):
        doc = self.study_document()
        other = self.study_document()
        hidden = self.study_document(user=2)
        cid = self.client.post(
            "chat", json={"question": "Create a study plan for me"}
        ).json()["conversation_id"]
        request = {"conversation_id": cid, "question": "Summarize"}
        for key in [doc, other]:
            result = self.client.post(
                "chat", json={**request, "document_id": key}
            ).json()
            self.assertEqual(result["conversation_id"], cid)
            self.assertEqual([s["document_id"] for s in result["sources"]], [key])
        self.assertEqual(
            self.client.post(
                "chat", json={**request, "document_id": hidden}
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"conversations/{cid}").json()["document_id"], other
        )
        self.assertEqual(
            self.client.post("chat", json=request).json()["sources"][0]["document_id"],
            other,
        )
        self.client.post("chat", json={**request, "document_id": None})
        saved = self.client.get(f"conversations/{cid}").json()
        self.assertIsNone(saved["document_id"])
        self.assertEqual(len(saved["messages"]), 10)

    def test_chat_memory_roundtrip(self):
        from types import SimpleNamespace

        def run(**kwargs):
            result = tasks.process_memory.run(**kwargs)
            self.assertEqual(result["status"], "completed")
            return SimpleNamespace(id="inline")

        self.delay.side_effect = run
        self.generate.return_value = "Acknowledged"
        with patch("app.agent.tools.document_search.RetrievalService") as search:
            search.return_value.search.return_value = []
            for _ in range(2):
                self.assertEqual(
                    self.client.post(
                        "chat", json={"question": "I am learning Redis."}
                    ).status_code,
                    200,
                )
        self.assertEqual(self.delay.call_count, 2)
        records = self.client.get("memories").json()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["confirmation_count"], 2)
        self.generate.reset_mock()
        answer = self.client.post("chat", json={"question": "What am I learning?"})
        self.assertEqual(answer.json()["answer"], "You are learning Redis.")
        self.generate.assert_not_called()
        self.assertEqual(self.delay.call_count, 2)

    def test_retry_replays_one_complete_turn_and_checks_owner(self):
        doc = self.study_document()
        req = {"question": "Summarize", "document_id": doc, "request_id": str(uuid4())}
        first = self.client.post("chat", json=req).json()
        cid = first["conversation_id"]
        with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
            self.assertEqual(self.client.post("chat", json=req).json(), first)
            conflict = self.client.post("chat", json={**req, "question": "Quiz me"})
            self.assertEqual(conflict.status_code, 409)
        saved = self.client.get(f"conversations/{cid}").json()["messages"]
        self.assertEqual([m["role"] for m in saved], ["user", "assistant"])
        self.assertEqual(saved[1]["sources"], first["sources"])
        self.assertNotIn("request_key", saved[1])
        self.assertNotIn("study_data", saved[1])
        self.login(2)
        self.assertEqual(self.client.post("chat", json=req).status_code, 404)
        self.assertEqual(
            self.client.post(
                "chat", json={"question": "Explain Q2", "conversation_id": cid}
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get("conversations").json(), [])

    def test_failed_turn_leaves_no_new_chat_or_scope_change(self):
        from app.agent.schemas import ToolResult

        doc = self.study_document()
        cid = self.client.post("chat", json={"question": "Study plan"}).json()[
            "conversation_id"
        ]
        with patch(
            "app.chat.router.agent_service.run",
            return_value={"results": [ToolResult("generate", False)], "metadata": {}},
        ):
            for thread in (None, cid):
                result = self.client.post(
                    "chat",
                    json={
                        "question": "Why does TCP retransmit packets?",
                        "conversation_id": thread,
                        "document_id": doc,
                    },
                )
                self.assertEqual(result.status_code, 502)
        self.assertEqual(len(self.client.get("conversations").json()), 1)
        saved = self.client.get(f"conversations/{cid}").json()
        self.assertIsNone(saved["document_id"])
        self.assertEqual(len(saved["messages"]), 2)

    def test_practice_history_and_numbered_followups(self):
        from app.models import DocumentChunk

        doc = self.study_document()
        with self.sessions() as db:
            db.query(DocumentChunk).filter_by(document_id=doc).update(
                {
                    "content": (
                        "TCP delivers ordered data over connections. "
                        "UDP sends datagrams without delivery guarantees. "
                        "DNS resolves domain names into addresses. "
                        "ARP maps network addresses to hardware addresses. "
                        "DHCP distributes network configuration to hosts."
                    )
                }
            )
            db.commit()
        for question, kind, followup, field in [
            ("Quiz me", "quiz", "Explain question 2", "explanation"),
            ("Flashcards", "flashcards", "Show card #2", "answer"),
        ]:
            data = self.client.post(
                "chat", json={"question": question, "document_id": doc}
            ).json()
            cid = data["conversation_id"]
            saved = self.client.get(f"conversations/{cid}").json()["messages"][-1]
            self.assertEqual(saved[kind], data[kind])
            req = {"question": followup, "conversation_id": cid}
            answer = self.client.post("chat", json=req).json()["answer"]
            self.assertIn(saved[kind][1][field], answer)
            invalid = self.client.post(
                "chat", json={**req, "question": followup.replace("2", "0")}
            )
            self.assertIn("1 to 5", invalid.json()["answer"])
            detached = self.client.post("chat", json={**req, "document_id": None})
            self.assertIn("couldn't find", detached.json()["answer"])
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_semantic_hits_use_one_owned_ranked_lookup(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from sqlalchemy import event

        from app.models import DocumentChunk
        from app.services.retrieval_service import RetrievalService

        doc = self.study_document(n=3)
        self.study_document(user=2)
        self.study_document(status="FAILED")
        self.study_document()
        search = RetrievalService()
        search.embedding_service = Mock()
        search.qdrant_service = Mock()
        with self.sessions() as db:
            ids = [i for (i,) in db.query(DocumentChunk.id).order_by(DocumentChunk.id)]
            search.qdrant_service.search.return_value = [
                SimpleNamespace(payload={"chunk_id": ids[i]}, score=score)
                for i, score in [
                    (2, 0.99),
                    (3, 0.98),
                    (4, 0.97),
                    (5, 0.96),
                    (0, 0.95),
                    (2, 0.94),
                    (1, 0.01),
                ]
            ]
            queries = []
            event.listen(
                db.connection(),
                "before_cursor_execute",
                lambda *args: queries.append(args[2]),
            )
            hits = search.search(db, "protocol", 1, doc, top_k=7)
            self.assertEqual(len(queries), 1)
            self.assertEqual(
                [(h["chunk_index"], h["score"]) for h in hits], [(2, 0.99), (0, 0.95)]
            )

    def test_document_followup_reuses_verified_passages(self):
        doc = self.study_document(n=20)
        first = self.client.post(
            "chat", json={"question": "Summarize", "document_id": doc}
        ).json()
        cid = first["conversation_id"]
        self.generate.return_value = "The protocol delivers data in order."
        request = {
            "question": "Explain that more simply",
            "conversation_id": cid,
            "top_k": 1,
        }
        with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
            result = self.client.post("chat", json=request).json()
            self.assertEqual(result["sources"], first["sources"][:1])
            self.assertEqual(result["steps"][0]["tool"], "follow_up")
            self.assertIn("ordered delivery", self.generate.call_args.args[0])
            self.assertEqual(self.generate.call_args.kwargs["max_tokens"], 180)
            self.generate.side_effect = TimeoutError()
            shorter = self.client.post(
                "chat", json={**request, "question": "Make it shorter"}
            ).json()
            self.assertIn("original excerpts", shorter["answer"])
            self.assertEqual(shorter["sources"], result["sources"])
            self.assertEqual(self.generate.call_count, 2)
        self.delay.assert_not_called()

    def test_followups_stop_at_missing_sources_and_scope_changes(self):
        from app.models import DocumentChunk

        doc = self.study_document()

        def summarize():
            return self.client.post(
                "chat", json={"question": "Summarize", "document_id": doc}
            ).json()["conversation_id"]

        changed = summarize()
        deleted = summarize()
        with self.sessions() as db:
            db.query(DocumentChunk).filter_by(document_id=doc).delete()
            db.commit()
        for params, phrase in [
            ({}, "Which topic"),
            ({"conversation_id": changed, "document_id": None}, "Which topic"),
            ({"conversation_id": deleted}, "unavailable"),
        ]:
            data = self.client.post(
                "chat", json={"question": "Explain that", **params}
            ).json()
            self.assertIn(phrase, data["answer"])
            self.assertEqual(data["sources"], [])
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_fast_acknowledgement_keeps_memory_dispatch_idempotent(self):
        request = {"question": "I am learning Redis.", "request_id": str(uuid4())}
        with patch("app.chat.router.agent_service.run", side_effect=AssertionError):
            for _ in range(2):
                result = self.client.post("chat", json=request).json()
                self.assertEqual(result["steps"][0]["tool"], "acknowledge")
                self.assertNotIn("saved", result["answer"])
        self.generate.assert_not_called()
        self.delay.assert_called_once_with(user_id=1, user_message=request["question"])

    def test_mixed_requests_are_not_silently_acknowledged(self):
        from app.chat.followup import personal_statement

        for question in (
            "I prefer Java. Why?",
            "I am studying Redis, explain caching",
            "What is my preference? I prefer Rust.",
            "I am learning SQL and need help",
            "I am learning Redis. Quiz me",
            "I am learning TCP, can you summarize it?",
        ):
            self.assertFalse(personal_statement(question))

    def test_learning_recall_excludes_proficiency_before_tracking(self):
        known = self.store("I am skilled in Python.")
        current = self.store("I am currently studying operating systems.")
        for dynamic in (False, True):
            with patch.object(settings, "MEMORY_DYNAMIC_ALLOCATION", dynamic):
                result = self.client.post(
                    "chat", json={"question": "What am I studying?"}
                )
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(
                    result.json()["answer"], "You are learning operating systems."
                )
        with self.sessions() as db:
            self.assertEqual(db.get(Memory, known).access_count, 0)
            self.assertEqual(db.get(Memory, current).access_count, 2)
        self.client.post("chat", json={"question": "What are my skills?"})
        self.assertIn("Python", self.generate.call_args.args[0])

    def test_multi_topic_recall_and_focused_question(self):
        self.store("I am learning Redis for caching.")
        self.store("I am studying networking.")
        self.generate.reset_mock()
        result = self.client.post(
            "chat", json={"question": "What am I learning?"}
        ).json()
        self.assertIn("Redis for caching", result["answer"])
        self.assertIn("networking", result["answer"])
        self.generate.assert_not_called()
        self.client.post("chat", json={"question": "What am I learning for caching?"})
        self.generate.assert_called_once()

    def test_bulk_chunk_ids_match_vectors_across_insert_batches(self):
        from app.models import DocumentChunk
        from sqlalchemy import event

        doc = self.study_document()
        chunks = [f"chunk {i}" for i in range(1011)]
        calls = []

        def count(conn, cursor, sql, *args):
            if "INSERT INTO" in sql:
                calls.append(1)

        engine = self.sessions.kw["bind"]
        event.listen(engine, "before_cursor_execute", count)
        self.addCleanup(event.remove, engine, "before_cursor_execute", count)
        with (
            patch.object(tasks, "extract_text", return_value="text"),
            patch.object(tasks, "chunk_text", return_value=chunks),
            patch.object(tasks, "EmbeddingService") as enc,
            patch.object(tasks, "QdrantService") as vectors,
        ):
            enc.return_value.embed_texts.side_effect = lambda texts: [
                int(t.split()[1]) for t in texts
            ]
            tasks.process_document.run(doc)
        self.assertLess(len(calls), 10)
        with self.sessions() as db:
            saved = {
                row.id: row.content
                for row in db.query(DocumentChunk).filter_by(document_id=doc)
            }
        sent = {}
        for call in vectors.return_value.upsert_chunks.call_args_list:
            _, rows, values = call.args
            for row, value in zip(rows, values, strict=True):
                self.assertEqual(value, row.chunk_index)
                sent[row.id] = chunks[value]
        self.assertEqual(len(sent), len(chunks))
        self.assertEqual(sent, saved)

    def test_empty_learning_recall_skips_model(self):
        self.store("I am skilled in Java.")
        self.generate.reset_mock()
        response = self.client.post("chat", json={"question": "What am I learning?"})
        self.assertIn("matching active memory", response.json()["answer"])
        self.generate.assert_not_called()

    def test_compare_and_rewrite_use_both_questions_after_intermediate_turn(self):
        from app.services.retrieval_service import RetrievalService

        first, second = self.study_document(), self.study_document()
        with self.sessions() as db:
            sources = [
                RetrievalService().get_all_user_chunks(db, 1, key)
                for key in (first, second)
            ]
        self.generate.return_value = "An answer from the document."
        with patch.object(RetrievalService, "search", side_effect=sources) as search:
            cid = None
            for question in (
                "What is TCP?",
                "How does it work?",
                "What is UDP?",
                "Compare them",
                "Make it shorter",
            ):
                response = self.client.post(
                    "chat", json={"question": question, "conversation_id": cid}
                )
                self.assertEqual(response.status_code, 200, response.text)
                data = response.json()
                cid = data["conversation_id"]
                if question in ("Compare them", "Make it shorter"):
                    prompt = self.generate.call_args.args[0]
                    self.assertIn("What is TCP?", prompt)
                    self.assertIn("What is UDP?", prompt)
                    self.assertEqual(
                        {s["document_id"] for s in data["sources"]}, {first, second}
                    )
            self.assertEqual(search.call_count, 2)

    def test_comparison_does_not_cross_scope_or_memory_turn(self):
        doc = self.study_document()
        for middle in (
            {"question": "Summarize", "document_id": None},
            {"question": "I am learning Redis."},
        ):
            cid = self.client.post(
                "chat", json={"question": "Summarize", "document_id": doc}
            ).json()["conversation_id"]
            self.client.post("chat", json={**middle, "conversation_id": cid})
            result = self.client.post(
                "chat", json={"question": "Compare them", "conversation_id": cid}
            ).json()
            self.assertEqual(result["sources"], [])
            self.assertIn("two topics", result["answer"])
        self.generate.assert_not_called()


class ModelTimingTest(unittest.TestCase):
    def test_ollama_timings_and_generation_limit(self):
        from app.services.llm_service import LLMService

        with patch("app.services.llm_service.urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = json.dumps(
                {
                    "response": "Answer",
                    "load_duration": 12000000,
                    "prompt_eval_duration": 2000000,
                    "eval_duration": 41000000,
                }
            ).encode()
            model = LLMService()
            self.assertEqual(
                model.generate("question", max_tokens=320, timeout=90), "Answer"
            )
            self.assertEqual(model.last_usage["load_ms"], 12)
            self.assertEqual(model.last_usage["prompt_ms"], 2)
            self.assertEqual(model.last_usage["generation_ms"], 41)
            self.assertEqual(
                json.loads(send.call_args.args[0].data)["options"]["num_predict"], 320
            )
