# Adaptive memory and agent evaluation

The [workspace guide](WORKSPACE.md) describes the per-user limits layered over this baseline, including variable archive review intervals and optional periodic catch-up.

## Decisions at retrieval time

The planner and memory tool share a category detector. An explicit learning query reads active skills directly from SQL. General profile questions can draw from all active categories. Other personal recall requests use cosine similarity. The semantic search API always returns original rows with a raw similarity score and a separate priority.

Each search uses the authenticated owner. Semantic retrieval supplies an active ID list to Qdrant, retrieves at most three times the requested result count, rejects scores below 0.45 and nonfinite scores, then loads active SQL records in a batch. Content comes from SQL. Write-time duplicate and conflict detection retain their own policies.

The initial ranking parameters are engineering choices. With importance I clamped to [0, 1], age d in days since last confirmation or creation, additional confirmations c and prior accesses a, define

```text
M = 0.40 I + 0.30 × 2^(-d/30) + 0.20 × c/(c+3) + 0.10 × a/(a+5)
```

| Query | Priority |
| --- | --- |
| General category or profile | M |
| Category with specific terms | 0.80 × fraction of query terms present + 0.20 × M |
| Semantic | 0.80 × clamped cosine similarity + 0.20 × M |

The category calculation strips common intent words. Exact term coverage can miss synonyms. Ties favor newer creation timestamps, then larger IDs. Old records lose only the recency contribution. A read never confirms a statement. Editing content or type resets confirmation and access statistics for the changed assertion. An importance-only edit keeps those statistics.

The agent selects complete records up to the requested limit (1–20) and the memory character budget. A record too long to fit is skipped so a shorter one can still qualify. The budget includes the section header, separators and bullets. Semantic requests use the smaller of the configured cap and `max(512, 240 × top_k)`. Broad category requests use the full cap. A character limit does not guarantee a model token limit.

The selector scores a pre-access snapshot. Before counting access, it locks the owner and selected rows and verifies ownership, active state, content and type again. An inconsistent snapshot aborts the read. Only selected sources gain one access each, even if a summary later represents multiple sources. Access counts measure retrieval, including requests where subsequent generation fails. Consolidation requires complete, revalidated provenance. A failed optimization falls back to the selected originals.

## Lifecycle and maintenance

| Operation | Effect |
| --- | --- |
| GET /api/v1/memories | List owned rows with status, confirmations and archive suggestions |
| POST /api/v1/memories/search | Search active originals by vector similarity and ranking |
| POST /api/v1/memories/{id}/archive | Archive an active source and invalidate its dependent summaries in one SQL transaction |
| POST /api/v1/memories/{id}/restore | Restore an archived source after checking for verified duplicates or conflicts among active peers |

A missing or foreign record returns 404. Invalid transitions return 409. Superseded and conflicted records cannot be restored through these routes. Archive leaves the vector in place and excludes its ID from normal recall. Restore checks use the existing deterministic verifiers, which cover a subset of natural language conflicts. Review newer assertions before restoring old ones.

Review suggestions require active, non-goal memories with importance below 0.5, one confirmation and at least 180 days since the latest creation, edit, confirmation or access. Only an explicit archive request changes status. No age-based deletion runs.

After a successful skill write, edit or restore, the API or extraction worker queues an optional Celery task containing only owner and memory IDs. The worker checks the current anchor, tries groups of two to five around it using up to five neighbors at similarity 0.65 or higher, and persists at most one validated group. Duplicate delivery reuses identical current provenance. Only supported learning statements qualify. This event-driven process covers new writes. It does not scan old data periodically. If dispatch fails, the source remains committed and the worker can try again on a later write.

| Setting | Default | Use |
| --- | --- | --- |
| MEMORY_ADAPTIVE_RANKING | true | Set false for baseline ordering and a single top-k vector pool |
| MEMORY_CONTEXT_CHARS | 1800 | Memory section cap from 64 to 20000 characters |
| MEMORY_AUTO_CONSOLIDATE | true | Controls dispatch and execution of new consolidation tasks |

Restart the API and worker after changing settings. The existing temporal and provenance tables are sufficient. No new migration is required for this stage.

## Reproduce the evaluation

Run the default suite with `python -m unittest discover -s tests`. To repeat the integration cases against a dedicated PostgreSQL database, set a process variable in PowerShell. The test creates and drops its own randomly named schemas. The account needs schema creation privileges. Keep the test URL out of the application dotenv file.

```powershell
$env:AURA_TEST_DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/aura_test"
python -m unittest discover -s tests -p "test_memory_flow.py"
Remove-Item Env:AURA_TEST_DATABASE_URL
```

The integration suite runs authenticated FastAPI requests, SQL persistence, local Qdrant, task bodies, prompt construction and history with controlled model outputs and dispatch. It covers cross-user access, archive rollback, restoration, repeated delivery, invalidation, access accounting, registration, document processing and study tools.

The paired benchmark runs through AgentService. Both policies get fresh synthetic data and the same planner, active-only rules and consolidation checks. Their execution order alternates. The reported times include planning through generation and exclude fixture setup. Each case has its own k. Recall@k measures relevant source coverage before compression. nDCG@k rewards earlier relevant sources using binary relevance. The empty case is scored separately. Each run verifies the final context represents exactly the selected source IDs and excludes inactive and foreign rows.

```powershell
python -m evaluation.evaluate_adaptive
python -m evaluation.evaluate_adaptive --live
```

Offline mode uses SQLite, Qdrant local, hashed word features and a generation stub. Live mode uses the same isolated data stores with MiniLM and the configured Ollama endpoint. It records model-reported prompt counts when available, answers, latency and expected keyword hits in `evaluation/results/adaptive_live.json`. Review answers manually for unsupported claims, negation, and abstentions. Keyword hits alone cannot establish correctness. Neither run measures networked PostgreSQL or Qdrant performance.

### Offline snapshot

[Paired results](../evaluation/results/adaptive_offline.json) cover 14 answerable cases and one empty case. The 17 synthetic records include three inactive sources and one foreign source.

| Measure | Baseline | Adaptive |
| --- | ---: | ---: |
| Mean Recall@k | 0.64286 | 1.00000 |
| Mean nDCG@k | 0.64286 | 1.00000 |
| Correct empty results | 1/1 | 1/1 |
| Mean memory characters | 55.87 | 59.27 |
| Median retrieval ms | 4.72 | 5.34 |

The five gains were category questions. No semantic improvement was established. The adaptive run used more context and took slightly longer in this sample. The small authored suite is a regression fixture. It cannot establish performance on unseen conversations, large histories or live models. The [earlier consolidation benchmark](MEMORY_CONSOLIDATION.md) measured word reduction in compatible groups, a different comparison.
