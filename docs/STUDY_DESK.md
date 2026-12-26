# AURA study desk handoff

Start with [Stages 17–24](STUDY_STAGES.md) for the current update, launcher, walkthrough and evaluation. Migration `a8c21e610917` adds persistent study goals after the message migration below.

Branch `phase2/study-desk-quality` builds on `a0f8619`. Back up the database and run `python -m alembic upgrade head` before starting the updated API. Restart FastAPI and the Celery worker at the same revision and rebuild or refresh the frontend. Migration `f04c70be8012` adds two nullable message columns and a unique request index. Downgrading removes saved practice data and retry identifiers but keeps message text.

## Semantic routing and conversational evidence

AURA now classifies free-form study requests with a small trained model over the existing MiniLM vectors. The weights ship with the application. On top of `2fae4ec` this needs no additional install, migration, model download or reindex. Stop the API and worker, run `git pull --ff-only` on `phase2/study-desk-quality`, then run `python -m scripts.study_desk --start`. Keep the existing database and file storage.

Try this with two topics that actually appear in your file.

1. Ask about the first topic and then the second. Check the top passage for each.
2. Ask “How do those two stack up against each other?” Open both citations and check the differences against the text.
3. Ask a follow-up about a changed condition. Then switch files and repeat the follow-up. AURA should ask which subject you mean when it cannot resolve a reference in the new selection.
4. Ask for a fresh topic by name. Check that its answer comes from the new search.

### How the decision works

- Explicit mode choices, greetings, memory operations, goal changes and direct study commands keep their existing paths. The semantic planner refines remaining document questions in Auto and Study only. General chat skips it.
- A clear request for an outline or recap goes directly to the summary tool. A whole-file outline samples passages without an intent or generation call. A named outline searches for its subject first. Brief extractive summaries return up to three cited points. For structured notes, the section headings keep their coverage.
- A regular question needs a single MiniLM encoding. The classifier scores seven intents using that vector and a small set of learned word and word-pair features. The same vector goes to document retrieval. Only the classifier weights and vocabulary are cached by the router.
- A direct choice needs a lead of at least 0.15 over the next score and a minimum classifier score of 0.40. Overviews need 0.52 and automatically starting a quiz or flashcards needs 0.65. These regression scores are not probabilities. The previous cosine thresholds do not apply.
- Short named topics can go straight to search. A new chat cannot inherit an earlier subject. For uncertain requests with recent evidence or a moderate study signal, Ollama can choose a read-only intent or ask for clarification. The decision request is capped at 24 generated tokens and an 18-second timeout. It contains the current question and up to two recent subjects, with at most one intervening follow-up. It cannot set a user, file, search filter or memory operation.
- Follow-ups combine rechecked citations with a fresh search for the subject and new constraint. Comparisons use two recent subjects. Inferred practice in an existing thread prefers the previous answer's citations. An explicit file request uses the selected files. Earlier assistant prose never serves as evidence.
- Regular search requests a bounded pool of candidate IDs from Qdrant. SQL rechecks the account, file and readiness in one lookup. A second ranking pass rewards matching terms, identifiers and sentence-level negation. The API still reports the original cosine score, so final passage order can differ from raw score order. A document outside the candidate pool cannot be recovered by reranking.
- Ordinary document answers use at most 3,200 characters of passage bodies. Follow-up reasoning uses at most five excerpts and 2,400 characters. Open the citations for the full original passages. Out-of-range citations, refusals and some unrelated answers trigger a quoted fallback. Word overlap cannot verify all claims, detect every contradiction or distinguish every paraphrase.
- API responses and saved history have an optional `routing` object with the final intent, decision method, leading candidate, `classifier_score`, margin and elapsed milliseconds. Older turns can have `similarity` instead. A missing trace means this route was skipped or unavailable. `context_fallback` marks an answer that did not pass the evidence checks.

The first request can still pay encoder startup costs. Ambiguous turns can require a separate Ollama decision before answer generation. Set `SEMANTIC_ROUTING=false` and restart the API to skip intent classification. Ranking and prompt limits remain in effect.

