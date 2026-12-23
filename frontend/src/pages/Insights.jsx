import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Brain,
  Timer,
  RotateCw,
  FlaskConical,
  CheckCheck,
} from "lucide-react";
import PageShell from "../components/ui/PageShell";
import api from "../api/client";
import results from "./recall-sample.json";
import "../components/ui/goals.css";
import "./insights.css";

function Metric({ label, value, caption }) {
  return (
    <article className="goalPanel">
      <p>{label}</p>
      <strong>{value}</strong>
      <small>{caption}</small>
    </article>
  );
}
function Line({ label, value, total }) {
  return (
    <div className="insightLine">
      <div className="goalRow">
        <span>{label}</span>
        <b>{value}%</b>
      </div>
      <progress aria-label={label} value={value} max={total} />
    </div>
  );
}
function Research() {
  return (
    <section className="goalPanel">
      <h2>
        <FlaskConical size={21} /> Retrieval benchmark
      </h2>
      <p>
        This fixed sample compares two ranking methods on the same synthetic
        student profile. Each of {results.cases} prompts has a known set of
        relevant memories. One prompt checks that an empty result stays empty.
      </p>
      <div className="insightSplit">
        <div>
          <h3>Average recall at the requested depth</h3>
          <Line label="Baseline" value={results.baseline} total={100} />
          <Line label="Adaptive ranking" value={results.adaptive} total={100} />
          <p>
            Recall measures how many of the expected memories appeared in the
            results. The average excludes the empty case.
          </p>
        </div>
        <div>
          <h3>Paired questions</h3>
          <dl>
            <dt>Improved</dt>
            <dd>{results.wins}</dd>
            <dt>Unchanged</dt>
            <dd>{results.ties}</dd>
            <dt>Worse</dt>
            <dd>{results.losses}</dd>
            <dt>Two-sided sign test</dt>
            <dd>p = {results.sign_test_p}</dd>
          </dl>
        </div>
      </div>
      <p>
        These are offline results from synthetic text with lexical vectors. The
        small sample cannot establish a general improvement or measure the
        quality of generated answers. No account data was used.
      </p>
      <details>
        <summary>Reproduce this comparison</summary>
        <p>
          From the repository root with test dependencies installed, run{" "}
          <code>python -m evaluation.study_benchmark --quick</code>. See the
          paired recall section for per-policy averages.
        </p>
      </details>
    </section>
  );
}

