# Workspace and per-user allocation

## Interactive workspace

The homepage includes three illustrative examples. After sign-in the dashboard uses the owner's actual activity. The browser refreshes the dashboard every 10 seconds and the idle Memories list every 15 seconds while visible. Search results are left alone to avoid creating extra access events. Dashboard refresh failures retain the last snapshot and show a reconnecting state.

- Open Quick find with Ctrl+K or Cmd+K, or the phone menu. Type a page name or recent chat or file title. Enter opens the first match and Escape closes the dialog.
- Upload from the composer. Uploading adds the file to the library. For a question restricted to one file, open its document chat.
- Select a suggestion to edit a prompt before sending. Switch between recent files and conversations or compare the last 7 and 14 UTC calendar days.
- Expand Adaptive recall to inspect the base policy. Settings sets a maximum retrieval depth. A specific request can have a different budget.
- In Agent, new answers show tool timings and selected memory counts when available. Execution details are transient. History keeps the answer text. The timer shows elapsed wait time. Generation still returns one final answer.

## Quiz practice

Ask “Quiz me” in document chat to scope practice to that file. The dashboard and Agent use the first 50 indexed chunks across the account unless a document is selected. Generic practice reads SQL directly. It looks for five complete sentences with distinct missing terms and builds four options from the text of the retrieved passages. It skips memory extraction. This format exercises recall of the original wording.

For generated questions, ask “Create a quiz from my documents” or specify a topic. These requests and generic requests with insufficient usable sentences use Ollama. The model sees at most three excerpts of 800 characters each. Broad requests sample the beginning, middle and end of the retrieved material. Coverage is partial. The configured Ollama server must support structured JSON output. The time to generate questions still depends on the machine and model.

New quiz responses support answer selection, explanations, progress, scoring and retry. History keeps a readable copy with solutions. Individual attempts and scores are local to the open view.

## How limits change

The authenticated workspace endpoint is GET /api/v1/memories/workspace. The rolling profile is derived from existing PostgreSQL rows. There is no migration or second store of user content. The activity score uses five inputs over the last 30 days. Each input is capped at its scale and divided by that scale before weighting.

| Signal | Scale | Weight |
| --- | ---: | ---: |
| User messages | 120 | 40% |
| Mean message length in characters | 500 | 10% |
| New memories | 40 | 20% |
| Distinct memories accessed | 40 | 20% |
| Distinct memories reconfirmed | 20 | 10% |

The score halves per 30 idle days after seven days without activity. The last message or memory update supplies the activity timestamp. This measures distinct recent accesses and confirmations rather than every event. Deleting data also changes the derived history. A simple complexity heuristic adds 0.2 to demand for 20 or more words or the words compare, explain, plan or review, capped at 1.

- Working set ranges from 100 to 1,500 ranked source candidates. Category queries scan eligible rows in batches of 100 and keep the strongest candidates in a heap. All distinct IDs are still tracked. This limits retained candidates, not storage or the number of rows examined.
- Depth ranges from 3 to 10 and respects the requested maximum. Semantic searches still retrieve at most three times the effective depth before ranking. Direct memory search keeps its explicit requested depth.
- Context ranges from 720 to 2,520 characters before applying the configured hard limit (1,800 by default) and the semantic cap. The budget covers the rendered memory section.
- Archive suggestions use 120–180 idle days with the existing importance and confirmation safeguards. Archiving requires user action.
- The immediate post-write task remains. Optional Celery Beat checks every six hours and rotates through one active skill per due owner for catch-up. Scores below 0.25 use a weekly interval, scores below 0.65 use daily checks and higher scores use six hours. Changing activity can change the next slot.

Set MEMORY_DYNAMIC_ALLOCATION=false to return to the previous policy. Restart API and worker after changes. Run only one optional Beat scheduler in a separate terminal with the same environment as the worker.

```powershell
python -m celery -A app.workers.celery_app:celery_app beat --loglevel=INFO --schedule "$env:TEMP\aura-beat"
```

## Validation and reproducibility

```powershell
python -m unittest discover -s tests
python -m alembic check
python -m evaluation.evaluate_allocation
python -m evaluation.check_stores
python -m evaluation.evaluate_adaptive --live
npm --prefix frontend run build
```

The read-only store audit requires both PostgreSQL and Qdrant. It compares point IDs and payloads for memories and document chunks and exits nonzero for missing, orphaned or mismatched records. Run during a quiet period. It does not compare vector values or repair data. The live evaluation requires configured Ollama and MiniLM. It isolates ranking by disabling dynamic allocation in both arms.

The [allocation run](../evaluation/results/allocation.json) uses 100 and 1,000 synthetic skill records per profile, one warm-up and 20 timed selection runs per condition. It compares fixed limits of 500 candidates, five results and 1,200 characters with per-profile limits. Light, regular and heavy profiles selected 3, 6 and 10 records. The explicitly named topic ranked first in all 12 conditions. More activity can cost more context. This narrow check does not establish better real-world accuracy or lower latency. Timings exclude SQL, embeddings, Qdrant and generation.

Development checks included browser registration, login, profile retrieval, theme switching and logout with FastAPI and a disposable PostgreSQL instance. Browser navigation and dashboard interactions used sample responses at desktop and phone widths. Integration tests use local Qdrant and controlled model responses. Live model latency, deployment data consistency and sustained workloads require target-environment measurements.
