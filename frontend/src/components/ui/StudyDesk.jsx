import { InlinePlan } from "./GoalSessions";
import api from "../../api/client";
import { useState, useRef, useEffect } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import {
  ArrowUp,
  Paperclip,
  BookOpen,
  ListChecks,
  CalendarDays,
  Brain,
  Plus,
  X,
  Files,
  Orbit,
  Copy,
  Sparkles,
  Layers,
  LoaderCircle,
  Check,
} from "lucide-react";
import { getDocument, getDocuments, uploadDocument } from "../../api/documents";
import { getConversation } from "../../api/conversations";
import { retrievalDepth, sendChatMessage } from "../../api/chat";
import Practice from "./Practice";
import OrbitArt from "./OrbitArt";
import "./desk.css";

const startHere = [
  Sparkles,
  "Start here",
  "Where should I start with this document?",
];
const actions = [
  [BookOpen, "Summarize", "Summarize my documents."],
  [ListChecks, "Quiz me", "Quiz me"],
  [CalendarDays, "Study plan", "Create a study plan for me"],
  [Layers, "Flashcards", "Create flashcards from my documents."],
  [Brain, "Recall goals", "What are my goals?"],
  [Sparkles, "AI summary", "Write a detailed summary of my documents."],
];
const followUps = [
  ["Go deeper", "Go deeper and walk me through an example"],
  ["Explain simply", "Explain that more simply"],
  ["Shorten", "Make it shorter"],
  ["Quiz on this", "Quiz me on that"],
  ["Cards from this", "Make flashcards from this"],
];
// Only resolve numbers in a complete citation set. A deleted passage must
// never shift the remaining reference numbers onto different text.
function CitedAnswer({ text, sources }) {
  const [open, select] = useState(null);
  return (
    <div className="citedAnswer">
      {text.split(/\n+/).map((line, row) => {
        const bullet = line.startsWith("• ");
        const content = bullet ? line.slice(2) : line;
        const split = bullet ? content.indexOf(" — ") : -1;
        function withLinks(value) {
          return value.split(/(\[\d{1,3}\])/g).map((part, i) => {
            if (i % 2 === 0) return part;
            const number = Number(part.slice(1, -1));
            const source = sources[number - 1];
            if (!source) return part;
            const expanded = open?.row === row && open.number === number;
            return (
              <button
                key={i}
                type="button"
                className="sourceLink"
                aria-label={`Source ${number}, ${source.filename}, passage ${source.chunk_index + 1}`}
                aria-expanded={expanded}
                onClick={() =>
                  select(expanded ? null : { row, number, source })
                }
              >
                {part}
              </button>
            );
          });
        }
        return (
          <div key={row} className={bullet ? "studyPoint" : undefined}>
            {split > 0 ? (
              <>
                <strong>{withLinks(content.slice(0, split))}</strong>
                {withLinks(content.slice(split + 3))}
              </>
            ) : (
              withLinks(content)
            )}
            {open?.row === row && (
              <blockquote className="inlinePassage">
                <strong>
                  [{open.number}] {open.source.filename} · passage{" "}
                  {open.source.chunk_index + 1}
                </strong>
                {open.source.content}
              </blockquote>
            )}
          </div>
        );
      })}
    </div>
  );
}

