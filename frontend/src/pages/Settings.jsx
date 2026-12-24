import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  Brain,
  ChevronRight,
  Database,
  FileText,
  Info,
  LogOut,
  Moon,
  RefreshCw,
  RotateCcw,
  Settings as SettingsIcon,
  Sparkles,
  Sun,
  User,
  Zap,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import api from "../api/client";
import PasswordChange from "../components/ui/PasswordChange";
import { useAuth } from "../context/AuthContext";
import Sidebar from "../components/layout/Sidebar";
import Topbar from "../components/layout/Topbar";
import AuraBackground from "../components/ui/AuraBackground";
import { useTheme } from "../context/ThemeContext";

const ease = [0.22, 1, 0.36, 1];

const DEFAULT_TOP_K = 5;
const DEFAULT_MOTION = true;

function Settings() {
  const navigate = useNavigate();
  const { isDark, setTheme } = useTheme();

  const [user, setUser] = useState(null);
  const [loadingUser, setLoadingUser] = useState(true);
  const [userError, setUserError] = useState("");

  const [topK, setTopK] = useState(() => {
    const saved = localStorage.getItem("aura_top_k");
    return saved ? Number(saved) : DEFAULT_TOP_K;
  });

  const [motionEnabled, setMotionEnabled] = useState(() => {
    const saved = localStorage.getItem("aura_motion_enabled");
    return saved !== "false";
  });

  const [savedMessage, setSavedMessage] = useState("");

  const showSaved = (message = "Saved") => {
    setSavedMessage(message);

    window.setTimeout(() => {
      setSavedMessage("");
    }, 1200);
  };

  useEffect(() => {
    localStorage.setItem("aura_top_k", String(topK));
    showSaved();
  }, [topK]);

  useEffect(() => {
    document.documentElement.dataset.motion=motionEnabled?"on":"off";
    localStorage.setItem(
      "aura_motion_enabled",
      String(motionEnabled)
    );
    showSaved();
  }, [motionEnabled]);

  const loadUser = async () => {
    setLoadingUser(true);
    setUserError("");

    try {
      const response = await api.get("/auth/me");
      setUser(response.data);
    } catch (error) {
      console.error("Failed to load user:", error);

      setUserError(
        error?.response?.data?.detail ||
          "Could not load your account information."
      );
    } finally {
      setLoadingUser(false);
    }
  };

  useEffect(() => {
    loadUser();
  }, []);

  const username = useMemo(() => {
    if (!user) return "AURA User";

    if (user.username) return user.username;
    if (user.name) return user.name;
    if (user.full_name) return user.full_name;

    if (user.email) {
      return user.email.split("@")[0];
    }

    return "AURA User";
  }, [user]);

  const initials = useMemo(() => {
    return (
      username
        .split(/[\s._-]+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((part) => part[0].toUpperCase())
        .join("") || "A"
    );
  }, [username]);

  const resetPreferences = () => {
    setTopK(DEFAULT_TOP_K);
    setMotionEnabled(DEFAULT_MOTION);
    setTheme("dark");

    localStorage.setItem(
      "aura_top_k",
      String(DEFAULT_TOP_K)
    );

    localStorage.setItem(
      "aura_motion_enabled",
      String(DEFAULT_MOTION)
    );

    showSaved("Preferences reset");
  };

  const { logout } = useAuth();

  return (
    <div
      className={`
        min-h-screen
        transition-colors duration-500
        ${
          isDark
            ? "bg-[#05060a] text-white"
            : "bg-[#f5f7fb] text-slate-900"
        }
      `}
    >
      <AuraBackground />

      <Sidebar />
      <Topbar />

      <main className="relative z-10 min-h-screen pt-16 md:pl-64">
        <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-7 lg:px-10 lg:py-10">

          {/* HEADER */}
          <motion.header
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: 0.45,
              ease,
            }}
            className="mb-10"
          >
            <div className="flex items-center gap-3">
              <div
                className={`
                  flex h-10 w-10 shrink-0 items-center
                  justify-center rounded-xl border
                  ${
                    isDark
                      ? "border-white/[0.07] bg-white/[0.03] text-violet-300"
                      : "border-slate-200 bg-white text-violet-600 shadow-sm"
                  }
                `}
              >
                <SettingsIcon size={18} />
              </div>

              <div>
                <p
                  className={`
                    text-[11px] uppercase tracking-[0.2em]
                    ${
                      isDark
                        ? "text-white/25"
                        : "text-slate-400"
                    }
                  `}
                >
                  AURA
                </p>

                <h1
                  className={`
                    mt-1 text-2xl font-semibold tracking-tight
                    ${
                      isDark
                        ? "text-white/90"
                        : "text-slate-900"
                    }
                  `}
                >
                  Settings
                </h1>
              </div>
            </div>

            <p
              className={`
                mt-4 max-w-xl text-sm leading-6
                ${
                  isDark
                    ? "text-white/35"
                    : "text-slate-500"
                }
              `}
            >
              Configure your AURA workspace, retrieval behavior,
              appearance, and account session.
            </p>
          </motion.header>

          <div className="space-y-5">

            {/* PROFILE */}
            <SettingsSection
              icon={User}
              title="Profile"
              description="Your authenticated AURA account."
              delay={0.05}
              dark={isDark}
            >
              <div
                className={`
                  rounded-2xl border p-5
                  ${
                    isDark
                      ? "border-white/[0.06] bg-white/[0.02]"
                      : "border-slate-200 bg-white shadow-sm"
                  }
                `}
              >
                <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">

                  <div className="flex min-w-0 items-center gap-4">
                    <div
                      className="
                        flex h-14 w-14 shrink-0
                        items-center justify-center
                        rounded-2xl
                        bg-gradient-to-br
                        from-violet-500
                        to-indigo-600
                        text-lg font-semibold text-white
                        shadow-[0_0_35px_rgba(99,102,241,0.15)]
                      "
                    >
                      {loadingUser ? (
                        <RefreshCw
                          size={19}
                          className="animate-spin"
                        />
                      ) : (
                        initials
                      )}
                    </div>

                    <div className="min-w-0">
                      {loadingUser ? (
                        <>
                          <div
                            className={`
                              h-4 w-32 animate-pulse rounded
                              ${
                                isDark
                                  ? "bg-white/[0.07]"
                                  : "bg-slate-200"
                              }
                            `}
                          />

                          <div
                            className={`
                              mt-2 h-3 w-44 animate-pulse rounded
                              ${
                                isDark
                                  ? "bg-white/[0.04]"
                                  : "bg-slate-100"
                              }
                            `}
                          />
                        </>
                      ) : (
                        <>
                          <p
                            className={`
                              truncate text-base font-medium
                              ${
                                isDark
                                  ? "text-white/85"
                                  : "text-slate-800"
                              }
                            `}
                          >
                            {username}
                          </p>

                          <p
                            className={`
                              mt-1 truncate text-xs
                              ${
                                isDark
                                  ? "text-white/30"
                                  : "text-slate-400"
                              }
                            `}
                          >
                            {user?.email || "Authenticated account"}{user?.id && " · Account #" + user.id}
                          </p>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    <div
                      className="
                        flex items-center gap-2 rounded-full
                        border border-emerald-400/10
                        bg-emerald-400/[0.05]
                        px-3 py-1.5
                      "
                    >
                      <span className="relative flex h-1.5 w-1.5">
                        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/50" />
                        <span className="relative h-1.5 w-1.5 rounded-full bg-emerald-400" />
                      </span>

                      <span className="text-[11px] text-emerald-500">
                        Active
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={loadUser}
                      disabled={loadingUser}
                      className={`
                        flex h-8 w-8 shrink-0 items-center
                        justify-center rounded-lg border
                        transition-all duration-300
                        disabled:cursor-not-allowed
                        disabled:opacity-30
                        ${
                          isDark
                            ? "border-white/[0.06] bg-white/[0.025] text-white/30 hover:border-white/[0.12] hover:bg-white/[0.05] hover:text-white/60"
                            : "border-slate-200 bg-white text-slate-400 hover:border-slate-300 hover:text-slate-600"
                        }
                      `}
                      title="Refresh profile"
                    >
                      <RefreshCw
                        size={14}
                        className={
                          loadingUser ? "animate-spin" : ""
                        }
                      />
                    </button>
                  </div>
                </div>

                {userError && (
                  <div className="mt-4 rounded-xl border border-red-400/10 bg-red-500/[0.04] px-4 py-3 text-xs text-red-500">
                    {userError}
                  </div>
                )}
              </div>
            </SettingsSection>

            {/* APPEARANCE */}
            <SettingsSection
              icon={isDark ? Moon : Sun}
              title="Appearance"
              description="Control the visual experience of AURA."
              delay={0.1}
              dark={isDark}
            >
              <SettingRow
                icon={isDark ? Moon : Sun}
                title="Interface theme"
                description={
                  isDark
                    ? "AURA is currently using the dark interface."
                    : "AURA is currently using the light interface."
                }
                dark={isDark}
              >
                <ThemeToggle
                  isDark={isDark}
                  onToggle={() =>
                    setTheme(
                      isDark ? "light" : "dark"
                    )
                  }
                />
              </SettingRow>

              <SettingDivider dark={isDark} />

              <SettingRow
                icon={Zap}
                title="Motion effects"
                description="Ambient movement and smooth interface transitions."
                dark={isDark}
              >
                <Toggle
                  enabled={motionEnabled}
                  onClick={() =>
                    setMotionEnabled(
                      (value) => !value
                    )
                  }
                />
              </SettingRow>
            </SettingsSection>

            {/* AI EXPERIENCE */}
            <SettingsSection
              icon={Brain}
              title="AI Experience"
              description="Control how much retrieved context AURA considers."
              delay={0.15}
              dark={isDark}
            >
              <div
                className={`
                  rounded-2xl border p-5
                  ${
                    isDark
                      ? "border-white/[0.06] bg-white/[0.02]"
                      : "border-slate-200 bg-white shadow-sm"
                  }
                `}
              >
                <div className="flex items-start justify-between gap-5">
                  <div className="min-w-0">
                    <p
                      className={
                        isDark
                          ? "text-sm font-medium text-white/80"
                          : "text-sm font-medium text-slate-800"
                      }
                    >
                      Retrieval depth
                    </p>

                    <p
                      className={
                        isDark
                          ? "mt-1 max-w-md text-xs leading-5 text-white/30"
                          : "mt-1 max-w-md text-xs leading-5 text-slate-400"
                      }
                    >
                      Maximum memories or document matches per search.
                      AURA may use fewer to fit the available context.
                    </p>
                  </div>

                  <div className="shrink-0 rounded-xl border border-violet-400/10 bg-violet-500/[0.07] px-3 py-2 text-sm font-medium text-violet-500">
                    Top {topK}
                  </div>
                </div>

                <div className="mt-6">
                  <input
                    type="range"
                    min="1"
                    max="10"
                    value={topK}
                    onChange={(event) =>
                      setTopK(
                        Number(event.target.value)
                      )
                    }
                    className="w-full cursor-pointer accent-violet-500"
                  />

                  <div
                    className={`
                      mt-2 flex justify-between text-[10px]
                      ${
                        isDark
                          ? "text-white/20"
                          : "text-slate-400"
                      }
                    `}
                  >
                    <span>Focused</span>
                    <span>Broader context</span>
                  </div>
                </div>

                <div
                  className={`
                    mt-5 flex items-center
                    justify-between border-t pt-4
                    ${
                      isDark
                        ? "border-white/[0.04]"
                        : "border-slate-100"
                    }
                  `}
                >
                  <p
                    className={
                      isDark
                        ? "text-[11px] text-white/20"
                        : "text-[11px] text-slate-400"
                    }
                  >
                    Changes are saved automatically.
                  </p>

                  <motion.span
                    animate={{
                      opacity: savedMessage ? 1 : 0,
                    }}
                    className="text-[11px] text-violet-500"
                  >
                    {savedMessage}
                  </motion.span>
                </div>
              </div>

              <SettingDivider dark={isDark} />

              <SettingRow
                icon={Sparkles}
                title="Grounded responses"
                description="Prioritize retrieved knowledge when answering."
                dark={isDark}
              >
                <div className="flex shrink-0 items-center gap-2 text-[11px] text-emerald-500">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  Enabled
                </div>
              </SettingRow>
            </SettingsSection>

            {/* DATA */}
            <SettingsSection
              icon={Database}
              title="Data & Workspace"
              description="Quickly access the information AURA works with."
              delay={0.2}
              dark={isDark}
            >
              <NavigationRow
                icon={FileText}
                title="Documents"
                description="Manage uploaded knowledge sources."
                onClick={() =>
                  navigate("/app/documents")
                }
                dark={isDark}
              />

              <SettingDivider dark={isDark} />

              <NavigationRow
                icon={Brain}
                title="Memory"
                description="Review your persistent memories."
                onClick={() =>
                  navigate("/app/memories")
                }
                dark={isDark}
              />

              <SettingDivider dark={isDark} />

              <NavigationRow
                icon={Sparkles}
                title="Conversation history"
                description="Browse and continue previous sessions."
                onClick={() =>
                  navigate("/app/history")
                }
                dark={isDark}
              />
            </SettingsSection>

            {/* PREFERENCES */}
            <SettingsSection
              icon={RotateCcw}
              title="Preferences"
              description="Restore AURA's local interface preferences."
              delay={0.25}
              dark={isDark}
            >
              <button
                type="button"
                onClick={resetPreferences}
                className={`
                  group flex w-full items-center
                  justify-between rounded-xl p-3
                  text-left transition-all duration-300
                  ${
                    isDark
                      ? "hover:bg-white/[0.025]"
                      : "hover:bg-slate-100"
                  }
                `}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div
                    className={`
                      flex h-9 w-9 shrink-0
                      items-center justify-center
                      rounded-lg
                      ${
                        isDark
                          ? "bg-white/[0.025] text-white/25 group-hover:bg-violet-500/[0.07] group-hover:text-violet-200/70"
                          : "bg-slate-100 text-slate-400 group-hover:bg-violet-50 group-hover:text-violet-500"
                      }
                    `}
                  >
                    <RotateCcw size={15} />
                  </div>

                  <div className="min-w-0">
                    <p
                      className={
                        isDark
                          ? "text-sm text-white/65"
                          : "text-sm text-slate-700"
                      }
                    >
                      Reset preferences
                    </p>

                    <p
                      className={
                        isDark
                          ? "mt-0.5 text-xs text-white/25"
                          : "mt-0.5 text-xs text-slate-400"
                      }
                    >
                      Restore retrieval depth, motion and theme.
                    </p>
                  </div>
                </div>

                <ChevronRight
                  size={16}
                  className={`
                    shrink-0 transition-all duration-300
                    group-hover:translate-x-1
                    ${
                      isDark
                        ? "text-white/10 group-hover:text-white/35"
                        : "text-slate-300 group-hover:text-slate-500"
                    }
                  `}
                />
              </button>
            </SettingsSection>

            {/* ACCOUNT */}
            <SettingsSection
              icon={LogOut}
              title="Account"
              description="Manage your current authenticated session."
              delay={0.3}
              dark={isDark}
            >
              <PasswordChange />
              <button
                type="button"
                onClick={logout}
                className="
                  group flex w-full items-center
                  justify-between rounded-2xl
                  border border-red-400/[0.08]
                  bg-red-500/[0.025]
                  p-4 text-left
                  transition-all duration-300
                  hover:border-red-400/15
                  hover:bg-red-500/[0.05]
                "
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-red-500/[0.07] text-red-400">
                    <LogOut size={16} />
                  </div>

                  <div className="min-w-0">
                    <p className="text-sm font-medium text-red-500">
                      Sign out
                    </p>

                    <p className="mt-0.5 text-xs text-red-400/50">
                      End your current AURA session.
                    </p>
                  </div>
                </div>

                <ChevronRight
                  size={16}
                  className="shrink-0 text-red-300/20 transition-transform duration-300 group-hover:translate-x-1"
                />
              </button>
            </SettingsSection>

            {/* ABOUT */}
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                delay: 0.35,
                duration: 0.45,
                ease,
              }}
              className={`
                flex items-start gap-4
                rounded-2xl border p-5
                ${
                  isDark
                    ? "border-white/[0.05] bg-white/[0.015]"
                    : "border-slate-200 bg-white shadow-sm"
                }
              `}
            >
              <div
                className={`
                  flex h-9 w-9 shrink-0
                  items-center justify-center
                  rounded-xl
                  ${
                    isDark
                      ? "bg-white/[0.035] text-white/30"
                      : "bg-slate-100 text-slate-400"
                  }
                `}
              >
                <Info size={16} />
              </div>

              <div className="min-w-0">
                <p
                  className={
                    isDark
                      ? "text-sm font-medium text-white/55"
                      : "text-sm font-medium text-slate-600"
                  }
                >
                  About AURA
                </p>

                <p
                  className={
                    isDark
                      ? "mt-1 text-xs leading-5 text-white/25"
                      : "mt-1 text-xs leading-5 text-slate-400"
                  }
                >
                  Adaptive Unified Reasoning Architecture for
                  personalized AI agents.
                </p>

                <p
                  className={
                    isDark
                      ? "mt-3 text-[10px] uppercase tracking-[0.18em] text-white/15"
                      : "mt-3 text-[10px] uppercase tracking-[0.18em] text-slate-300"
                  }
                >
                  Knowledge · Memory · Retrieval · Reasoning
                </p>
              </div>
            </motion.div>
          </div>
        </div>
      </main>
    </div>
  );
}

