import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

function ProtectedRoute() {
  const { user, loading, offline } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#05060b] text-white">
        <div className="flex items-center gap-3">
          <div className="h-2 w-2 animate-pulse rounded-full bg-violet-400" />
          <span className="text-sm text-white/50">Loading AURA...</span>
        </div>
      </div>
    );
  }

  if (offline) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#05060b] p-8 text-white">
        <div role="alert">
          AURA couldn’t check your account. Start the API and database, then
          retry.
          <button
            className="ml-3 underline"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      </main>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <>
      {user.case_conflict && (
        <div
          role="status"
          className="relative z-50 bg-amber-100 px-6 py-3 text-sm text-amber-950"
        >
          Signed in as {user.email}. Older accounts differ by email
          capitalization. If your files are missing, sign out and use the
          original spelling. Your workspaces are separate.
        </div>
      )}
      <Outlet key={user.id} />
    </>
  );
}

export default ProtectedRoute;