### Model and evaluation boundaries

The shipped `app/agent/intent_weights.json` contains a linear ridge classifier fitted to 156 synthetic requests in `evaluation/intent_examples.json`. It contains no account records, documents, chat history or answer bank. Maintainers can produce a candidate model with `python -m evaluation.train_intent --output candidate.json` using the installed MiniLM encoder. Training is offline and optional. Evaluate any change in an isolated checkout before replacing the packaged weights. The weights require the same normalized 384-dimensional MiniLM embedding space.

| Synthetic check | Previous classifier | Trained classifier |
|---|---:|---:|
| Earlier 32 questions | 8 correct, 2 wrong, 22 deferred | 22 correct, 1 wrong, 9 deferred |
| Separate 48 questions | 14 correct, 1 wrong, 33 deferred | 30 correct, 0 wrong, 18 deferred |
| Top passage across 14 retrieval probes | 10 correct | 14 correct after reranking |

These are small English test sets using the FP32 ONNX export of MiniLM on CPU. The classifier metrics count only direct decisions. The separate 48-question set was excluded from fitting. One known error on the earlier set was interpreting a brief overview as a lesson. Generation quality, live latency and success on deferred turns need separate measurements with the configured Ollama model.

### Reproduce the checks

Run these in the activated environment from the repository root. The first check needs no model weights. The remaining checks use the configured encoder, and the live check also needs Ollama.

```powershell
python -m evaluation.check_semantic_chat --outline-only
python -m evaluation.evaluate_semantic
python -m evaluation.check_semantic_chat
python -m evaluation.check_semantic_chat --live
```

The outline check uploads two synthetic files with synthetic indexing vectors. It checks that a short outline of the selected file uses the summary tool, covers all three fixture topics and quotes the right source for each bullet. It fails if the chat request invokes the intent classifier or Ollama.

The second command reports wrong decisions and abstentions separately for two calibration groups and two evaluation groups. It also compares dense and reranked search on the original six queries and eight additional contrast cases. Add `--ollama` to that command to test the resolver separately on **every** abstention with the same earlier TCP and UDP questions. This diagnostic makes more model calls than normal chat. It does not measure end-to-end answer accuracy.

The final two checks repeat the outline assertions with the real encoder and exercise topic switches, comparisons and follow-ups. The default chat check simulates generation. The live check uses actual Ollama answers and prints timings. It also reports Ollama’s independent intent prediction for the outline. A disagreement in that diagnostic cannot override the explicit command in chat. Inspect the printed answers for relevance, factual accuracy and clarity. All four checks leave existing accounts, files and vector collections alone.

## Ask about anything or start with a file

This chat update follows the [account upgrade](ACCOUNTS.md) and adds no database migration. With the account upgrade complete, stop the running AURA processes, pull the branch with `git pull --ff-only`, and restart with `python -m scripts.study_desk --start`. Refresh the browser.

| Chat mode | When to use it |
|---|---|
| **Auto** | Start here. Common requests like writing a draft can go straight to Ollama. Ordinary questions skip retrieval when the account has no files. With files, AURA can search first. An empty search can lead to an answer marked **General knowledge** with a notice that no passage matched. |
| **General chat** | Talk, brainstorm, code or learn from examples. The selection stays available when you return to Auto. This mode skips file search, saved memories, memory extraction and study actions. The conversation still appears in History. For an explicit file request use **Ask in Auto**. |
| **Study only** | Keep questions in the study workflow. Use this when a missing passage should end the search. Plans, quizzes, summaries and personal recall remain available. |

Try a file you have never read.

1. Select it, then ask “say about the document” or choose **Start here**. Both use sampled text directly. The beginner view suggests a starting point when a topic can be identified. Open a citation to check the passage.
2. Choose **Explain simply** for a source-based explanation. To explore beyond the text, choose **General chat · Learn about …** when available. This sends the named topic in a new question. The source passages stay out of that prompt.
3. Ask “Give me an example” or “Make it shorter”. AURA can use up to three consecutive general turns in the current conversation and file selection. It limits each earlier question to 240 characters and each earlier reply to 480. A study turn or change of file breaks that context.
4. Switch back to **Auto** and ask “According to this PDF, what does it say about TCP?” Explicit file references keep the search grounded. Unmatched short terms such as an unfamiliar abbreviation in a selected file can be sent to General chat with a separate click.

