import { useState } from "react";
import api from "../../api/client";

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