function Answer({ message, question, onFollowUp, goal, onSave }) {
  const [copy, setCopy] = useState("Copy");
  const [done, setDone] = useState([]);
  const plan = message.content.includes("day study plan · ");
  const finalStep = message.steps?.at(-1);
  const general = finalStep?.tool === "general_chat";
  const missing =
    finalStep?.source_count > 0 &&
    finalStep.source_count !== message.sources?.length;
  const cited =
    !missing &&
    finalStep?.source_count > 0 &&
    ["summarize", "follow_up", "generate", "explain"].includes(finalStep.tool);
  async function save() {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopy("Copied");
    } catch {
      setCopy("Select text to copy");
    }
  }
  return (
    <article className="reply">
      <div className="byline">
        <Orbit size={20} /> AURA{" "}
        {general && <span className="answerOrigin">General knowledge</span>}
        {cited && <span className="answerOrigin">From your files</span>}
        {message.processing_ms != null && (
          <small title="Original server processing time, before saving the reply">
            {(message.processing_ms / 1000).toFixed(2)} s
          </small>
        )}
        <button onClick={save}>
          <Copy size={13} />
          {copy}
        </button>
      </div>
      {cited && ["outline", "extractive"].includes(finalStep.method) && (
        <small className="matchNotice">
          Built from your file text without calling Ollama.
        </small>
      )}
      {cited && finalStep?.method === "lesson" && (
        <small className="matchNotice">
          Ollama explained the selected passages. Open a citation to check the
          original.
        </small>
      )}
      {finalStep?.method === "general_after_search" && (
        <small className="matchNotice">
          I found no matching passage. This answer uses general knowledge.
        </small>
      )}
      {message.quiz?.length ? (
        <>
          <Practice
            questions={message.quiz}
            messageId={message.message_id}
            attempt={message.attempt}
            onReview={onFollowUp}
          />
          <small>
            Ask “Explain question {message.quiz.length > 1 ? 2 : 1}” to review
            an answer.
          </small>
        </>
      ) : message.flashcards?.length ? (
        <div className="deck">
          <p>
            Try answering before you reveal each card, or ask “Show card{" "}
            {message.flashcards.length > 1 ? 2 : 1}”.
          </p>
          {message.flashcards.map((card, i) => (
            <details key={i}>
              <summary>
                {i + 1}. {card.question}
              </summary>
              <p>{card.answer}</p>
            </details>
          ))}
        </div>
      ) : message.goal_id && plan && goal ? (
        <InlinePlan goal={goal} onSave={onSave} />
      ) : plan && !message.goal_id ? (
        <div className="schedule">
          {message.content.split("\n").map((line, i) =>
            line.startsWith("Day ") ? (
              <label key={i}>
                <input
                  type="checkbox"
                  checked={done.includes(i)}
                  onChange={() =>
                    setDone(
                      done.includes(i)
                        ? done.filter((n) => n !== i)
                        : [...done, i],
                    )
                  }
                />
                <span>{line}</span>
              </label>
            ) : (
              <p key={i}>{line}</p>
            ),
          )}
        </div>
      ) : cited ? (
        <CitedAnswer text={message.content} sources={message.sources} />
      ) : (
        <div className="proseAnswer">{message.content}</div>
      )}
      {message.goal_id ? (
        <Link className="goalLink" to={"/app/goals?goal=" + message.goal_id}>
          Open saved plan →
        </Link>
      ) : (
        plan && (
          <Link className="goalLink" to="/app/goals?goal=new">
            This is a sample. Set a goal to save progress →
          </Link>
        )
      )}
      {onFollowUp &&
        !missing &&
        !!message.sources?.length &&
        ["generate", "summarize", "follow_up", "explain"].includes(
          message.steps?.at(-1)?.tool,
        ) && (
          <div className="followUps">
            {followUps.map(([label, question]) => (
              <button key={label} onClick={() => onFollowUp(question, true)}>
                {label}
              </button>
            ))}
            {message.starter_topic && (
              <button
                onClick={() =>
                  onFollowUp(
                    `Explain ${message.starter_topic} from scratch with one simple example.`,
                    true,
                    "general",
                  )
                }
              >
                General chat · Learn about {message.starter_topic}
              </button>
            )}
          </div>
        )}
      {onFollowUp && general && (
        <div className="followUps">
          <button onClick={() => onFollowUp("Explain that more simply", true)}>
            Explain simply
          </button>
          <button onClick={() => onFollowUp("Give me an example", true)}>
            Give an example
          </button>
        </div>
      )}
      {onFollowUp &&
        ["no_match", "ambiguous_term"].includes(finalStep?.method) && (
          <div className="followUps">
            {question && finalStep?.method === "ambiguous_term" && (
              <button onClick={() => onFollowUp(question, true, "general")}>
                Ask in General chat
              </button>
            )}
            <button onClick={() => onFollowUp(startHere[2], true)}>
              Start with an overview
            </button>
          </div>
        )}
      {onFollowUp && question && finalStep?.tool === "mode_hint" && (
        <div className="followUps">
          <button onClick={() => onFollowUp(question, true, "auto")}>
            Ask in Auto
          </button>
        </div>
      )}
      {missing && (
        <small>
          Some passages are no longer available. Ask again to refresh the
          sources.
        </small>
      )}
      {!missing && !!message.sources?.length && (
        <details>
          <summary>
            {message.sources.length} source passage
            {message.sources.length === 1 ? "" : "s"}
          </summary>
          {message.sources.map((s, i) => (
            <blockquote key={i}>
              <strong>
                [{i + 1}] {s.filename} · passage {s.chunk_index + 1}
              </strong>
              {s.content}
            </blockquote>
          ))}
        </details>
      )}
      {!!message.steps?.length && (
        <details>
          <summary>Timing breakdown</summary>
          {message.processing_ms != null && (
            <p>Original server processing · {message.processing_ms} ms</p>
          )}
          {message.ms != null && (
            <p>Browser wait for this request · {Math.round(message.ms)} ms</p>
          )}
          {message.steps.map((step, i) => (
            <p key={i}>
              {step.tool.replaceAll("_", " ")} · {step.duration_ms} ms
              {step.method && (
                <small className="block">
                  {{
                    local: "Answered locally",
                    lesson: "Ollama · explanation from cited passages",
                    lesson_fallback:
                      "Showing source material after a failed explanation",
                    no_files: "No files available",
                    no_match: "No matching passage",
                    ambiguous_term: "Short term missing from this file",
                    general: "Ollama · general knowledge",
                    general_after_search: "Ollama · no matching passage",
                    literal: "Exact wording in the selected file",
                    outline: "From section headings and cited passages",
                    extractive: "Selected source passages",
                    source_fallback:
                      "AI rewrite unavailable · showing cited notes",
                    model_and_outline: "AI synthesis with source outline",
                    practice: "From cited passages",
                    extracts: "From original excerpts",
                    model: "Generated with Ollama",
                  }[step.method] ?? step.method.replaceAll("_", " ")}
                </small>
              )}
              {step.selected != null && (
                <small className="block">
                  {step.selected} memories selected
                  {step.budget != null &&
                    " · " +
                      step.chars +
                      " of " +
                      step.budget +
                      " context characters"}
                </small>
              )}
              {step.generation_ms != null && (
                <small className="block">
                  Model load {step.load_ms} ms · Prompt {step.prompt_ms} ms ·
                  Generation {step.generation_ms} ms
                </small>
              )}
            </p>
          ))}
        </details>
      )}
    </article>
  );
}
function Wait({ label, onStop }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setElapsed((n) => n + 1), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="deskWait">
      <LoaderCircle className="animate-spin" size={16} />
      {label} · {elapsed}s{" "}
      {onStop && <button onClick={onStop}>Stop waiting</button>}
      {elapsed >= 15 ? " · Still waiting for the server" : ""}
    </div>
  );
}

