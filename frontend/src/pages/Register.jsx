import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  Lock,
  Mail,
  Sparkles,
} from "lucide-react";

import AuraBackground from "../components/ui/AuraBackground";
import { useAuth } from "../context/AuthContext";

function Register() {
  const navigate = useNavigate();
  const { register } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      await register(email, password);

      navigate("/login", { replace: true, state: { registered: email } });
    } catch (error) {
      const message =
        error.response?.data?.detail ||
        "Unable to create account. Please try again.";

      setError(Array.isArray(message) ? message.map(item => item.msg).join(" ") : message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#05060b] text-white">
      <AuraBackground />

      <div className="relative z-10 flex min-h-screen items-center justify-center px-5 py-10">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="w-full max-w-md"
        >
          <Link
            to="/"
            className="mb-8 inline-flex items-center gap-2 text-sm text-white/40 transition hover:text-white"
          >
            <ArrowLeft size={16} />
            Back to AURA
          </Link>

          <div className="rounded-3xl border border-white/10 bg-white/[0.035] p-7 shadow-2xl shadow-black/30 backdrop-blur-xl sm:p-8">
            <div className="mb-7 flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600">
              <Sparkles size={19} />
            </div>

            <h1 className="text-2xl font-semibold">
              Create your AURA
            </h1>

            <p className="mt-2 text-sm text-white/40">
              Create your personalized AI workspace.
            </p>

            {error && (
              <div role="alert" className="mt-6 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">
                {error}
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              className="mt-8 space-y-5"
            >
              {/* Email */}
              <div>
                <label htmlFor="email" className="mb-2 block text-xs font-medium text-white/70">
                  Email
                </label>

                <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-black/20 px-4 py-3 transition focus-within:border-violet-500/40">
                  <Mail
                    size={17}
                    className="text-white/25"
                  />

                  <input
                    id="email" autoComplete="username" type="email"
                    value={email}
                    onChange={(event) =>
                      setEmail(event.target.value)
                    }
                    placeholder="you@example.com"
                    required
                    className="w-full bg-transparent text-sm text-white outline-none placeholder:text-white/25"
                  />
                </div>
              </div>

              {/* Password */}
              <div>
                <label htmlFor="password" className="mb-2 block text-xs font-medium text-white/70">
                  Password
                </label>

                <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-black/20 px-4 py-3 transition focus-within:border-violet-500/40">
                  <Lock
                    size={17}
                    className="text-white/25"
                  />

                  <input
                    id="password" autoComplete="new-password" type="password"
                    value={password}
                    onChange={(event) =>
                      setPassword(event.target.value)
                    }
                    placeholder="Create a password"
                    minLength={8}
                    maxLength={128}
                    required
                    className="w-full bg-transparent text-sm text-white outline-none placeholder:text-white/25"
                  />
                </div>

                <p className="mt-2 text-[11px] text-white/25">
                  Password must contain at least 8 characters.
                </p>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-violet-600 py-3 text-sm font-medium transition hover:bg-violet-500 hover:shadow-lg hover:shadow-violet-600/20 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {loading
                  ? "Creating account..."
                  : "Create account"}
              </button>
            </form>

            <p className="mt-7 text-center text-sm text-white/35">
              Already have an account?{" "}
              <Link
                to="/login"
                className="text-violet-400 transition hover:text-violet-300"
              >
                Sign in
              </Link>
            </p>
          </div>
        </motion.div>
      </div>
    </div>
  );
}

export default Register;