/* =========================================================
   SECTION
========================================================= */

function SettingsSection({
  icon: Icon,
  title,
  description,
  children,
  delay = 0,
  dark,
}) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        delay,
        duration: 0.45,
        ease,
      }}
      className={`
        overflow-hidden rounded-2xl
        border backdrop-blur-xl
        ${
          dark
            ? "border-white/[0.06] bg-white/[0.018]"
            : "border-slate-200 bg-white/90 shadow-sm"
        }
      `}
    >
      <div
        className={`
          border-b px-5 py-4 sm:px-6
          ${
            dark
              ? "border-white/[0.05]"
              : "border-slate-200"
          }
        `}
      >
        <div className="flex items-center gap-3">
          <div
            className={`
              flex h-8 w-8 shrink-0 items-center
              justify-center rounded-lg
              ${
                dark
                  ? "bg-white/[0.035] text-white/30"
                  : "bg-slate-100 text-slate-500"
              }
            `}
          >
            <Icon size={15} />
          </div>

          <div className="min-w-0">
            <h2
              className={
                dark
                  ? "text-sm font-medium text-white/75"
                  : "text-sm font-medium text-slate-700"
              }
            >
              {title}
            </h2>

            <p
              className={
                dark
                  ? "mt-0.5 text-xs text-white/25"
                  : "mt-0.5 text-xs text-slate-400"
              }
            >
              {description}
            </p>
          </div>
        </div>
      </div>

      <div className="p-3 sm:p-4">
        {children}
      </div>
    </motion.section>
  );
}