export default function StudyDesk({ first, onChange, children }) {
  const { documentId } = useParams(),
    [params, setParams] = useSearchParams(),
    go = useNavigate();
  const cid = Number(params.get("conversation")) || null;
  const current = useRef(null),
    picker = useRef(),
    stream = useRef(),
    inflight = useRef();
  const [messages, setMessages] = useState([]),
    [text, setText] = useState(""),
    [mode, setMode] = useState("auto"),
    [pendingRetry, setPendingRetry] = useState(null),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const [files, setFiles] = useState([]),
    [chosen, choose] = useState(Number(documentId) || null),
    [doc, setDoc] = useState(null),
    [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(!!cid),
    [failed, setFailed] = useState(false);
  useEffect(() => {
    if (cid === current.current) return;
    inflight.current?.abort();
    inflight.current = null;
    setBusy("");
    setPendingRetry(null);
    setMessages([]);
    setMode("auto");
    setText("");
    let live = true;
    if (!cid) {
      current.current = null;
      setFailed(false);
      setError("");
      choose(Number(documentId) || null);
      setLoading(false);
      return;
    }
    current.current = -1;
    setLoading(true);
    getConversation(cid)
      .then((c) => {
        if (live) {
          setFailed(false);
          setError("");
          setMessages(c.messages);
          setMode(c.messages.at(-1)?.mode ?? "auto");
          choose(c.document_id);
          current.current = c.id;
        }
      })
      .catch(() => {
        if (live) {
          setFailed(true);
          setError(
            "Couldn’t load this chat. Open a new conversation or retry from History.",
          );
        }
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
  }, [cid, documentId]);
  useEffect(() => {
    getDocuments()
      .then(setFiles)
      .catch(() => setError("Couldn’t load files. Refresh to try again."));
    return () => {
      inflight.current?.abort();
      inflight.current = null;
    };
  }, []);
  useEffect(() => {
    let live = true,
      timer;
    if (!chosen) return;
    async function poll() {
      try {
        const next = await getDocument(chosen);
        if (!live) return;
        setDoc(next);
        if (["pending", "processing"].includes(next.status))
          timer = setTimeout(poll, 1800);
        else setFiles((prev) => prev.map((f) => (f.id === next.id ? next : f)));
      } catch {
        if (live) setDoc({ id: chosen, status: "unavailable" });
      }
    }
    poll();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [chosen, retry]);
  useEffect(() => {
    const el = stream.current;
    if (!el?.lastElementChild) return;
    const last = el.lastElementChild;
    el.scrollTop +=
      last.getBoundingClientRect().top - el.getBoundingClientRect().top - 12;
  }, [messages]);
  const selected = chosen && doc?.id === chosen ? doc : null;
  const indexing = selected?.status === "processing" && selected.text_ready;
  const ready = !chosen || selected?.status === "completed" || indexing;
  const disabled = !!busy || loading || failed;
  const canAsk = ready || mode === "general";
  function changeMode(next) {
    setMode(next);
    setPendingRetry(null);
    setError("");
  }
  function select(id) {
    setError("");
    setPendingRetry(null);
    choose(id);
    setDoc(null);
    setRetry((r) => r + 1);
  }
  async function upload(file) {
    if (disabled || !file) return;
    if (file.size > 10485760 || !file.size) {
      setError("Choose a nonempty PDF, DOCX, TXT or MD file up to 10 MiB.");
      return;
    }
    setBusy("Uploading " + file.name);
    setError("");
    try {
      const record = await uploadDocument(file);
      setFiles((prev) => [record, ...prev.filter((f) => f.id !== record.id)]);
      select(record.id);
      if (mode === "general") changeMode("auto");
      onChange?.();
    } catch (e) {
      setError(
        String(e.response?.data?.detail || "Upload failed. Please try again."),
      );
    } finally {
      setBusy("");
    }
  }
  async function send(question, shortcut = false, nextMode = mode) {
    const q = question.trim();
    if (
      disabled ||
      inflight.current ||
      !q ||
      (!ready && nextMode !== "general")
    )
      return;
    if (mode !== nextMode) changeMode(nextMode);
    const attempt =
      pendingRetry?.question === q && pendingRetry.mode === nextMode
        ? pendingRetry
        : {
            question: q,
            mode: nextMode,
            requestId:
              crypto.randomUUID?.() ??
              Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
                b.toString(16).padStart(2, "0"),
              ).join(""),
            conversationId: cid,
            documentId: chosen,
            topK: retrievalDepth(),
            shortcut,
          };
    setPendingRetry(null);
    const c = new AbortController();
    inflight.current = c;
    setError("");
    setBusy(
      /plan/i.test(q)
        ? "Preparing plan"
        : /quiz/i.test(q)
          ? "Building quiz"
          : /summar/i.test(q)
            ? "Preparing summary"
            : "Preparing answer",
    );
    if (!shortcut) setText("");
    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: q,
        file: nextMode === "general" ? null : selected?.filename,
      },
    ]);
    const start = performance.now();
    try {
      const result = await sendChatMessage({
        ...attempt,
        signal: c.signal,
      });
      if (c.signal.aborted) return;
      current.current = result.conversation_id;
      if (!cid)
        setParams(
          { conversation: String(result.conversation_id) },
          { replace: true },
        );
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: result.answer,
          ...result,
          scope: chosen,
          ms: performance.now() - start,
        },
      ]);
      onChange?.();
    } catch (e) {
      if (inflight.current === c) {
        setPendingRetry(attempt);
        setMessages((prev) => prev.slice(0, -1));
        if (!shortcut) setText((draft) => draft || q);
        setError(
          c.signal.aborted
            ? "Stopped waiting. The server may still finish this answer."
            : typeof e.response?.data?.detail === "string"
              ? e.response.data.detail
              : "The request failed or timed out. Check the connection and retry.",
        );
      }
    } finally {
      if (inflight.current === c) {
        inflight.current = null;
        setBusy("");
      }
    }
  }
  const [goals, setGoals] = useState([]);
  const latestGoal = messages.findLast((m) => m.goal_id)?.message_id;
  useEffect(() => {
    if (!latestGoal || !cid) return;
    const c = new AbortController();
    api
      .get("/goals", {
        params: { conversation_id: cid },
        signal: c.signal,
        timeout: 12000,
      })
      .then(({ data }) => setGoals(data))
      .catch(() => {
        if (!c.signal.aborted) setGoals([]);
      });
    return () => c.abort();
  }, [latestGoal, cid]);
  const active = messages.length > 0 || loading || failed;
  return (
    <section
      className={"desk " + (active ? "working" : "welcome")}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        upload(e.dataTransfer.files[0]);
      }}
    >
      {active ? (
        <>
          <header>
            <h2>
              <Orbit size={19} /> Study desk
            </h2>
            <button
              disabled={disabled && !failed}
              onClick={() => go("/app/agent")}
            >
              <Plus size={15} /> New chat
            </button>
          </header>
          <div
            ref={stream}
            className="stream"
            role="log"
            aria-label="Conversation"
            tabIndex={0}
          >
            {loading && <Wait label="Opening chat" />}
            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="outgoing">
                  {m.file && <small>{m.file}</small>}
                  {m.content}
                </div>
              ) : (
                <Answer
                  key={"reply-" + (m.message_id ?? i)}
                  goal={goals.find((g) => g.id === m.goal_id)}
                  onSave={(updated) =>
                    setGoals((prev) =>
                      prev.map((g) => (g.id === updated.id ? updated : g)),
                    )
                  }
                  message={m}
                  question={messages[i - 1]?.content}
                  onFollowUp={
                    i === messages.length - 1 &&
                    !disabled &&
                    canAsk &&
                    (mode === m.mode ||
                      (m.mode === "auto" &&
                        mode !== "general" &&
                        m.steps?.at(-1)?.tool !== "general_chat")) &&
                    m.scope === chosen
                      ? send
                      : null
                  }
                />
              ),
            )}
          </div>
        </>
      ) : (
        <>
          <OrbitArt />
          {children || (
            <div className="deskTag">
              <Orbit size={16} /> Study desk
            </div>
          )}
          <h1>
            {first ? (
              <>
                Hello, <em>{first}.</em>
              </>
            ) : (
              <>
                Start with <em>a question.</em>
              </>
            )}
          </h1>
          <p>Ask anything, or choose a file and try Start here.</p>
        </>
      )}
      <div className="deskStatus" role="status">
        {busy && (
          <Wait
            label={busy}
            onStop={
              !busy.startsWith("Uploading ")
                ? () => inflight.current?.abort()
                : null
            }
          />
        )}
        {mode === "general" ? (
          <p className="modeHint">
            General chat skips files and saved memories. Switch to Auto to use
            them.
          </p>
        ) : (
          chosen && (
            <div className="attachment">
              <Files size={15} />
              <b>
                {selected?.filename ||
                  files.find((f) => f.id === chosen)?.filename ||
                  "Document"}
              </b>
              {selected?.status === "failed" ? (
                "Processing failed. Check the file and worker."
              ) : selected?.status === "unavailable" ? (
                <button onClick={() => select(chosen)}>Retry file</button>
              ) : indexing ? (
                "Text ready · indexing"
              ) : ready ? (
                <>
                  <Check size={14} />
                  Ready
                </>
              ) : selected?.status === "pending" ? (
                "Queued"
              ) : (
                "Reading…"
              )}
              <button
                disabled={disabled}
                aria-label="Detach file"
                onClick={() => select(null)}
              >
                <X size={15} />
              </button>
            </div>
          )
        )}
        {error && (
          <p role="alert">
            {error}{" "}
            {pendingRetry && (
              <button
                disabled={disabled || !canAsk}
                onClick={() =>
                  send(
                    pendingRetry.question,
                    pendingRetry.shortcut ||
                      text.trim() !== pendingRetry.question,
                  )
                }
              >
                Retry
              </button>
            )}
          </p>
        )}
      </div>
      <div className="composer">
        <textarea
          aria-label="Ask AURA"
          placeholder={
            mode === "general"
              ? "Ask anything or continue the conversation…"
              : mode === "study"
                ? "Ask using your files, memories or goals…"
                : chosen
                  ? "Ask about this file or a new topic…"
                  : "Ask anything, with or without a file…"
          }
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              send(text);
            }
          }}
        />
        <div>
          <input
            hidden
            type="file"
            ref={picker}
            accept=".pdf,.docx,.txt,.md"
            onChange={(e) => {
              upload(e.target.files[0]);
              e.target.value = "";
            }}
          />
          <button disabled={disabled} onClick={() => picker.current.click()}>
            <Paperclip size={16} /> Upload
          </button>
          <select
            className="chatMode"
            aria-label="Chat mode"
            value={mode}
            disabled={disabled}
            onChange={(e) => changeMode(e.target.value)}
          >
            <option value="auto">Auto</option>
            <option value="general">General chat</option>
            <option value="study">Study only</option>
          </select>
          {mode !== "general" && (
            <select
              disabled={disabled}
              aria-label="Document scope"
              value={chosen || ""}
              onChange={(e) => select(Number(e.target.value) || null)}
            >
              <option value="">All files</option>
              {files.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.filename}
                </option>
              ))}
            </select>
          )}
          <button
            className="send"
            aria-label="Send question"
            disabled={disabled || !text.trim() || !canAsk}
            onClick={() => send(text)}
          >
            <ArrowUp size={18} />
          </button>
        </div>
      </div>
      {mode !== "general" && (
        <div className="suggest">
          {(chosen ? [startHere, ...actions] : actions).map(
            ([Icon, label, q]) => (
              <button
                disabled={disabled || !ready}
                key={label}
                onClick={() => send(q, true)}
              >
                <Icon size={15} />
                {label}
              </button>
            ),
          )}
        </div>
      )}
    </section>
  );
}
