import { Routes, Route, Navigate } from "react-router-dom";

import Landing from "../pages/Landing";
import Login from "../pages/Login";
import Register from "../pages/Register";
import Dashboard from "../pages/Dashboard";
import Documents from "../pages/Documents";
import DocumentDetails from "../pages/DocumentDetails";
import Chat from "../pages/Chat";
import ProtectedRoute from "./ProtectedRoute";
import Memories from "../pages/Memories";
import Agent from "../pages/Agent";
import History from "../pages/History";
import Settings from "../pages/Settings";
function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      <Route element={<ProtectedRoute />}>
        <Route path="/app" element={<Dashboard />} />
        <Route
            path="/app/documents/:documentId/chat"
            element={<Chat />}
            />
            <Route
  path="/app/history"
  element={<History />}
/>
            <Route
  path="/app/memories"
  element={<Memories />}
/>
        <Route
          path="/app/documents"
          element={<Documents />}
        />
        <Route
  path="/app/settings"
  element={<Settings />}
/>
        <Route path="/app/agent" element={<Agent />} />
        <Route
          path="/app/documents/:documentId"
          element={<DocumentDetails />}
        />
      </Route>

      <Route
        path="*"
        element={<Navigate to="/" replace />}
      />
    </Routes>
  );
}

export default AppRoutes;