Routing uses English commands, semantic similarity and the current conversation. It can miss an intent or retrieve an unrelated passage. Choose a mode explicitly when the distinction matters. General answers use the configured Ollama model and can be wrong or out of date. The **From your files** label means the answer has supporting passages available to inspect. It does not independently verify each claim.

The chat API accepts `mode` values `auto` (default), `general` and `study` per request. The browser restores the last submitted mode on reload. New conversations start in Auto. The reply's final step identifies the actual tool, including `general_chat` and the `general_after_search` method. Keep the same mode, scope and question when retrying a request ID. A model failure returns a retryable error and leaves no partial turn.

Run `python -m unittest discover -s tests` for the API regressions. The offline `python -m evaluation.stress_study` run checks the overview and beginner paths across 1 KiB, 1 MiB and 10 MiB synthetic files, including zero encoder and model calls at answer time. The [browser walkthrough](../evaluation/browser_walkthrough.py) exercises the mode switch, history, source links and guided lesson with a stubbed model.

## Conversation and PDF update

For an existing installation, follow the [account check, backup and upgrade](ACCOUNTS.md). The account changes require a migration. Previously indexed files remain usable.

Start a fresh conversation and try these checks.

| Request | Expected behavior |
|---|---|
| Hello, my name is Mira | A local greeting appears. The worker receives the disclosure after the reply. An immediate name question can use the previous turn while the worker is pending. |
| What is this PDF about? | AURA samples the selected file directly. An overview uses recognizable numbered sections and topic labels when available. |
| Summarize this PDF | A quick summary favors complete statements and omits broken table entries when it can find readable prose. Click a bracketed number to inspect the supporting passage beside the answer. |
| Explain that more simply | For an outline, AURA rechecks the cited passages and restates common relationships locally. Other answers can require Ollama. |
| Quiz me on that | Questions come from the cited passages. AURA asks for a short typed answer when the passage lacks plausible alternatives. |
| Write a detailed summary of my documents | Ollama gets one bounded request. Common refusals, missing or out-of-range citations, an unrelated response with no term overlap, or a timeout leave the source summary available. Check Timing breakdown to see which path ran. |

The overview and quick summary sample up to 32 positions and return up to six source passages. Long documents can have additional sections. English headings, flattened tables and common mathematical expressions are recognized heuristically. A failed rewrite check protects against some common generation failures and does not verify each factual claim. If a selected document has no semantic match for a short named topic, AURA checks that file for the literal phrase. If neither lookup finds evidence, Study only reports the missing match. Auto can answer ordinary questions using general knowledge as described above.

## One-time Windows sync

Only for an existing `phase2/study-desk-quality` checkout at `10b6f79` with the UTC, live tuning and encoder warmup changes applied. New clones can switch directly to the GitHub branch. In PowerShell, from the repository root, fetch the branch and review [the sync helper](../scripts/sync_study_desk.py) before running it.

```powershell
git fetch origin phase2/study-desk-quality:refs/remotes/origin/phase2/study-desk-quality
if ($LASTEXITCODE -eq 0) {
    git show origin/phase2/study-desk-quality:scripts/sync_study_desk.py | python -
}
```

The helper checks for the exact patched files using a temporary Git index. When they match, it retains the original local branch as `phase2/study-desk-before-sync` and connects `phase2/study-desk-quality` to GitHub. It stops for staged changes, conflicting edits or incomplete snapshots. Unrelated local edits, including benchmark results such as `evaluation/results/allocation.json`, stay unstaged. Untracked files stay local. It leaves local environment files and uploaded documents alone. After syncing, check the migration instructions before launching the updated services.

## Optional background encoder loading