function Personal({ data }) {
  const {
    allocation: a,
    memories,
    practice,
    sessions,
    tools,
    goals,
    summaries,
  } = data;
  const [selected, setSelected] = useState(null);
  const max = Math.max(...a.daily.map((d) => d.count), 1);
  const selectedDay =
    a.daily.find((d) => d.date === selected) ?? a.daily.at(-1);
  return (
    <>
      <div className="insightCards">
        <Metric label="Questions" value={a.messages} caption="Last 30 days" />
        <Metric
          label="Sessions done"
          value={sessions.done + " / " + sessions.planned}
          caption={(goals.active ?? 0) + " active goals"}
        />
        <Metric
          label="Quiz answers"
          value={
            practice.answered
              ? Math.round((100 * practice.correct) / practice.answered) + "%"
              : "—"
          }
          caption={
            practice.answered
              ? practice.correct + " of " + practice.answered + " correct"
              : "No answers recorded"
          }
        />
        <Metric
          label="Active memories"
          value={a.active}
          caption={(memories.CONFLICTED ?? 0) + " awaiting review"}
        />
      </div>
      <section className="goalPanel">
        <div className="goalRow">
          <h2>
            <Activity size={20} /> Study activity
          </h2>
          <p aria-live="polite">
            {selectedDay.date} · {selectedDay.count} questions
          </p>
        </div>
        <div
          className="insightChart"
          role="group"
          aria-label="Questions by day in UTC"
        >
          {a.daily.map((d) => (
            <button
              key={d.date}
              aria-label={d.date + ", " + d.count + " questions"}
              aria-pressed={d.date === selectedDay.date}
              onFocus={() => setSelected(d.date)}
              onClick={() => setSelected(d.date)}
              onMouseEnter={() => setSelected(d.date)}
            >
              <span
                style={{ height: Math.max(3, (100 * d.count) / max) + "%" }}
              />
              <small>{d.date.slice(-2)}</small>
            </button>
          ))}
        </div>
        <div className="goalRow">
          <p>Last 14 days · UTC</p>
          <Link to="/app/goals">Manage goals →</Link>
        </div>
      </section>
      <div className="insightSplit">
        <section className="goalPanel">
          <h2>
            <Brain size={21} /> Memory history
          </h2>
          <dl>
            {[
              ["ACTIVE", "Active"],
              ["CONFLICTED", "Needs review"],
              ["SUPERSEDED", "Replaced"],
              ["ARCHIVED", "Archived"],
            ].map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{memories[key] ?? 0}</dd>
              </div>
            ))}
            <dt>Active summaries</dt>
            <dd>{summaries.ACTIVE ?? 0}</dd>
          </dl>
          <Link to="/app/memories">Review memories →</Link>
        </section>
        <section className="goalPanel">
          <h2>
            <CheckCheck size={21} /> Recall settings
          </h2>
          <p>
            {data.ranked
              ? "Adaptive ranking is on."
              : "Adaptive ranking is off."}{" "}
            {data.dynamic
              ? "These limits adjust to your activity and the question you ask."
              : "Dynamic allocation is off."}
          </p>
          {data.dynamic && (
            <dl>
              <dt>Candidate limit</dt>
              <dd>{a.capacity}</dd>
              <dt>Default depth cap</dt>
              <dd>{a.depth}</dd>
              <dt>Context characters</dt>
              <dd>{a.context_chars}</dd>
              <dt>Review after</dt>
              <dd>{a.review_days} days</dd>
            </dl>
          )}
          <Link to="/app/settings">Open settings →</Link>
        </section>
      </div>
      <section className="goalPanel">
        <h2>
          <Timer size={20} /> Tool performance
        </h2>
        {Object.keys(tools).length ? (
          <table>
            <thead>
              <tr>
                <th>Tool</th>
                <th>Calls</th>
                <th>Median</th>
                <th>95th %</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(tools).map(([name, t]) => (
                <tr key={name}>
                  <th scope="row">{name.replaceAll("_", " ")}</th>
                  <td>{t.calls}</td>
                  <td>{t.median_ms} ms</td>
                  <td>{t.p95_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>
            Ask a question in the Study desk to see how long each tool took.
          </p>
        )}
        <p>
          Tool times exclude network and browser delays. Quiz accuracy includes
          retries and reveals. Both use your {data.turns} most recent replies,
          up to {data.limit}. Sessions cover up to {data.limit} recently updated
          plans, excluding archived goals.
        </p>
      </section>
    </>
  );
}
export default function Insights() {
  const [data, setData] = useState(null),
    [error, fail] = useState(false),
    [tick, refresh] = useState(0),
    [sample, show] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    api
      .get("/insights", { signal: c.signal, timeout: 15000 })
      .then(({ data }) => {
        if (!c.signal.aborted) setData(data);
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, [tick]);
  function reload() {
    setData(null);
    fail(false);
    refresh(tick + 1);
  }
  return (
    <PageShell>
      <div className="goalsPage insights">
        <header className="goalRow">
          <h1>Insights</h1>
          <div className="goalActions">
            <button aria-pressed={!sample} onClick={() => show(false)}>
              My activity
            </button>
            <button aria-pressed={sample} onClick={() => show(true)}>
              Benchmark
            </button>
            {!sample && (
              <button aria-label="Refresh insights" onClick={reload}>
                <RotateCw size={17} />
              </button>
            )}
          </div>
        </header>
        {sample ? (
          <Research />
        ) : error ? (
          <button onClick={reload}>Couldn’t load insights. Retry</button>
        ) : !data ? (
          <p role="status">Loading insights…</p>
        ) : (
          <Personal data={data} />
        )}
      </div>
    </PageShell>
  );
}
