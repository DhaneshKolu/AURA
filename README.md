# AURA

Adaptive Unified Reasoning Architecture for Personalized AI Agents

AURA answers questions about uploaded documents and personal memories. It keeps original memories in PostgreSQL, uses Qdrant for semantic search, and runs extraction and consolidation through Celery. The React client includes chat, document management, history, and controls for reviewing and restoring memories.

## Existing accounts

If an account appears missing, [check the original workspace and upgrade safely](docs/ACCOUNTS.md). This update requires migration `b4e75db193a2`. It preserves separate older accounts and their data. Stop the stack and run `python -m scripts.account_check` in the updated checkout before migrating. Use `python -m scripts.upgrade_accounts` to save a PostgreSQL dump and local uploads before the upgrade.

## Study Desk update

[Stages 17–24](docs/STUDY_STAGES.md) covers the Windows update, new database migration, saved goals, quiz progress, personalization and measured performance. For an existing installation, stop old app processes, sync the branch, back up PostgreSQL and run `python -m alembic upgrade head`. Start your local dependencies, then use `python -m scripts.study_desk --start` to launch the API, worker and frontend together. The manual commands below remain available.

## Workspace

Use **Ctrl+K** to open recent files, conversations or pages. The dashboard refreshes while visible. Expand **Adaptive recall** to see how current activity changes the working set and context budget. See the [workspace guide](docs/WORKSPACE.md) for controls, allocation experiments, optional maintenance and store checks.

## Updating an existing Study Desk checkout

If you applied the local bundle and all three patches, use the [one-time Windows sync](docs/STUDY_DESK.md#one-time-windows-sync). After that, use `git pull --ff-only` on `phase2/study-desk-quality`. Keep your existing `.env`, virtual environment and database.

## Quick start on Windows

Use Python 3.12 or 3.13, Node.js 22.12+ or 24, PostgreSQL, Redis, Qdrant, and Ollama. Run the following from the repository root in PowerShell. If you already have a virtual environment or a configured `.env`, keep them.

```powershell
python -m venv .venv-1
.\.venv-1\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Create a local PostgreSQL database named `aura` or use an existing development database. In `.env`, set `DATABASE_URL` to match your database, replace `JWT_SECRET_KEY` with the generated secret, and set `DEBUG=false` to keep SQL parameters out of logs. Keep secrets and personal data out of Git.

If Redis and Qdrant are already running, use the existing instances. For a new local installation with Docker, these commands bind the services to loopback and persist their data in named volumes.

```powershell
docker run -d --name aura-redis -p 127.0.0.1:6379:6379 -v aura-redis-data:/data redis:7
docker run -d --name aura-qdrant -p 127.0.0.1:6333:6333 -v aura-qdrant-data:/qdrant/storage qdrant/qdrant
```

Start Ollama, then prepare the database and model. The first embedding request can also download MiniLM. The API and worker need access to the same document storage directory.

```powershell
ollama pull llama3.2:3b
python -m alembic upgrade head
python -m alembic check
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the worker from the same repository root.

```powershell
.\.venv-1\Scripts\Activate.ps1
python -m celery -A app.workers.celery_app:celery_app worker --pool=solo --loglevel=INFO
```

In a third terminal, start the frontend.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open [AURA](http://localhost:5173) and [API docs](http://127.0.0.1:8000/docs). Vite proxies the same-origin `/api/v1` path to the API on `127.0.0.1:8000`. Keep a consistent browser hostname for sign-in. The readiness endpoint checks PostgreSQL only.

## Try it

1. Register a test account. Upload a PDF, DOCX, TXT, or Markdown file up to 10 MB and wait for processing to complete. Ask a question with a known answer and inspect the source.
2. In Agent, say “I am learning Redis.” Then say “I am learning Redis for caching.” Wait until both entries appear in Memories. Chat extraction is asynchronous.
3. Start a fresh conversation. Ask “What am I currently learning?” The answer should include Redis. A validated consolidation may cover both originals in a single context entry.
4. Archive the caching entry in Memories. Ask again in a new conversation. The archived purpose should stay out of recall. Restore it from Archived. History shows superseded or conflicting records.
5. Change retrieval depth in Settings. This controls the maximum original memories or semantic document matches for subsequent chat requests. General document tasks use a separate limit.

## Verification

With the backend environment activated and configured, run these from the repository root.

```powershell
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests
python -m evaluation.evaluate_adaptive
python -m evaluation.evaluate_consolidation
npm --prefix frontend run build
npm --prefix frontend run lint
```

The default test suite uses isolated fixtures. Tests for simulated database and model failures check the expected logs inside the test. Unexpected exceptions remain visible. Root-level integration scripts can write to configured services and require their own dedicated test accounts.

The [adaptive memory guide](docs/ADAPTIVE_MEMORY.md) covers weights, configuration, lifecycle behavior, the PostgreSQL integration suite, and the optional live benchmark. See [consolidation design](docs/MEMORY_CONSOLIDATION.md) for provenance validation and the original ablation results.

## Scope

This is a local research project. Back up PostgreSQL, Qdrant and uploaded documents together. Changes across those stores are not atomic. Model quality, latency on the target hardware, and behavior under sustained concurrent traffic require separate measurements.
