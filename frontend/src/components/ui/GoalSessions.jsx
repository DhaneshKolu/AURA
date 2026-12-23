import { useState } from "react";
import api from "../../api/client";
import "./goals.css";

export function goalError(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(" ");
  return "Couldn’t save your changes. Check your connection and try again.";
}
export function useGoalChanges(goal, onSave) {
  const [saving, busy] = useState(false),
    [error, fail] = useState("");
  async function change(action, fields = {}) {
    if (saving) return;
    busy(true);
    fail("");
    try {
      const { data } = await api.patch(
        "/goals/" + goal.id,
        { version: goal.version, action, ...fields },
        { timeout: 12000 },
      );
      onSave(data);
      return true;
    } catch (e) {
      fail(goalError(e));
    } finally {
      busy(false);
    }
  }
  return { change, saving, error };
}
export function goalDate(date, today) {
  if (date === today) return "Today";
  return new Date(date + "T12:00:00").toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: date.slice(0, 4) === today.slice(0, 4) ? undefined : "numeric",
  });
}

export function GoalSessions({ goal, change, saving, compact = false }) {
  const { sessions, today, status } = goal;
  const active = status === "active";
  return (
    <div className="goalSessions">
      {sessions.map((s) => (
        <div className="goalSession" data-done={s.done} key={s.id}>
          <label>
            <input
              type="checkbox"
              checked={s.done}
              disabled={saving || (!active && status !== "complete")}
              onChange={() =>
                change(s.done ? "undo" : "done", { session_id: s.id })
              }
            />
            <span>
              <small className={!s.done && s.date < today ? "late" : ""}>
                {!s.done && s.date < today ? "Overdue · " : ""}
                {goalDate(s.date, today)} · {s.minutes} min · Session {s.id}
              </small>
              <strong>{s.topic}</strong>
              <span>{s.task}</span>
            </span>
          </label>
          {!compact && active && !s.done && s.date <= today && (
            <button
              disabled={saving}
              onClick={() => change("miss", { session_id: s.id })}
            >
              Missed it
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
export function InlinePlan({ goal, onSave }) {
  const { change, error, saving } = useGoalChanges(goal, onSave);
  return (
    <div className="inlineGoal">
      <strong>{goal.title}</strong>
      <p>
        {goal.sessions.filter((s) => s.done).length} of {goal.sessions.length}{" "}
        sessions complete · {goal.status}
      </p>
      {error && <p role="alert">{error}</p>}
      <GoalSessions goal={goal} change={change} saving={saving} compact />
    </div>
  );
}