/* =========================================================
   SETTING ROW
========================================================= */

function SettingRow({
  icon: Icon,
  title,
  description,
  children,
  dark,
}) {
  return (
    <div
      className="
        grid grid-cols-[minmax(0,1fr)_auto]
        items-center gap-6
        rounded-xl p-2
      "
    >
      <div className="flex min-w-0 items-center gap-3">
        <div
          className={`
            flex h-8 w-8 shrink-0
            items-center justify-center
            rounded-lg
            ${
              dark
                ? "bg-white/[0.025] text-white/25"
                : "bg-slate-100 text-slate-400"
            }
          `}
        >
          <Icon size={14} />
        </div>

        <div className="min-w-0">
          <p
            className={
              dark
                ? "text-sm text-white/65"
                : "text-sm text-slate-700"
            }
          >
            {title}
          </p>

          <p
            className={
              dark
                ? "mt-0.5 text-xs leading-5 text-white/25"
                : "mt-0.5 text-xs leading-5 text-slate-400"
            }
          >
            {description}
          </p>
        </div>
      </div>

      <div className="flex w-[150px] shrink-0 items-center justify-end">
        {children}
      </div>
    </div>
  );
}

/* =========================================================
   NAVIGATION ROW
========================================================= */

function NavigationRow({
  icon: Icon,
  title,
  description,
  onClick,
  dark,
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`
        group flex w-full items-center
        justify-between rounded-xl p-3
        text-left transition-all duration-300
        ${
          dark
            ? "hover:bg-white/[0.025]"
            : "hover:bg-slate-100"
        }
      `}
    >
      <div className="flex min-w-0 items-center gap-3">
        <div
          className={`
            flex h-9 w-9 shrink-0 items-center
            justify-center rounded-lg
            transition-colors
            ${
              dark
                ? "bg-white/[0.025] text-white/25 group-hover:bg-violet-500/[0.07] group-hover:text-violet-200/70"
                : "bg-slate-100 text-slate-400 group-hover:bg-violet-50 group-hover:text-violet-500"
            }
          `}
        >
          <Icon size={15} />
        </div>

        <div className="min-w-0">
          <p
            className={
              dark
                ? "text-sm text-white/65"
                : "text-sm text-slate-700"
            }
          >
            {title}
          </p>

          <p
            className={
              dark
                ? "mt-0.5 text-xs text-white/25"
                : "mt-0.5 text-xs text-slate-400"
            }
          >
            {description}
          </p>
        </div>
      </div>

      <ChevronRight
        size={16}
        className={`
          shrink-0 transition-all duration-300
          group-hover:translate-x-1
          ${
            dark
              ? "text-white/10 group-hover:text-white/35"
              : "text-slate-300 group-hover:text-slate-500"
          }
        `}
      />
    </button>
  );
}

