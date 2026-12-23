import {
  LayoutGrid,
  ChartNoAxesCombined,
  Target,
  Files,
  Brain,
  MessagesSquare,
  History,
  Settings2,
} from "lucide-react";
export const pages = [
  ["Workspace", "/app", LayoutGrid],
  ["Study desk", "/app/agent", MessagesSquare],
  ["Goals", "/app/goals", Target],
  ["Documents", "/app/documents", Files],
  ["Memories", "/app/memories", Brain],
  ["History", "/app/history", History],
  ["Insights", "/app/insights", ChartNoAxesCombined],
  ["Settings", "/app/settings", Settings2],
];
export function thread(c) {
  return (
    (c.document_id
      ? "/app/documents/" + c.document_id + "/chat"
      : "/app/agent") +
    "?conversation=" +
    c.id
  );
}
