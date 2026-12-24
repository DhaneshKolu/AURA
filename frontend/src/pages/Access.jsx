import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Lock, Mail, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { authMessage } from "../api/client";
import AuraBackground from "../components/ui/AuraBackground";

export function PasswordInput({ id, label, value, change, isNew = false }) {
  const [show, toggle] = useState(false);
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-medium">
        {label}
      </label>
      <div className="flex items-center gap-3 rounded-xl border border-current/20 px-4 py-3 focus-within:border-violet-400">
        <Lock size={17} aria-hidden />
        <input
          id={id}
          name={id}
          type={show ? "text" : "password"}
          value={value}
          onChange={(event) => change(event.target.value)}
          autoComplete={isNew ? "new-password" : "current-password"}
          minLength={isNew ? 15 : 1}
          maxLength={128}
          required
          className="min-w-0 flex-1 bg-transparent outline-none"
        />
        <button
          type="button"
          aria-label={(show ? "Hide " : "Show ") + label.toLowerCase()}
          aria-pressed={show}
          onClick={() => toggle(!show)}
        >
          {show ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  );
}

export default function Access({ signup = false }) {
  const { user, loading, notice, offline, login, register } = useAuth();
  const { state } = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState(state?.registered ?? state?.email ?? "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [remember, setRemember] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [duplicate, setDuplicate] = useState(false);
  if (user) return <Navigate to="/app" replace />;

  async function submit(event) {
    event.preventDefault();
    if (loading || busy) return;
    setDuplicate(false);
    if (signup && password !== confirm) {
      setError("The passwords don’t match. Retype the confirmation.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      if (signup) {
        const account = await register(email, password);
        navigate("/login", {
          replace: true,
          state: { registered: account.email },
        });
      } else {
        await login(email, password, remember);
        navigate("/app", { replace: true });
      }
    } catch (err) {
      setDuplicate(err.response?.status === 409);
      setError(
        err.message === "Session unavailable"
          ? "The browser couldn't keep the session. Allow cookies for this site and try again."
          : authMessage(err),
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#05060b] text-white">
      <AuraBackground />
      <div className="relative z-10 mx-auto w-full max-w-md px-5 py-10">
        <Link
          to="/"
          className="mb-6 inline-flex items-center gap-2 text-sm text-white/70 hover:text-white"
        >
          <ArrowLeft size={16} />
          Back to AURA
        </Link>
        <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 shadow-2xl backdrop-blur-xl sm:p-8">
          <div className="mb-5 grid h-11 w-11 place-items-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600">
            <Sparkles size={19} />
          </div>
          <h1 className="text-2xl font-semibold">
            {signup ? "Create your AURA" : "Welcome back"}
          </h1>
          <p role="status" className="mt-2 text-sm text-white/70">
            {offline
              ? "Can't check the current session. Check that AURA is running."
              : signup
                ? "Use one account to keep your documents, chats and study progress together."
                : state?.registered
                  ? "Account created. Enter your password to sign in."
                  : notice || "Sign in to resume your saved workspace."}
          </p>
          {error && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-red-400/20 bg-red-500/10 px-4 py-3 text-sm text-red-200"
            >
              {error}{" "}
              {duplicate && (
                <Link className="underline" to="/login" state={{ email }}>
                  Sign in instead
                </Link>
              )}
            </div>
          )}
          <form className="mt-6 space-y-4" onSubmit={submit}>
            <div>
              <label htmlFor="email" className="mb-2 block text-sm font-medium">
                Email
              </label>
              <div className="flex items-center gap-3 rounded-xl border border-white/20 px-4 py-3 focus-within:border-violet-400">
                <Mail size={17} aria-hidden />
                <input
                  id="email"
                  name="email"
                  autoComplete="username"
                  type="email"
                  autoCapitalize="none"
                  spellCheck={false}
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  maxLength={254}
                  placeholder="you@example.com"
                  className="min-w-0 flex-1 bg-transparent outline-none"
                />
              </div>
            </div>
            <PasswordInput
              id="password"
              label="Password"
              value={password}
              change={setPassword}
              isNew={signup}
            />
            {signup ? (
              <>
                <p className="text-xs text-white/70">
                  Use 15 to 128 characters. A long, unique passphrase works
                  well.
                </p>
                <PasswordInput
                  id="confirm"
                  label="Confirm password"
                  value={confirm}
                  change={setConfirm}
                  isNew
                />
              </>
            ) : (
              <label className="flex items-center gap-2 text-sm text-white/75">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                />
                Stay signed in for 7 days on this device
              </label>
            )}
            <button
              type="submit"
              disabled={loading || busy}
              className="w-full rounded-xl bg-violet-600 py-3 text-sm font-medium transition hover:bg-violet-500 disabled:opacity-50"
            >
              {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
            </button>
          </form>
          <p className="mt-6 text-center text-sm text-white/65">
            {signup ? "Already have an account? " : "New to AURA? "}
            <Link
              to={signup ? "/login" : "/register"}
              state={{ email }}
              className="text-violet-300 underline"
            >
              {signup ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
