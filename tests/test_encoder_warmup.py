"""Exercise cold start without importing neural dependencies or touching a cache."""

import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock, patch

from celery.concurrency.solo import TaskPool
from fastapi.testclient import TestClient

from app.agent.schemas import ToolContext
from app.agent.tools.memory_search import MemorySearchTool
from app.core.config import settings
from app.main import app
from app.services.embedding_service import EmbeddingService
from app.workers.celery_app import warm_solo_encoder


class WarmupTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(settings, "EMBEDDING_WARMUP", True))
        for key, value in {
            "_shared_model": None,
            "_state": "idle",
            "_warming": False,
            "startup": {},
        }.items():
            self.enterContext(patch.object(EmbeddingService, key, value))

    def test_api_stays_responsive_during_single_shared_load(self):
        started, release = Event(), Event()
        model = object()

        def load(*, cache_only):
            self.assertTrue(cache_only)
            started.set()
            if not release.wait(5):
                raise TimeoutError()
            return model

        with (
            patch.object(EmbeddingService, "_load_model", side_effect=load) as loader,
            ThreadPoolExecutor(2) as pool,
        ):
            with TestClient(app) as client:
                try:
                    self.assertTrue(started.wait(2))
                    EmbeddingService.start_warmup()
                    request = pool.submit(EmbeddingService)
                    status = pool.submit(client.get, "/api/v1/health/encoder").result(2)
                    self.assertEqual(status.json()["state"], "loading")
                    self.assertEqual(client.get("/api/v1/health").status_code, 200)
                    self.assertFalse(request.done())
                finally:
                    release.set()
                self.assertIs(request.result(2).model, model)
                self.assertEqual(
                    client.get("/api/v1/health/encoder").json()["state"], "ready"
                )
                self.assertIs(EmbeddingService().model, model)
                loader.assert_called_once()

    def test_disabled_startup_and_status_do_not_import_model(self):
        with (
            patch.object(settings, "EMBEDDING_WARMUP", False),
            patch.object(EmbeddingService, "start_warmup") as warm,
        ):
            with TestClient(app) as client:
                self.assertEqual(
                    client.get("/api/v1/health/encoder").json(),
                    {"state": "idle", "warmup_enabled": False},
                )
            warm_solo_encoder(SimpleNamespace(pool=Mock(spec=TaskPool)))
            warm.assert_not_called()

    def test_celery_warms_only_solo(self):
        with patch.object(EmbeddingService, "start_warmup") as warm:
            warm_solo_encoder(SimpleNamespace(pool=object()))
            warm.assert_not_called()
            warm_solo_encoder(SimpleNamespace(pool=Mock(spec=TaskPool)))
            warm.assert_called_once()

    def test_cache_miss_never_downloads_during_warmup_and_demand_can_retry(self):
        model = object()
        loader = Mock(side_effect=[OSError("missing"), OSError("missing"), model])
        with patch.dict(
            sys.modules,
            {"sentence_transformers": SimpleNamespace(SentenceTransformer=loader)},
        ):
            with self.assertLogs("uvicorn.error", level="WARNING"):
                EmbeddingService._warm_cached()
            loader.assert_called_once_with(
                EmbeddingService.MODEL_NAME, local_files_only=True
            )
            self.assertEqual(EmbeddingService.status()["state"], "failed")
            with self.assertLogs("uvicorn.error", level="WARNING") as logs:
                self.assertIs(EmbeddingService().model, model)
            self.assertIn("Cache unavailable", logs.output[0])
            self.assertEqual(EmbeddingService.status()["source"], "online fallback")


class RecallTest(unittest.IsolatedAsyncioTestCase):
    async def test_semantic_recall_runs_off_the_event_loop(self):
        main = get_ident()

        def recall(*args, **kwargs):
            self.assertNotEqual(get_ident(), main)
            return [], {}

        with patch("app.agent.tools.memory_search.MemoryRecall") as service:
            service.return_value.recall.side_effect = recall
            result = await MemorySearchTool().execute(
                ToolContext(
                    user_id=1, query="Do you remember Redis?", metadata={"db": Mock()}
                )
            )
            self.assertTrue(result.success, result.error)
