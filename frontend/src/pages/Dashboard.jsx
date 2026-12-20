import Practice from "../components/ui/Practice";
import { useCallback, useEffect, useState, useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowUp,
  ArrowUpRight,
  Paperclip,
  Brain,
  Files,
  MessagesSquare,
  LoaderCircle,
  RotateCw,
  Activity,
  SlidersHorizontal,
  ArrowRight,
  Layers,
  BookOpen,
  CopyCheck,
} from "lucide-react";
import PageShell from "../components/ui/PageShell";
import OrbitArt from "../components/ui/OrbitArt";
import { thread } from "../components/layout/navigation";
import { useAuth } from "../context/AuthContext";
import { runAgent } from "../api/agent";
import { retrievalDepth } from "../api/chat";
import { uploadDocument } from "../api/documents";
import api from "../api/client";

export default function Dashboard() {
  const { user } = useAuth(),
    go = useNavigate(),
    file = useRef(),
    prompt = useRef();
  const [data, setData] = useState(null),
    [offline, setOffline] = useState(false),
    [stamp, setStamp] = useState(null);
  const [tab, setTab] = useState("recent"),
    [days, setDays] = useState(7),
    [detail, setDetail] = useState(false);
  const [question, setQuestion] = useState(""),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const [quiz, setQuiz] = useState(null);
  const request = useRef();
  const refresh = useCallback(async () => {
    if (document.hidden) return;
    request.current?.abort();
    const c = new AbortController();
    request.current = c;
    try {
      const r = await api.get("/memories/workspace", {
        signal: c.signal,
        timeout: 9500,
      });
      if (!c.signal.aborted) {
        setData(r.data);
        setOffline(false);
        setStamp(new Date());
      }
    } catch {
      if (!c.signal.aborted) setOffline(true);
    }
  }, []);
  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 10000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      request.current?.abort();
      clearInterval(id);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [refresh]);
  async function ask() {
    if (busy || !question.trim()) return;
    setBusy(/quiz|test me|mcq/i.test(question) ? "Building quiz" : "Thinking");
    setError("");
    try {
      const result = await runAgent({ question: question.trim() });
      if (result.quiz?.length) {
        setQuiz(result.quiz);
        setQuestion("");
        void refresh();
        requestAnimationFrame(() => document.querySelector(".quizBoard")?.scrollIntoView({block:"nearest"}));
        return;
      }
      go("/app/agent?conversation=" + result.conversation_id);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Couldn’t get a response. Check the API and Ollama, then retry.",
      );
    } finally {
      setBusy("");
    }
  }
  async function upload(e) {
    const selected = e.target.files[0];
    if (!selected) return;
    e.target.value = "";
    setError("");
    setBusy("Uploading");
    try {
      await uploadDocument(selected);
      setTab("files");
      await refresh();
    } catch {
      setError(
        "Upload failed. Choose a PDF, DOCX, TXT or Markdown file under 10 MB.",
      );
    } finally {
      setBusy("");
    }
  }
  const name = user.email.split(/[.@_+-]/)[0].replace(/\d+$/, "");
  const first =
    name && name.length <= 16 && !/\d/.test(name)
      ? name[0].toUpperCase() + name.slice(1)
      : "there";
  const series = data?.daily.slice(-days) || [],
    max = Math.max(1, ...series.map((d) => d.count));
  const files = tab === "files",
    rows = data?.[tab] || [];
  const depth = data?.adaptive
    ? Math.min(retrievalDepth(), data.depth)
    : retrievalDepth();
  return (
    <PageShell>
      <div className="studio">
        <section className="welcome">
          <OrbitArt />
          <div className="sync">
            <i className={offline || !stamp ? "waiting" : ""} />
            {offline
              ? "Reconnecting"
              : stamp
                ? "Updated " + stamp.toLocaleTimeString()
                : "Connecting"}
            <button onClick={refresh} aria-label="Refresh workspace">
              <RotateCw size={13} />
            </button>
          </div>
          <h1>
            Hello, <em>{first}.</em>
          </h1>
          <p>What would you like to explore?</p>
          <div className="composer">
            <textarea
              ref={prompt}
              aria-label="Ask AURA"
              placeholder="Ask about your files, memories or goals…"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  ask();
                }
              }}
            />
            <div>
              <input
                hidden
                type="file"
                ref={file}
                onChange={upload}
                accept=".pdf,.docx,.txt,.md"
              />
              <button disabled={!!busy} onClick={() => file.current.click()}>
                <Paperclip size={16} />
                Upload file
              </button>
              <span role="status">{busy && busy + "…"}</span>
              <button
                className="send"
                aria-label="Send question"
                onClick={ask}
                disabled={!!busy || !question.trim()}
              >
                {busy ? (
                  <LoaderCircle className="animate-spin" />
                ) : (
                  <ArrowUp size={19} />
                )}
              </button>
            </div>
          </div>
          {error && <p role="alert">{error}</p>}
          <div className="suggest">
            {[
              [BookOpen, "Summarize", "Summarize my documents."],
              [CopyCheck, "Quiz me", "Quiz me on my uploaded documents."],
              [Brain, "Recall goals", "What are my goals?"],
            ].map(([Icon, label, text]) => (
              <button
                key={label}
                onClick={() => {
                  setQuestion(text);
                  prompt.current.focus();
                }}
              >
                <Icon size={15} />
                {label}
              </button>
            ))}
          </div>
        </section>
        {quiz && (
          <section className="quizBoard">
            <button onClick={() => setQuiz(null)}>Close practice</button>
            <Practice key={JSON.stringify(quiz)} questions={quiz} />
          </section>
        )}
        <div className="numbers">
          {[
            [Files, "Documents", "documents", "/app/documents"],
            [Brain, "Active memories", "active", "/app/memories"],
            [MessagesSquare, "Conversations", "conversations", "/app/history"],
          ].map(([Icon, title, key, to]) => (
            <Link key={key} to={to}>
              <Icon size={19} />
              <div>
                <b>{data?.[key] ?? "—"}</b>
                {title}
              </div>
              <ArrowUpRight size={16} />
            </Link>
          ))}
        </div>
        <div className="boards">
          <section>
            <header>
              <h2>Continue working</h2>
              <Link to={files ? "/app/documents" : "/app/history"}>
                View all <ArrowRight size={14} />
              </Link>
            </header>
            <div className="switch">
              {["recent", "files"].map((t) => (
                <button
                  key={t}
                  aria-pressed={tab === t}
                  onClick={() => setTab(t)}
                >
                  {t === "recent" ? "Chats" : "Files"}
                </button>
              ))}
            </div>
            {rows.slice(0, 4).map((c) => (
              <Link
                className="record"
                key={c.id}
                to={files ? "/app/documents/" + c.id : thread(c)}
              >
                {files ? <Files size={16} /> : <MessagesSquare size={16} />}
                <span className="truncate">{c.title || "Untitled chat"}</span>
                <small>{c.status}</small>
                <ArrowUpRight size={14} />
              </Link>
            ))}
            {!rows.length && (
              <div className="zero">
                <Layers />
                <p>
                  {!data
                    ? "Waiting for data"
                    : files
                      ? "No files yet"
                      : "Your recent chats will appear here"}
                </p>
                <Link to={files ? "/app/documents" : "/app/agent"}>
                  {files ? "Open documents" : "Start a conversation"} →
                </Link>
              </div>
            )}
          </section>
          <section>
            <header>
              <h2>
                <Activity size={18} /> Activity
              </h2>
              <button onClick={() => setDays(days === 7 ? 14 : 7)}>
                {days} days ⇄
              </button>
            </header>
            <p>
              {data ? series.reduce((a, d) => a + d.count, 0) : "—"} messages
              sent · UTC
            </p>
            <div className="plot">
              {series.map((d) => (
                <div
                  key={d.date}
                  tabIndex={0}
                  aria-label={d.date + " · " + d.count + " messages"}
                >
                  <span>{d.count}</span>
                  <i style={{ height: Math.max(3, (60 * d.count) / max) }} />
                  <small>{Number(d.date.slice(-2))}</small>
                </div>
              ))}
            </div>
            <button
              className="policy"
              aria-expanded={detail}
              onClick={() => setDetail(!detail)}
            >
              <SlidersHorizontal size={16} />
              {data?.adaptive ? "Adaptive recall" : "Recall settings"}
              <span>
                Top {depth} {detail ? "−" : "+"}
              </span>
            </button>
            {detail && data && (
              <div className="details">
                {data.adaptive && (
                  <>
                    <p>
                      30-day messages <b>{data.messages}</b>
                    </p>
                    <p>
                      Working set <b>{data.capacity} sources</b>
                    </p>
                    <p>
                      Context limit <b>{data.context_chars} chars</b>
                    </p>
                    <p>
                      Review after <b>{data.review_days} days</b>
                    </p>
                  </>
                )}
                <p>
                  Combined summaries <b>{data.summaries}</b>
                </p>
                <Link to="/app/settings">Adjust depth →</Link>
              </div>
            )}
          </section>
        </div>
      </div>
    </PageShell>
  );
}