/* =========================================================
   DIVIDER
========================================================= */

function SettingDivider({ dark }) {
  return (
    <div
      className={`
        my-2 h-px
        ${dark ? "bg-white/[0.04]" : "bg-slate-100"}
      `}
    />
  );
}

/* =========================================================
   THEME TOGGLE
========================================================= */

function ThemeToggle({ isDark, onToggle }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={
        isDark
          ? "Switch to light theme"
          : "Switch to dark theme"
      }
      className={`
        relative flex h-9 w-[138px]
        items-center rounded-full border p-1
        transition-all duration-300
        ${
          isDark
            ? "border-white/[0.08] bg-white/[0.035]"
            : "border-slate-200 bg-slate-100"
        }
      `}
    >
      <motion.div
        layout
        transition={{
          type: "spring",
          stiffness: 500,
          damping: 35,
        }}
        className={`
          absolute top-1 h-7 w-[65px] rounded-full
          ${
            isDark
              ? "left-[68px] bg-violet-500/20 shadow-[0_0_18px_rgba(139,92,246,0.12)]"
              : "left-1 bg-white shadow-sm"
          }
        `}
      />

      <span
        className={`
          relative z-10 flex w-1/2
          items-center justify-center gap-1.5
          text-[11px] font-medium
          ${
            !isDark
              ? "text-violet-600"
              : "text-white/30"
          }
        `}
      >
        <Sun size={12} />
        Light
      </span>

      <span
        className={`
          relative z-10 flex w-1/2
          items-center justify-center gap-1.5
          text-[11px] font-medium
          ${
            isDark
              ? "text-violet-200"
              : "text-slate-400"
          }
        `}
      >
        <Moon size={12} />
        Dark
      </span>
    </button>
  );
}

/* =========================================================
   MOTION TOGGLE
========================================================= */

function Toggle({ enabled, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={enabled}
      className={`
        relative h-6 w-11 shrink-0
        rounded-full border
        transition-all duration-300
        ${
          enabled
            ? "border-violet-400/20 bg-violet-500/25"
            : "border-white/[0.08] bg-white/[0.05]"
        }
      `}
    >
      <span
        className={`
          absolute top-1/2 h-4 w-4
          -translate-y-1/2 rounded-full
          transition-all duration-300
          ${
            enabled
              ? "left-[22px] bg-violet-300 shadow-[0_0_12px_rgba(139,92,246,0.35)]"
              : "left-[2px] bg-white/30"
          }
        `}
      />
    </button>
  );
}

export default Settings;