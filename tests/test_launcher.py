from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts import study_desk


class LaunchTests(TestCase):
    def test_model_tag_requires_exact_match(self):
        with patch.object(
            study_desk,
            "read",
            return_value=b'{"models":[{"name":"llama3.2:3b"},{"name":"demo:latest"}]}',
        ):
            self.assertTrue(study_desk.model_available("http://test", "llama3.2:3b"))
            self.assertTrue(study_desk.model_available("http://test", "demo"))
            self.assertFalse(study_desk.model_available("http://test", "llama3.2"))

    def test_check_explains_failure_without_printing_config(self):
        settings = SimpleNamespace(
            JWT_SECRET_KEY="",
            DATABASE_URL="never-print-this",
            REDIS_URL="",
            QDRANT_URL="http://invalid",
            OLLAMA_URL="",
            OLLAMA_MODEL="demo",
        )
        output = StringIO()
        with (
            patch.object(
                study_desk,
                "db_current",
                side_effect=RuntimeError(settings.DATABASE_URL),
            ),
            patch.object(study_desk, "check_redis", return_value=True),
            patch.object(study_desk, "read", side_effect=TimeoutError),
            redirect_stdout(output),
        ):
            failures = dict(study_desk.checks(settings, False))
        self.assertTrue(failures["Database and migrations"])
        self.assertTrue(failures["Local signing key"])
        self.assertFalse(failures["Qdrant"])
        self.assertNotIn(settings.DATABASE_URL, output.getvalue())
        self.assertIn("alembic upgrade head", output.getvalue())

    def test_new_install_requires_signing_key(self):
        from app.core.config import Settings
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            Settings(_env_file=None, DATABASE_URL="sqlite://", JWT_SECRET_KEY="")