With MiniLM cached, set `EMBEDDING_WARMUP=true` in the project root `.env` and restart the API and solo Celery worker. Both start their own cache-only load in a background thread. Each process keeps its own model and consumes memory. Leave this off for services that never need vectors. Prefork workers retain on-demand loading. For laptop measurements, use one Uvicorn process without auto-reload and keep both services running.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/encoder
```

The endpoint reports only the API process. It never forces initialization. Idle means loading has not started. During loading, a semantic query can still wait for the shared model. Ready means weights are loaded. The first encode may still incur a small initialization cost. Failed warmup leaves the usual on-demand retry available, including online fallback for missing files. Check worker logs separately. Overall process startup cost remains, but non-vector actions can run during the import. Running the model benchmark starts a different Python process and cannot verify API reuse.

## Multi-turn checks

Ask “What is TCP?”, “How does it work?”, “What is UDP?”, “Compare them”, then “Make it shorter” in a single chat with a networking document. AURA reads up to eight consecutive question and answer pairs. Each previous question is limited to 220 characters. Comparisons alternate sources from the last two independent document answers. Use a retrieval depth of at least two. A scope change, missing references or an intervening memory exchange stops the chain. The assistant asks for context if it cannot resolve the reference. This handles explicit follow-up phrases, not arbitrary pronouns.

“What am I studying?” filters active skills for first-person learning or studying statements before ranking and updating access counts. “What are my skills?” still includes proficiencies. An empty memory lookup skips generation. For ordinary generated answers the model request is limited to 320 output tokens with a 90-second socket timeout. Model quizzes use a 75-second timeout. Check Timing breakdown after an AI answer for model load, prompt processing and generation times. These are Ollama-reported components of the step and should not be added to its total.

## Going deeper into a document

Select a file in Auto or Study only. Ask “Can you explain the things somewhat deeper?” as your first question, or choose **Go deeper** after a cited reply.

- The quick overview reads the indexed text, extracts headings or representative sentences and adds links to the original passages. It makes no Ollama call.
- For a deeper explanation, AURA looks for a subject in the current conversation. After a cited answer it checks that the passages still belong to you and are available in the same file selection. An explicit request about the whole file or a selected file with no prior citations uses a fresh sample. A previous general conversation in Auto can continue on its own topic. Without a subject or file, AURA asks what to explain.
- An explanation uses one Ollama request with up to six excerpts and 2,400 characters of file text. An earlier topical question can help locate the relevant passage. Previous generated answers stay out of the evidence. The model has a 260-token output limit and a 60-second socket timeout. Large files are sampled, so ask about a named topic for more focused coverage.
- AURA checks the citation numbers and looks for shared content words between each paragraph and the cited passages. With one passage, it can restore a missing reference. These checks can miss incorrect reasoning or reject a valid paraphrase. If the response fails the checks or Ollama is unavailable, the chat explains what happened and displays the source material. Open a citation to check it yourself.
- The time beside AURA measures the original server processing through answer preparation. **Timing breakdown** also shows the browser wait on the current request. A retry can retrieve a previously committed turn quickly using the same request ID. A new question gets a new ID. Opening history keeps the original processing time.

To check the boundary, repeat the same follow-up with two different files. The cited passages should change with the selected file. Run `python -m unittest discover -s tests -p test_document_lessons.py` for isolated checks using simulated model responses. The browser walkthrough tests the typed question, reload, **Go deeper**, citation expansion and timing labels at both viewport widths.

## Contextual follow-ups

After a document answer or summary, use Explain simply or Shorten for a shorter rewrite. The latest assistant turn must have source references and match the current file selection. AURA resolves the citations again. For recognized section outlines it can shorten or simplify up to six source passages locally. For other short rewrites it sends Ollama up to four numbered quotations of 440 characters each and a short topic drawn from the original questions. It excludes generated answers from the evidence. The request allows 180 output tokens and a 35-second timeout. On model failure it displays excerpts. Missing references or a scope change prompt a clarification. New topic questions still go through normal retrieval.

Short personal statements recognized by the rule-based memory extractor, such as “I am learning Redis”, receive an immediate acknowledgement. Background processing still decides what gets stored. Check Memories to verify storage. Acknowledgement alone does not confirm that the worker ran.

In an earlier 15-request SQLite test per action with unique request IDs and simulated generation and queue dispatch, median API times were 4.60 ms for follow-ups and 3.88 ms for acknowledgements. Follow-ups made one generation call each and no memory submissions. Acknowledgements made zero generation calls and one queue submission each. Neither path called vector search. These figures exclude actual model and worker time. Chromium checks with simulated API responses covered both buttons at 1366 and 390 pixels, including after refresh.

## Practice from an answer

After a sourced document answer, summary or rewrite, choose **Quiz on this** or **Cards from this**. You can also type “Quiz me on that” or “Make flashcards from this”. AURA checks the latest answer's file selection and resolves its citations against the current user's available documents. It uses up to six of those passages, which may include details beyond the answer. It never turns generated prose into study material. If the sources are missing or unsuitable, it asks for more context. This path uses neither semantic search nor Ollama.

For broader practice, use **Quiz me** or **Flashcards**. “Can you quiz me?” and “Please make flash cards from my notes” also use sampled passages. A named topic like “Quiz me on TCP” still uses topic search. While a selected file is indexing, requests needing vector search return HTTP 409 without saving a turn. Retry when ready. General practice and summaries can begin once the file has text.

Short notes can produce one to five practice items. When three distinct distractors of the same answer type are unavailable in a section or passage, type the answer or choose **Reveal**. Matching ignores case, surrounding spaces and extra spaces around operators and parentheses. Reveal counts as a miss. **Retry missed** repeats only mistakes from the last round and preserves original question numbers. **Restart quiz** restores the full set. Explicit MCQ requests still require four choices. Broader requests may call Ollama when no usable items can be extracted.

Update the frontend and backend together. In a quiz item, an empty `options` array means typed input. Multiple-choice items retain four distinct options. The new goal features require the current migration.

## Resume and retry

- Send “Quiz me”, refresh the conversation and answer a question. Ask “Explain question 2” or “Show card 3” after a deck. These requests read the most recent matching activity within ten assistant turns, stopping at a change in file scope or legacy message. They show the saved explanation without model inference. Submitted quiz answers and checkmarks on saved plans persist after refresh. Sample checklists are temporary.
- New answers retain quiz options, flashcards, timings and passage references. History resolves references against currently available owned files. Older answers remain readable as text. A deleted or unavailable passage can be missing from history.
- Stop waiting cancels the browser request. The server may still finish. Retry reuses the same UUID and request body in the open desk. Repeated requests can compute concurrently but only one complete pair is saved. A changed request with a reused UUID returns 409. Clients omitting `request_id` do not get deduplication.
- A failed tool returning an HTTP error leaves the conversation and file selection unchanged in storage. A stale or inaccessible conversation ID returns 404.

## Conversation regression checks

Run `python -m unittest discover -s tests -p test_conversation_quality.py` to exercise the authenticated chat flow using synthetic study notes. The tests cover file selection, a final section spanning two passages, a simulated refusal, malformed equations, literal topic matching, saved name isolation and typed quiz scoring. They require no live model. The browser walkthrough also checks that a citation expands in place and can be closed again.

## Earlier verification at the practice milestone

384 tests passed on SQLite and disposable PostgreSQL. The migration was upgraded, downgraded one revision and reapplied. A ranked semantic search test checks that multiple matches require one SQL lookup including file and owner checks. Chromium checks at 1366 and 390 pixels used simulated API responses for stop, retry, reload and quiz interaction.

Chromium checks at 1366 and 390 pixels exercised the built frontend against the isolated FastAPI test client. They covered typed answers, reveal, multiple choice, retrying missed items, restarting, reloading, flashcards and an indexing conflict. Frontend lint has the same 15 warnings as the preceding revision.

On the 10 MiB synthetic fixture, “Quiz me on that” after a summary took a median of 9.25 ms on PostgreSQL and 6.23 ms on SQLite over ten requests per database. Neither the encoder nor the generation stub was called during those requests. These API measurements exclude uploads, indexing, summary preparation and browser time.

In an earlier synthetic benchmark, the 10 MiB PostgreSQL run took 2.85 seconds to index. Median summary, quiz, flashcards and plan times were 23.74, 26.53, 21.46 and 21.64 ms respectively. These ten-request samples omit live inference and browser round trips. The harness sends requests without retry IDs. Timings vary across hosts.

The isolated adaptive ranking evaluation used 15 synthetic questions, lexical vectors and stubbed generation. Mean recall at the requested depth across 14 positive cases was 0.643 for the baseline and 1.000 for adaptive ranking. Both correctly abstained on the single empty case. Dynamic allocation was disabled for that comparison. The separate allocation benchmark placed the target first in all 12 configurations up to 1,000 candidates. These results measure retrieval only. They do not establish model answer quality or production latency.

## Try this in a fresh session

1. Open Workspace and send “Create a study plan for me”. A new account gets a seven-day template. For a different duration try “Create a 3-day study plan for computer networks”. Schedules use a suggested 45 minutes per day and support 1–30 days.
2. Upload a PDF, DOCX, Markdown or text file inside the conversation. While text is ready and vectors are indexing, try Summarize. Expand the source passages. Use AI summary for a short synthesis. On timeout AURA shows the extracts.
3. Try Quiz me and Flashcards. For text with enough distinct English sentences these use concept questions or fill-in-the-blank practice. Short passages may require Ollama. Select a second file, send another message and refresh. Check the conversation ID stays the same.
4. Use All files to remove a file restriction. The last scope sent is saved on the conversation. A plan can use passages from the selected file. Without an explicit topic or selected file, it looks for an active first-person learning statement. The schedule is a template with practice prompts. It does not infer exam deadlines.
5. Try “I am learning Redis.” Wait for the worker to finish. Ask “What am I learning?” in another conversation. Verify the entry in Memories and check its access count. This checks storage across sessions.

## Repeat the measurements

Run from the project root with the backend virtual environment active and the usual development configuration. Install the extra test dependency once with `python -m pip install -r requirements-test.txt` for the FastAPI test client. The default uses isolated SQLite. Set AURA_TEST_DATABASE_URL only to a disposable PostgreSQL database with schema creation privileges to repeat the PostgreSQL run. Each run creates and removes its own schema.

```powershell
python -m unittest discover -s tests
python -m evaluation.evaluate_adaptive
python -m evaluation.evaluate_allocation
python -m evaluation.stress_study
python -m evaluation.stress_study --live
python -m evaluation.stress_study --models-only
npm --prefix frontend run build
```

The stress run generates repetitive networking text at 1 KiB, 1 MiB and 10 MiB and checks rejection one byte over the limit. It sends ten requests per action per size using the FastAPI test client. It uses synthetic vectors, embedded Qdrant, an inline worker and a stub model. The five fast actions check that no embedding or generation calls occur during each request. “Quiz me on that” also checks that all returned sources come from the preceding summary. The API check for “What am I learning?” asserts the stored Redis answer with no generation. The live flag additionally probes MiniLM startup and batch inference and two Ollama summaries. Use --models-only to run just these model probes. Encoder breakdown separates dependency import, cache miss if applicable, and model loading. Same-process reuse measures a second wrapper around the initialized encoder. A fresh process has its own cache in memory. Summary components show Ollama load, prompt and generation times when successful. It does not run 10 MiB through the live model. The first model load may download uncached weights.

## Earlier measurements at `a0f8619`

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
- Evaluate broader conversational follow-ups. Numbered practice references are supported, but general questions do not automatically pass prior turns to the model.
- Verify attachment retention expectations. Deleting a document cascades to conversations currently linked to that document. Detach and send a message first to keep a thread.
- A single solo worker can delay new memory jobs behind long indexing tasks. Test separate queues under sustained load. Server-side cancellation and deduplication of concurrent inference remain open.
