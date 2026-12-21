import StudyDesk from "../components/ui/StudyDesk";
import { useCallback, useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  Brain,
  Files,
  MessagesSquare,
  RotateCw,
  Activity,
  SlidersHorizontal,
  ArrowRight,
  Layers,
} from "lucide-react";
import PageShell from "../components/ui/PageShell";
import { thread } from "../components/layout/navigation";
import { useAuth } from "../context/AuthContext";
import { retrievalDepth } from "../api/chat";
import api from "../api/client";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null),
    [offline, setOffline] = useState(false),
    [stamp, setStamp] = useState(null);
  const [tab, setTab] = useState("recent"),
    [days, setDays] = useState(7),
    [detail, setDetail] = useState(false);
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
        <StudyDesk first={first} onChange={refresh}>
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
        </StudyDesk>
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
