# AURA Study Desk · Stages 17–24

## Update a Windows checkout

**Account continuity update** — For a checkout already tracking the branch, use the [account check and backup instructions](ACCOUNTS.md) first. The following older sequence is for initial migration from the patched bundle.

Use the root of the existing checkout with the project virtual environment active. Stop any old copies of the API, frontend and worker first. Back up your PostgreSQL database. The following PowerShell sequence works for a checkout that already tracks the GitHub branch and for the original patched bundle.

```powershell
git fetch origin phase2/study-desk-quality:refs/remotes/origin/phase2/study-desk-quality
if ($LASTEXITCODE -ne 0) { throw "Fetch failed" }
git show origin/phase2/study-desk-quality:scripts/sync_study_desk.py | python -
if ($LASTEXITCODE -ne 0) { throw "Sync stopped. Check git status." }
python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "Migration failed" }
python -m scripts.study_desk --start
```

The [sync helper](../scripts/sync_study_desk.py) recognizes the original patched bundle, keeps a backup branch and rejects overlapping edits. If already synced, use `git pull --ff-only` for later updates. Keep local edits and logs out of commits. There is no patch to reapply. For a fresh installation use [Quick start](../README.md#quick-start-on-windows) and run `npm --prefix frontend ci` once before using the launcher.

The launcher checks the database revision, signing key, Node, Redis, Qdrant, the embedding package and the configured Ollama model. Start PostgreSQL, Redis, Qdrant and Ollama separately. Checks for the embedding library and Ollama do not load weights. The launcher allows limited operation without the model or vector services, so you can still organize goals. Resolve any warnings before testing document ingestion, semantic search or generated answers.

Open [the local workspace](http://127.0.0.1:5173). Sign in again if you previously used localhost, since browser storage is per origin. Use Ctrl+C in the launch terminal to stop the three child processes. In another terminal, `python -m scripts.study_desk --running` also checks the frontend, API readiness and a Celery ping. Run the same command without flags to check prerequisites only. Either check returns a nonzero exit code on any failed check.

## Student walkthrough

| Stage | Try this | Expected behavior |
|---|---|---|
| 17 · Knowledge changes | In Memories, add “I live in Hyderabad.” as a fact, then “I live in Mumbai.” | Needs review shows the existing and proposed facts. Choose which to keep. A clear update such as “I moved to Bengaluru.” can replace one matching location automatically. History retains the previous record. |
| 18 · Personalization | Save “I prefer Java for backend development.” Select a networking document and ask “Explain TCP using my preferred programming language.” | The prompt includes relevant passages and a matching preference. “Explain TCP without my preferences” skips personal recall. Personalization requires an explicit request. A current study goal can supply context when exactly one is active. |
| 19 · Persistent goals | Open Goals. Enter GATE 2027, topics Networks, TOC and COA, seven sessions, 90 daily minutes and a target of 65. Complete the first session, then refresh. | The checkmark, activity and progress survive. Undo, pause, resume and archive are available. The account owns the plan across devices. |
| 20 · Planning | Try “Create a 7-day study plan for networking with 2 hours per day”, “I completed day 1”, “I missed day 2. Reschedule the remaining topics.” and “What should I study today?” in one conversation. | The plan preserves completed work, fits future sessions into the remaining dates and flags impossible schedules. “I scored 42 in my mock and struggled with COA” prioritizes COA. Use Goals to choose between multiple plans. |
| 20 · Practice | Answer a quiz, refresh, finish it with at least one miss and choose Plan a review or Retry missed. | The saved round resumes at the next unanswered question. A review plan uses explanations for the missed questions. A retry keeps the original question numbers. |
| 21 · Load | Run the benchmark below. | The report separates candidate selection from authenticated chat latency and tests competing updates. |
| 22 · Comparison | Compare baseline and adaptive results for the same questions. | The report lists wins, losses, ties, regressions and a sign test. |
| 23 · Insights | Open My activity, inspect an activity date and view Benchmark. | Personal totals and timing samples come from your account. The benchmark tab displays a fixed synthetic comparison. |
| 24 · Local release | Use the launcher and run the checks above. | Startup verifies the schema and reports unavailable dependencies. Public hosting still needs separate release work. |

### Behavior and limits

- The planner uses explicit phrases and calendar rules. A plan needs a subject, a selected document or a recognized current learning memory to be saved. A generic sample is labeled. Use the Goals form for exact topics, scores and dates. Supported deadlines use YYYY-MM-DD. The default study timezone is Asia/Kolkata. Set `STUDY_TIMEZONE` to another IANA zone to change it for the installation.
- Plans start with 1–30 sessions, at least one per topic. The daily limit is 10–720 minutes **per plan**. A weak topic can add a session. The limit is 60 sessions after revisions. A deadline must be within 730 days. Completed sessions consume their recorded time on their completion date when replanning. The scheduler can shorten sessions to ten minutes, with several on one date. It does not guarantee coverage of an entire syllabus or coordinate budgets across separate goals.
- Scores and targets use a 100-point scale. Quiz accuracy counts all submitted answers, including retries. A reveal counts as a miss. Restart resets the current round while keeping aggregate counters. Unsubmitted drafts are local. Deleting a chat removes its attempts. Saved goals, including excerpts used for study, remain independent of the chat and can be archived. An archive retains data.
- Goal updates and quiz attempts are versioned. If a second tab changes a plan or quiz, reload before trying again. The server rejects stale changes with HTTP 409. Impossible budgets return HTTP 422. Insights uses up to 100 recent assistant replies for tool timings and quiz counters, and up to 100 non-archived plans for session totals. Its activity days use UTC.
- Migration `a8c21e610917` creates the study goal table. Downgrading it drops saved goals. Restore a verified backup if you need to recover their contents. The launcher never changes the schema.

## Reproducible evaluation

From the repository root in a configured environment, install the test dependency once. Playwright and its browser are optional and only needed for the browser walkthrough.

```powershell
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests
npm --prefix frontend run build
npm --prefix frontend run lint
python -m evaluation.study_benchmark
python -m evaluation.stress_study
python -m pip install playwright
python -m playwright install chromium
python -m evaluation.browser_walkthrough
```

The benchmark prints JSON to standard output and leaves tracked results intact. Use `--quick` for a smoke test. By default the chat workload uses temporary SQLite. Set `AURA_TEST_DATABASE_URL` to a **dedicated disposable PostgreSQL** database for integration testing. The harness creates and removes test schemas there. The browser walkthrough uses compiled frontend files and isolated authenticated FastAPI requests. It substitutes external model and worker calls. Use a default API base URL for that build.

### Reference run, 23 December 2026

Candidate selection ran 20 timed passes after a warmup over synthetic in-memory records, with a 100-entry ranking heap and a five-result limit. The expected active record ranked first at all three sizes. Ineligible exact matches belonged to a different account or were superseded.

| Candidates | Median | 95th percentile |
|---:|---:|---:|
| 1,000 | 5.10 ms | 9.03 ms |
| 10,000 | 48.85 ms | 62.31 ms |
| 100,000 | 595.51 ms | 1,036.36 ms |

Selection still scans the input. The heap limits retained rankings, while duplicate tracking and the benchmark fixture consume additional memory. SQL lookup, embeddings and generation are excluded. At larger scales, benchmark indexed candidate selection against the same recall checks before replacing the scan.

The PostgreSQL workload used a FastAPI test client, two accounts, one active plan per account and 100 timed “What should I study today?” requests per concurrency level. Four competing edits using one plan version produced one success and three conflicts. No model was called. Network, document indexing, browser rendering and token generation are outside these measurements.

| Concurrent clients | Median | 95th percentile | Requests per second |
|---:|---:|---:|---:|
| 1 | 24.12 ms | 50.20 ms | 35.01 |
| 4 | 92.01 ms | 149.87 ms | 41.74 |
| 8 | 106.16 ms | 168.52 ms | 71.21 |

The paired comparison uses [15 synthetic questions](../evaluation/evaluate_adaptive.py), lexical vectors, SQLite and embedded Qdrant. Mean recall at the requested depth across 14 nonempty cases was 0.64286 for the baseline and 1.0 with adaptive ranking. Both policies returned no result for the empty case. Five cases improved and ten tied. The two-sided exact sign test on five non-ties gave p = 0.0625. This is a small regression fixture. It cannot establish gains on held-out students, live generation quality or general statistical significance. The [dashboard snapshot](../frontend/src/pages/recall-sample.json) contains only these synthetic aggregates.

### Release boundary

The supported target here is local development. The Vite development server and solo worker are for a laptop. No public deployment is configured. The public task demo routes have been removed. Before opening the system to external users, run the frontend behind a production server with HTTPS, configure origin and secret management, validate backup restoration, test the complete model stack on representative documents and measure queue backlog and resource use under simultaneous uploads. See [remaining release checks](STUDY_DESK.md#release-checks-still-open).
