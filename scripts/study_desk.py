"""Check a local AURA setup or run API, solo worker and Vite from one terminal."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from time import monotonic, sleep
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "frontend"
VITE = UI / "node_modules" / "vite" / "bin" / "vite.js"
DESK = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000/api/v1"


def read(url):
    with urlopen(url, timeout=3) as response:
        return response.read(1024 * 1024)


def db_current(url):
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import create_engine

    engine = create_engine(
        url, connect_args={"connect_timeout": 5} if url.startswith("postgresql") else {}
    )
    try:
        with engine.connect() as conn:
            installed = set(MigrationContext.configure(conn).get_current_heads())
            expected = set(
                ScriptDirectory.from_config(Config("alembic.ini")).get_heads()
            )
            return bool(expected) and installed == expected
    finally:
        engine.dispose()


def check_redis(url):
    from redis import Redis

    with Redis.from_url(url, socket_connect_timeout=3, socket_timeout=3) as client:
        return client.ping()


def model_available(url, name):
    models = json.loads(read(url.rstrip("/") + "/api/tags"))["models"]
    return any(row["name"] in {name, name + ":latest"} for row in models)


def running():
    return json.loads(read(API + "/health/ready"))[
        "status"
    ] == "ready" and b'id="root"' in read(DESK)


def checks(settings, verify):
    # Keep exceptions and connection strings out of diagnostic output.
    items = [
        (
            "Local signing key",
            lambda: (
                bool(settings.JWT_SECRET_KEY.strip())
                and not settings.JWT_SECRET_KEY.startswith("your-secret-key")
            ),
            "Replace the example JWT_SECRET_KEY in .env.",
            True,
        ),
        (
            "Database and migrations",
            lambda: db_current(settings.DATABASE_URL),
            "Check DATABASE_URL. Back up PostgreSQL and run python -m alembic upgrade head.",
            True,
        ),
        (
            "Frontend",
            lambda: shutil.which("node") and VITE.is_file(),
            "Install Node and run npm --prefix frontend ci.",
            True,
        ),
        (
            "Redis",
            lambda: check_redis(settings.REDIS_URL),
            "Start Redis for Celery jobs and check REDIS_URL.",
            True,
        ),
        (
            "Qdrant",
            lambda: bool(read(settings.QDRANT_URL.rstrip("/") + "/readyz")),
            "Start Qdrant for semantic search and indexing.",
            False,
        ),
        (
            "Embedding package",
            lambda: find_spec("sentence_transformers") is not None,
            "Install requirements.txt. Model weights load separately.",
            False,
        ),
        (
            "Ollama model",
            lambda: model_available(settings.OLLAMA_URL, settings.OLLAMA_MODEL),
            "Start Ollama and pull the configured OLLAMA_MODEL.",
            False,
        ),
    ]
    if verify:
        items.append(
            (
                "API and Study desk",
                running,
                "Start the current API and frontend on ports 8000 and 5173.",
                True,
            )
        )

        def workers():
            from app.workers.celery_app import celery_app

            return celery_app.control.ping(timeout=3)

        items.append(
            ("Worker", workers, "Check the Celery worker and its broker.", True)
        )
    for name, test, hint, required in items:
        try:
            passed = bool(test())
        except Exception:
            passed = False
        print(
            ("[OK] " if passed else "[CHECK] ")
            + name
            + ("" if passed else " - " + hint),
            flush=True,
        )
        if not passed:
            yield name, required


def start():
    py = sys.executable
    commands = [
        (
            "API",
            [
                py,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            ROOT,
        ),
        (
            "Worker",
            [
                py,
                "-m",
                "celery",
                "-A",
                "app.workers.celery_app:celery_app",
                "worker",
                "--pool=solo",
                "--loglevel=INFO",
            ],
            ROOT,
        ),
        (
            "Frontend",
            [
                "node",
                str(VITE),
                "--host",
                "127.0.0.1",
                "--port",
                "5173",
                "--strictPort",
            ],
            UI,
        ),
    ]
    children = []
    try:
        for label, cmd, cwd in commands:
            children.append((label, subprocess.Popen(cmd, cwd=cwd)))
        announced = False
        deadline = monotonic() + 90
        while True:
            for label, child in children:
                if child.poll() is not None:
                    print(
                        label
                        + " stopped. Check the log above and close duplicate servers."
                    )
                    return 1
            if not announced:
                try:
                    announced = running()
                except (OSError, ValueError, KeyError):
                    pass
                if announced:
                    print(
                        "Open "
                        + DESK
                        + " | Press Ctrl+C here to stop the three local services.",
                        flush=True,
                    )
                elif monotonic() > deadline:
                    print(
                        "Startup timed out. Check ports 8000 and 5173 and your database."
                    )
                    return 1
            sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        for _, child in reversed(children):
            if child.poll() is None:
                child.terminate()
        for _, child in children:
            try:
                child.wait(timeout=12)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--start", action="store_true", help="Launch local development services"
    )
    group.add_argument(
        "--running",
        action="store_true",
        help="Also check the running API, frontend and worker",
    )
    args = parser.parse_args()
    try:
        from app.core.config import settings
    except ImportError:
        print("Activate the project environment and install requirements.txt.")
        return 1
    except ValueError as exc:
        fields = (
            [str(error["loc"][0]) for error in exc.errors()]
            if hasattr(exc, "errors")
            else []
        )
        print(
            "Check your .env configuration. Invalid fields include " + ", ".join(fields)
        )
        return 1
    failed = list(checks(settings, args.running))
    if not any(required for _, required in failed):
        from scripts.account_check import verify_workspace

        try:
            matched = verify_workspace(settings.DATABASE_URL, initialize=args.start)
        except Exception:
            matched = False
        if not matched:
            print(
                "[CHECK] Cannot verify the original database. Run python -m scripts.account_check and check DATABASE_URL before starting."
            )
            return 1
    if args.start and not any(required for _, required in failed):
        if failed:
            print(
                "Starting with limited features. Resolve checks above before uploading files or using AI.",
                flush=True,
            )
        return start()
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
