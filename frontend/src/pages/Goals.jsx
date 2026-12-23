import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  Target,
  Plus,
  CalendarDays,
  CheckCircle2,
} from "lucide-react";
import PageShell from "../components/ui/PageShell";
import { GoalSessions } from "../components/ui/GoalSessions";
import {
  goalDate,
  goalError,
  useGoalChanges,
} from "../components/ui/goalState";
import api from "../api/client";

function Budget({ goal }) {
  return (
    <>
      <label>
        Daily minutes
        <input
          name="minutes"
          type="number"
          min="10"
          max="720"
          required
          defaultValue={goal?.minutes ?? 45}
        />
      </label>
      <label>
        Deadline{!goal && " (optional)"}
        <input
          name="deadline"
          type="date"
          min={goal?.today}
          required={!!goal}
          defaultValue={goal?.deadline}
        />
      </label>
      <label>
        Target out of 100
        <input
          name="target"
          type="number"
          min="0"
          max="100"
          placeholder="Optional"
          defaultValue={goal?.target ?? ""}
        />
      </label>
    </>
  );
}
function budget(data) {
  return {
    minutes: Number(data.get("minutes")),
    deadline: data.get("deadline") || null,
    ...(data.get("target") ? { target: Number(data.get("target")) } : {}),
  };
}
function Create({ save, cancel }) {
  const [saving, busy] = useState(false),
    [error, fail] = useState("");
  async function submit(e) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const topics = data
      .get("topics")
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    busy(true);
    try {
      const response = await api.post(
        "/goals",
        {
          ...budget(data),
          title: data.get("title"),
          days: Number(data.get("days")),
          topics,
        },
        { timeout: 12000 },
      );
      save(response.data);
    } catch (err) {
      fail(goalError(err));
    } finally {
      busy(false);
    }
  }
  return (
    <section className="goalPanel">
      <h2>
        <Target size={21} /> What are you working toward?
      </h2>
      <form onSubmit={submit}>
        <label>
          Goal name
          <input
            name="title"
            placeholder="GATE 2027"
            maxLength="180"
            required
          />
        </label>
        <label>
          Topics, separated by commas
          <input name="topics" placeholder="Networks, Operating systems, TOC" />
        </label>
        <p>
          Each topic gets at least one session. Extra sessions are for practice
          and review. Leave the deadline blank to start today with one study day
          per session.
        </p>
        <div className="goalFields">
          <label>
            Sessions
            <input
              type="number"
              min="1"
              max="30"
              name="days"
              defaultValue="7"
              required
            />
          </label>
          <Budget />
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="goalActions">
          <button className="primary" disabled={saving}>
            Create plan <ArrowRight size={16} />
          </button>
          {cancel && (
            <button type="button" onClick={cancel} disabled={saving}>
              Cancel
            </button>
          )}
        </div>
      </form>
    </section>
  );
}
function Detail({ goal, save }) {
  const { change, saving, error } = useGoalChanges(goal, save);
  const active = goal.status === "active",
    count = goal.sessions.filter((s) => s.done).length;
  const next = goal.sessions.find((s) => !s.done);
  const [edit, setEdit] = useState(null);
  function toggle(mode) {
    setEdit(edit === mode ? null : mode);
  }
  async function submit(e) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    if (
      await change(
        edit,
        edit === "score"
          ? {
              score: Number(data.get("score")),
              weak: data.get("weak").trim() || null,
            }
          : budget(data),
      )
    )
      setEdit(null);
  }
  return (
    <section className="goalPanel">
      <div className="goalRow">
        <h2>{goal.title}</h2>
        <span className="goalBadge">{goal.status}</span>
      </div>
      <p>
        Due {goalDate(goal.deadline, goal.today)} · {goal.minutes} min per day
        {goal.target != null && " · Target " + goal.target + "/100"}
        {goal.score != null && " · Latest score " + goal.score + "/100"}
      </p>
      <progress
        aria-label="Sessions completed"
        value={count}
        max={goal.sessions.length}
      />
      <div className="goalRow">
        <b>
          {count} of {goal.sessions.length} sessions complete
        </b>
        <span>{Math.round((100 * count) / goal.sessions.length)}%</span>
      </div>
      {active && next && (
        <div className="nextGoal">
          <CalendarDays size={18} />
          <span>
            {next.date < goal.today
              ? "Overdue"
              : goalDate(next.date, goal.today)}{" "}
            · <b>{next.topic}</b> · {next.minutes} min
          </span>
        </div>
      )}
      {goal.status === "complete" && (
        <div className="nextGoal">
          <CheckCircle2 size={20} />
          All sessions complete. Great work!
        </div>
      )}
      <div className="goalActions">
        {active && (
          <>
            <button
              onClick={() => toggle("revise")}
              aria-expanded={edit === "revise"}
            >
              Reschedule
            </button>
            <button
              onClick={() => toggle("score")}
              aria-expanded={edit === "score"}
            >
              Log score
            </button>
            <button disabled={saving} onClick={() => change("pause")}>
              Pause
            </button>
          </>
        )}
        {["paused", "archived"].includes(goal.status) && (
          <button
            className="primary"
            disabled={saving}
            onClick={() => change("resume")}
          >
            Resume
          </button>
        )}
        {goal.status !== "archived" && (
          <button disabled={saving} onClick={() => change("archive")}>
            Archive
          </button>
        )}
      </div>
      {active && edit && (
        <form key={edit} onSubmit={submit}>
          <p>
            {edit === "revise"
              ? "Redistribute unfinished sessions from today. Completed work stays in place."
              : "Add a weak topic to move it to the next available session."}
          </p>
          <div className="goalFields">
            {edit === "revise" ? (
              <Budget goal={goal} />
            ) : (
              <>
                <label>
                  Score out of 100
                  <input
                    name="score"
                    type="number"
                    min="0"
                    max="100"
                    required
                  />
                </label>
                <label>
                  Weak topic
                  <input name="weak" maxLength="100" placeholder="Optional" />
                </label>
              </>
            )}
          </div>
          <div className="goalActions">
            <button className="primary" disabled={saving}>
              {edit === "revise" ? "Update schedule" : "Save score"}
            </button>
            <button type="button" onClick={() => setEdit(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}
      <p role="status">{saving ? "Saving…" : goal.events.at(-1)?.text}</p>
      {error && <p role="alert">{error}</p>}
      <GoalSessions goal={goal} change={change} saving={saving} />
      <details>
        <summary>Activity history</summary>
        {[...goal.events].reverse().map((e, i) => (
          <p key={i}>
            {goalDate(e.date, goal.today)} · {e.text}
          </p>
        ))}
      </details>
      <Link to="/app/agent">Open Study desk →</Link>
    </section>
  );
}
export default function Goals() {
  const [goals, setGoals] = useState(null),
    [error, fail] = useState(false),
    [load, reload] = useState(0);
  const [params, setParams] = useSearchParams();
  const id = params.get("goal");
  useEffect(() => {
    const c = new AbortController();
    api
      .get("/goals", { signal: c.signal, timeout: 12000 })
      .then(({ data }) => {
        setGoals(data);
        fail(false);
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, [load]);
  const selected =
    goals?.find((g) => String(g.id) === id) ??
    goals?.find((g) => g.status === "active") ??
    goals?.[0];
  const creating = id === "new" || !selected;
  function save(updated) {
    setGoals((list) => list.map((g) => (g.id === updated.id ? updated : g)));
  }
  return (
    <PageShell>
      <div className="goalsPage">
        <header className="goalRow">
          <div>
            <h1>Study goals</h1>
            <p>Plan your week, track progress and adjust as you go.</p>
          </div>
          {!creating && (
            <button
              className="primary"
              onClick={() => setParams({ goal: "new" })}
            >
              <Plus size={16} /> New goal
            </button>
          )}
        </header>
        {error ? (
          <button onClick={() => reload(load + 1)}>
            Couldn’t load plans. Retry
          </button>
        ) : !goals ? (
          <p role="status">Loading plans…</p>
        ) : (
          <div className={goals.length ? "goalGrid" : ""}>
            {goals.length > 0 && (
              <nav aria-label="Your plans">
                {goals.map((g) => (
                  <button
                    key={g.id}
                    aria-pressed={!creating && g.id === selected.id}
                    onClick={() => setParams({ goal: String(g.id) })}
                  >
                    <strong>{g.title}</strong>
                    <small>
                      {g.status} · {g.sessions.filter((s) => s.done).length}/
                      {g.sessions.length} done
                    </small>
                  </button>
                ))}
              </nav>
            )}
            {creating ? (
              <Create
                cancel={goals.length ? () => setParams({}) : null}
                save={(goal) => {
                  setGoals([goal, ...goals]);
                  setParams({ goal: String(goal.id) }, { replace: true });
                }}
              />
            ) : (
              <Detail key={selected.id} goal={selected} save={save} />
            )}
          </div>
        )}
      </div>
    </PageShell>
  );
}
