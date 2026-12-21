# AURA study desk handoff

Branch `phase2/performance-optimization`. Pull it, restart FastAPI and the Celery worker, then refresh Vite. No new schema migration. Use the same version in both processes.

## Try this in a fresh session

1. Open Workspace and send “Create a study plan for me”. A new account gets a seven-day template. For a different duration try “Create a 3-day study plan for computer networks”. Schedules use a suggested 45 minutes per day and support 1–30 days.
2. Upload a PDF, DOCX, Markdown or text file inside the conversation. While text is ready and vectors are indexing, try Summarize. Expand the source passages. Use AI summary for a short synthesis. On timeout AURA shows the extracts.
3. Try Quiz me and Flashcards. For text with enough distinct English sentences these use cloze practice. Short passages may require Ollama. Select a second file, send another message and refresh. Check the conversation ID stays the same.
4. Use All files to remove a file restriction. The last scope sent is saved on the conversation. A plan can use passages from the selected file. Without an explicit topic or selected file, it looks for an active first-person learning statement. The schedule is a template with practice prompts. It does not infer exam deadlines.
5. Try “I am learning Redis.” Wait for the worker to finish. Ask “What am I learning?” in another conversation. Verify the entry in Memories and check its access count. This checks storage across sessions.

## Repeat the measurements

Run from the project root with the backend virtual environment active and the usual development configuration. The API harness needs the FastAPI test client and httpx. The default uses isolated SQLite. Set AURA_TEST_DATABASE_URL only to a disposable PostgreSQL database with schema creation privileges to repeat the PostgreSQL run. Each run creates and removes its own schema.

```powershell
python -m unittest discover -s tests
python -m evaluation.stress_study
python -m evaluation.stress_study --live
npm --prefix frontend run build
```

The stress run generates repetitive networking text at 1 KiB, 1 MiB and 10 MiB and checks rejection one byte over the limit. It sends ten requests per action per size using the FastAPI test client. It uses synthetic vectors, embedded Qdrant, an inline worker and a stub model. The four fast actions assert zero generation calls. The live flag additionally probes local MiniLM startup and batch inference, two Ollama summaries and a short recall prompt separately. It does not run 10 MiB through the live model. The first model load may download uncached weights.

## Measured in the disposable development environment

| 10 MiB, PostgreSQL | Observed |
|---|---:|
| Chunks | 11,651 |
| SQL insert statements before → after | 11,651 → 12 |
| Encoder calls before → after | 11,651 → 365 |
| Indexing with synthetic vectors, single run before → after | 6.85 s → 2.78 s |
| Summary median / max | 21.41 / 27.07 ms |
| Quiz median / max | 24.42 / 25.92 ms |
| Flashcards median / max | 24.81 / 33.92 ms |
| Study plan with file median / max | 23.11 / 35.21 ms |

The previous general summary sent a 50,322-character prompt missing the final section. The new default quotes up to six passages from up to 32 positions. The fixture's ending was captured. Sampling may miss details, especially small files mixed with larger ones. These timings exclude actual neural inference and external vector server latency.

A separate isolated PostgreSQL, Redis and solo Celery test with embedded Qdrant and synthetic embeddings completed four worker jobs in 53.5, 18.9, 12.7 and 26.3 ms including dispatch and result retrieval. Repeating Redis produced one active record with two confirmations. The Java reversal left its earlier preference superseded. Recall selected the current skill in 7.71 ms. With a simulated two-second model call pending, twelve study plans completed in 185.3 ms with six concurrent clients. Browser checks used Chromium at 1366 and 390 pixels with a delayed fake encoder.

## Release checks still open

- Measure cold and warm latency on the intended laptop and real PDFs. The original 32-second search trace lacks component timings for that specific request. Inspect embedding initialization, Qdrant connection and generation separately.
- Evaluate answer quality on diverse held-out notes. Add OCR or clearly mark scanned files. Test CPU and memory pressure with several simultaneous uploads.
- History currently stores readable answer text. Source panels, quiz state and checked tasks are session-only. Follow-ups reuse the file scope. They do not automatically pass the whole transcript to the model.
- Verify attachment retention expectations. Deleting a document cascades to conversations currently linked to that document. Detach and send a message first to keep a thread.
- A single solo worker can delay new memory jobs behind long indexing tasks. Test separate queues under sustained load. Add cancellation and retry controls with idempotent message writes.
