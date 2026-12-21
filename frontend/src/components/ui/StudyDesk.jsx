import { useState, useRef, useEffect } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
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
import { sendChatMessage } from "../../api/chat";
import Practice from "./Practice";
import OrbitArt from "./OrbitArt";
import "./desk.css";

const actions = [
  [BookOpen, "Summarize", "Summarize my documents."],
  [ListChecks, "Quiz me", "Quiz me"],
  [CalendarDays, "Study plan", "Create a study plan for me"],
  [Layers, "Flashcards", "Create flashcards from my documents."],
  [Brain, "Recall goals", "What are my goals?"],
  [Sparkles, "AI summary", "Write a detailed summary of my documents."],
];
function Answer({ message }) {
  const [copy, setCopy] = useState("Copy");
  const [done, setDone] = useState([]);
  const plan = message.content.includes("day study plan · ");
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
        {message.ms != null && (
          <small>{(message.ms / 1000).toFixed(2)} s</small>
        )}
        <button onClick={save}>
          <Copy size={13} />
          {copy}
        </button>
      </div>
      {message.quiz?.length ? (
        <Practice questions={message.quiz} />
      ) : message.flashcards?.length ? (
        <div className="deck">
          <p>Try answering before you reveal each card.</p>
          {message.flashcards.map((card, i) => (
            <details key={i}>
              <summary>
                {i + 1}. {card.question}
              </summary>
              <p>{card.answer}</p>
            </details>
          ))}
        </div>
      ) : plan ? (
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
      ) : (
        <div className="proseAnswer">{message.content}</div>
      )}
      {!!message.sources?.length && (
        <details>
          <summary>{message.sources.length} source passages</summary>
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
          {message.steps.map((step, i) => (
            <p key={i}>
              {step.tool.replaceAll("_", " ")} · {step.duration_ms} ms
            </p>
          ))}
        </details>
      )}
    </article>
  );
}
function Wait({ label }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setElapsed((n) => n + 1), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="deskWait">
      <LoaderCircle className="animate-spin" size={16} />
      {label} · {elapsed}s{" "}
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
    let live = true;
    if (!cid) {
      current.current = null;
      setFailed(false);
      setError("");
      setText("");
      setMessages([]);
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
    return () => inflight.current?.abort();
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
  function select(id) {
    setError("");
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
      onChange?.();
    } catch (e) {
      setError(
        String(e.response?.data?.detail || "Upload failed. Please try again."),
      );
    } finally {
      setBusy("");
    }
  }
  async function send(question, shortcut = false) {
    const q = question.trim();
    if (disabled || !q || !ready) return;
    if (
      indexing &&
      !/^(summari[sz]e(?: my documents)?\.?|summary|create flashcards from my documents\.?|quiz me|create a study plan for me|write a detailed summary of my documents\.?)$/i.test(
        q,
      )
    ) {
      setError(
        "Search is indexing. Use Summarize or Quiz me now, or wait to ask a custom question.",
      );
      return;
    }
    const c = new AbortController();
    inflight.current = c;
    setError("");
    setBusy(
      /quiz/i.test(q)
        ? "Building quiz"
        : /summar/i.test(q)
          ? "Preparing summary"
          : "Preparing answer",
    );
    if (!shortcut) setText("");
    setMessages((prev) => [
      ...prev,
      { role: "user", content: q, file: selected?.filename },
    ]);
    const start = performance.now();
    try {
      const result = await sendChatMessage({
        question: q,
        conversationId: cid,
        documentId: chosen,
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
          ms: performance.now() - start,
        },
      ]);
      onChange?.();
    } catch (e) {
      if (!c.signal.aborted) {
        setMessages((prev) => prev.slice(0, -1));
        if (!shortcut) setText(q);
        setError(
          typeof e.response?.data?.detail === "string"
            ? e.response.data.detail
            : "The request failed or timed out. Check the connection and retry.",
        );
      }
    } finally {
      inflight.current = null;
      setBusy("");
    }
  }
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
                <Answer key={i} message={m} />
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
          <p>Drop a file here or pick one from your library.</p>
        </>
      )}
      <div className="deskStatus" role="status">
        {busy && <Wait label={busy} />}
        {chosen && (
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
        )}
        {error && <p role="alert">{error}</p>}
      </div>
      <div className="composer">
        <textarea
          aria-label="Ask AURA"
          placeholder={
            chosen
              ? "Ask about this file…"
              : "Ask about your files, memories or goals…"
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
          <button
            className="send"
            aria-label="Send question"
            disabled={disabled || !text.trim() || !ready}
            onClick={() => send(text)}
          >
            <ArrowUp size={18} />
          </button>
        </div>
      </div>
      <div className="suggest">
        {actions.map(([Icon, label, q]) => (
          <button
            disabled={
              disabled || !ready || (indexing && label === "Recall goals")
            }
            key={label}
            onClick={() => send(q, true)}
          >
            <Icon size={15} />
            {label}
          </button>
        ))}
      </div>
    </section>
  );
}
