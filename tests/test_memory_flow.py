"""Authenticated API and worker integration without touching the application stores."""

import json
import os
import unittest
from datetime import datetime, timedelta, timezone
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


class MemoryFlow(unittest.TestCase):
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
        self.client = self.enterContext(
            TestClient(app, base_url="http://testserver/api/v1/")
        )
        self.login(1)

    def login(self, user_id):
        self.client.headers["Authorization"] = "Bearer " + create_access_token(user_id)

    def store(self, content, kind="SKILL"):
        response = self.client.post(
            "memories", json={"content": content, "memory_type": kind}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_worker_to_agent_and_archive(self):
        for text in ["I am learning Redis.", "I am learning Redis for caching."]:
            self.assertEqual(tasks.process_memory.run(1, text)["status"], "completed")
        self.assertEqual(self.dispatch.call_count, 2)
        args = self.dispatch.call_args.kwargs["args"]
        self.assertEqual(tasks.consolidate_memory.run(*args), "CREATE")
        self.assertEqual(tasks.consolidate_memory.run(*args), "REUSE")
        self.generate.return_value = "You are learning Redis for caching."
        response = self.client.post(
            "chat", json={"question": "What am I currently learning?"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["answer"], self.generate.return_value)
        prompt = self.generate.call_args.args[0]
        self.assertIn("- I am learning Redis for caching.", prompt)
        self.assertNotIn("- I am learning Redis.\n", prompt)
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
                    datetime.now(timezone.utc),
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
                timezone.utc
            ) - timedelta(days=181)
            db.commit()
        row = self.client.get("memories").json()[0]
        self.assertTrue(row["suggested_for_archive"])
        self.assertEqual(row["status"], "ACTIVE")

    @patch("app.agent.tools.document_search.RetrievalService")
    def test_study_tools_generate_persisted_text(self, retrieval):
        retrieval.return_value.get_all_user_chunks.return_value = [
            dict(
                document_id=1,
                chunk_id=1,
                chunk_index=0,
                filename="sample.txt",
                content="A fact",
                score=None,
            )
        ]
        for name, item in [
            (
                "quiz",
                dict(
                    question="Which?",
                    options=["A", "B", "C", "D"],
                    correct_answer="B",
                    explanation="B is correct.",
                ),
            ),
            ("flashcards", dict(question="Which?", answer="B")),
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
        for target in (
            "app.workers.tasks.EmbeddingService",
            "app.services.retrieval_service.EmbeddingService",
        ):
            encoder = self.enterContext(patch(target))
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
        self.generate.return_value = "Opus"
        query = {"question": "Which codec is used?", "document_id": doc_id}
        response = self.client.post("chat", json=query)
        self.assertEqual(response.status_code, 200, response.text)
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
        from evaluation.check_stores import differences
        from app.services.qdrant_service import QdrantService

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
            dict(
                document_id=1,
                chunk_id=i,
                chunk_index=i,
                score=None,
                filename="long.txt",
                content="x" * 1000,
            )
            for i in range(50)
        ]
        self.generate.return_value = "[]"
        response = self.client.post(
            "chat", json={"question": "Create a quiz from my documents"}
        )
        self.assertEqual(response.status_code, 502)
        self.assertLess(len(self.generate.call_args.args[0]), 3000)
        self.assertEqual(self.generate.call_args.kwargs["schema"]["maxItems"], 5)
