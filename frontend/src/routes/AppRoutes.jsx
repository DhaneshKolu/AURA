import { lazy, Suspense } from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import Landing from "../pages/Landing";
import Login from "../pages/Login";
import Register from "../pages/Register";
import ProtectedRoute from "./ProtectedRoute";

const Dashboard = lazy(() => import("../pages/Dashboard"));
const Documents = lazy(() => import("../pages/Documents"));
const DocumentDetails = lazy(() => import("../pages/DocumentDetails"));
const Memories = lazy(() => import("../pages/Memories"));
const Agent = lazy(() => import("../pages/Agent"));
const Insights = lazy(() => import("../pages/Insights"));
const Goals = lazy(() => import("../pages/Goals"));
const History = lazy(() => import("../pages/History"));
const Settings = lazy(() => import("../pages/Settings"));

export default function AppRoutes() {
  const location = useLocation();
  return (
    <Suspense fallback={<p role="status" className="p-6 text-slate-500">Loading…</p>}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route element={<ProtectedRoute />}>
          <Route path="/app" element={<Dashboard />} />
          <Route path="/app/documents" element={<Documents />} />
          <Route path="/app/documents/:documentId" element={<DocumentDetails />} />
          <Route path="/app/documents/:documentId/chat" element={<Agent key={location.pathname} />} />
          <Route path="/app/history" element={<History />} />
          <Route path="/app/insights" element={<Insights />} />
          <Route path="/app/goals" element={<Goals />} />
          <Route path="/app/memories" element={<Memories />} />
          <Route path="/app/settings" element={<Settings />} />
          <Route path="/app/agent" element={<Agent key={location.pathname} />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
