import { useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowRight,
  ArrowUp,
  Brain,
  FileText,
  History as HistoryIcon,
  MessageSquare,
  Sparkles,
  Upload,
  WandSparkles,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import PageShell from "../components/ui/PageShell";
import { useTheme } from "../context/ThemeContext";
import { runAgent } from "../api/agent";

const ease = [0.22, 1, 0.36, 1];

function Dashboard() {
  const navigate = useNavigate();
  const { isDark } = useTheme();

  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const submitQuestion = async () => {
    const value = question.trim();

    if (!value || sending) return;

    setSending(true);
    setError("");

    try {
      const response = await runAgent({
        question: value,
        documentId: null,
        conversationId: null,
        topK: 5,
      });

      setQuestion("");

      if (response?.conversation_id) {
        navigate(
          `/app/agent?conversation=${response.conversation_id}`
        );
      } else {
        navigate("/app/agent");
      }
    } catch (err) {
      console.error(err);

      setError(
        err?.response?.data?.detail ||
          "AURA could not process that request."
      );
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion();
    }
  };

  const quickActions = [
    {
      title: "Upload knowledge",
      description:
        "Add documents to your private knowledge base.",
      icon: Upload,
      action: () => navigate("/app/documents"),
    },
    {
      title: "Search memory",
      description:
        "Explore what AURA remembers about you.",
      icon: Brain,
      action: () => navigate("/app/memories"),
    },
    {
      title: "Ask AURA",
      description:
        "Reason across your knowledge and memory.",
      icon: Sparkles,
      action: () => navigate("/app/agent"),
    },
  ];

  const workspace = [
    {
      title: "Knowledge",
      description:
        "Your documents and semantic knowledge.",
      icon: FileText,
      path: "/app/documents",
    },
    {
      title: "Memory",
      description:
        "Persistent facts, goals and preferences.",
      icon: Brain,
      path: "/app/memories",
    },
    {
      title: "Conversations",
      description:
        "Continue where previous sessions ended.",
      icon: MessageSquare,
      path: "/app/history",
    },
    {
      title: "Agent",
      description:
        "Let AURA plan and execute multi-step tasks.",
      icon: WandSparkles,
      path: "/app/agent",
    },
  ];

  return (
    <PageShell>
      <div className="mx-auto w-full max-w-7xl px-5 py-8 sm:px-7 lg:px-10 lg:py-10">

        {/* HERO */}
        <motion.section
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            duration: 0.55,
            ease,
          }}
          className="mx-auto max-w-4xl pt-8 text-center lg:pt-14"
        >
          <div
            className={`
              mb-5 inline-flex items-center gap-2
              rounded-full border px-3 py-1.5
              text-xs backdrop-blur-xl
              transition-colors duration-500
              ${
                isDark
                  ? "border-violet-400/10 bg-violet-500/[0.06] text-violet-200/70"
                  : "border-violet-200 bg-violet-50 text-violet-700"
              }
            `}
          >
            <span className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-violet-400 opacity-50" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-violet-400" />
            </span>

            AURA is ready
          </div>

          <h1
            className={`
              text-4xl font-semibold tracking-[-0.04em]
              sm:text-5xl lg:text-6xl
              ${
                isDark
                  ? "text-white"
                  : "text-slate-900"
              }
            `}
          >
            Your knowledge,
            <span
              className={`
                block bg-gradient-to-r
                bg-clip-text text-transparent
                ${
                  isDark
                    ? "from-white via-violet-100 to-indigo-300"
                    : "from-slate-900 via-violet-700 to-indigo-600"
                }
              `}
            >
              intelligently connected.
            </span>
          </h1>

          <p
            className={`
              mx-auto mt-5 max-w-2xl
              text-sm leading-7 sm:text-base
              ${
                isDark
                  ? "text-white/40"
                  : "text-slate-500"
              }
            `}
          >
            Ask questions, explore your documents,
            retrieve memories, and let AURA reason
            through complex tasks for you.
          </p>
        </motion.section>

        {/* ASK AURA */}
        <motion.section
          initial={{ opacity: 0, y: 22 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            delay: 0.12,
            duration: 0.55,
            ease,
          }}
          className="mx-auto mt-10 max-w-3xl"
        >
          <div
            className={`
              group relative overflow-hidden rounded-3xl
              border backdrop-blur-2xl
              transition-all duration-500
              ${
                isDark
                  ? `
                    border-white/[0.08]
                    bg-white/[0.025]
                    shadow-[0_30px_100px_rgba(0,0,0,0.35)]
                  `
                  : `
                    border-slate-200
                    bg-white/80
                    shadow-[0_25px_80px_rgba(15,23,42,0.08)]
                  `
              }
              focus-within:border-violet-400/30
            `}
          >
            <div
              className={`
                pointer-events-none absolute inset-0
                bg-gradient-to-br
                ${
                  isDark
                    ? "from-violet-500/[0.035] via-transparent to-indigo-500/[0.025]"
                    : "from-violet-500/[0.04] via-transparent to-indigo-500/[0.03]"
                }
              `}
            />

            <div className="relative p-4 sm:p-5">
              <textarea
                value={question}
                onChange={(event) => {
                  setQuestion(event.target.value);

                  if (error) {
                    setError("");
                  }
                }}
                onKeyDown={handleKeyDown}
                rows={3}
                placeholder="Ask AURA anything..."
                disabled={sending}
                className={`
                  min-h-[110px] w-full resize-none
                  bg-transparent px-1 py-1
                  text-sm leading-7 outline-none
                  disabled:opacity-50
                  ${
                    isDark
                      ? "text-white placeholder:text-white/20"
                      : "text-slate-900 placeholder:text-slate-400"
                  }
                `}
              />

              <div className="mt-3 flex items-center justify-between">
                <div
                  className={`
                    hidden text-xs sm:block
                    ${
                      isDark
                        ? "text-white/25"
                        : "text-slate-400"
                    }
                  `}
                >
                  Press Enter to ask · Shift + Enter for a new line
                </div>

                <button
                  type="button"
                  onClick={submitQuestion}
                  disabled={!question.trim() || sending}
                  className="
                    ml-auto flex h-10 w-10
                    items-center justify-center
                    rounded-xl
                    border border-violet-400/20
                    bg-violet-500/10
                    text-violet-600
                    transition-all duration-300
                    hover:border-violet-400/40
                    hover:bg-violet-500/20
                    hover:shadow-[0_0_30px_rgba(139,92,246,0.15)]
                    disabled:cursor-not-allowed
                    disabled:opacity-25
                    dark:text-violet-200
                  "
                >
                  <motion.div
                    animate={
                      sending
                        ? { rotate: 360 }
                        : { rotate: 0 }
                    }
                    transition={
                      sending
                        ? {
                            duration: 0.9,
                            repeat: Infinity,
                            ease: "linear",
                          }
                        : { duration: 0.2 }
                    }
                  >
                    <ArrowUp size={18} />
                  </motion.div>
                </button>
              </div>
            </div>
          </div>

          {error && (
            <motion.p
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-3 px-2 text-xs text-red-500"
            >
              {error}
            </motion.p>
          )}
        </motion.section>

        {/* QUICK ACTIONS */}
        <motion.section
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            delay: 0.22,
            duration: 0.5,
            ease,
          }}
          className="mx-auto mt-8 max-w-4xl"
        >
          <div className="grid gap-3 md:grid-cols-3">
            {quickActions.map((item) => {
              const Icon = item.icon;

              return (
                <motion.button
                  key={item.title}
                  type="button"
                  onClick={item.action}
                  whileHover={{ y: -3 }}
                  whileTap={{ scale: 0.985 }}
                  transition={{ duration: 0.2 }}
                  className={`
                    group rounded-2xl border
                    p-4 text-left
                    backdrop-blur-xl
                    transition-all duration-300
                    ${
                      isDark
                        ? `
                          border-white/[0.07]
                          bg-white/[0.02]
                          hover:border-violet-400/15
                          hover:bg-white/[0.04]
                        `
                        : `
                          border-slate-200
                          bg-white/70
                          hover:border-violet-300
                          hover:bg-white
                          hover:shadow-[0_15px_40px_rgba(15,23,42,0.06)]
                        `
                    }
                  `}
                >
                  <div className="flex items-start justify-between">
                    <div
                      className={`
                        flex h-9 w-9
                        items-center justify-center
                        rounded-xl border
                        transition-all duration-300
                        ${
                          isDark
                            ? `
                              border-white/[0.07]
                              bg-white/[0.035]
                              text-white/50
                            `
                            : `
                              border-slate-200
                              bg-slate-50
                              text-slate-500
                            `
                        }
                        group-hover:border-violet-400/20
                        group-hover:bg-violet-500/[0.08]
                        group-hover:text-violet-500
                      `}
                    >
                      <Icon size={17} />
                    </div>

                    <ArrowRight
                      size={15}
                      className={`
                        transition-all duration-300
                        ${
                          isDark
                            ? "text-white/15 group-hover:text-white/45"
                            : "text-slate-300 group-hover:text-violet-500"
                        }
                        group-hover:translate-x-0.5
                      `}
                    />
                  </div>

                  <h3
                    className={`
                      mt-4 text-sm font-medium
                      ${
                        isDark
                          ? "text-white/80"
                          : "text-slate-800"
                      }
                    `}
                  >
                    {item.title}
                  </h3>

                  <p
                    className={`
                      mt-1.5 text-xs leading-5
                      ${
                        isDark
                          ? "text-white/30"
                          : "text-slate-500"
                      }
                    `}
                  >
                    {item.description}
                  </p>
                </motion.button>
              );
            })}
          </div>
        </motion.section>

        {/* WORKSPACE */}
        <motion.section
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            delay: 0.32,
            duration: 0.5,
            ease,
          }}
          className="mx-auto mt-16 max-w-5xl pb-12"
        >
          <div className="mb-5 flex items-end justify-between">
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
                Workspace
              </p>

              <h2
                className={`
                  mt-2 text-lg font-medium tracking-tight
                  ${
                    isDark
                      ? "text-white/80"
                      : "text-slate-800"
                  }
                `}
              >
                Everything connected
              </h2>
            </div>

            <HistoryIcon
              size={17}
              className={
                isDark
                  ? "text-white/15"
                  : "text-slate-300"
              }
            />
          </div>

          <div
            className={`
              grid gap-px overflow-hidden rounded-2xl
              border sm:grid-cols-2
              ${
                isDark
                  ? "border-white/[0.06] bg-white/[0.06]"
                  : "border-slate-200 bg-slate-200"
              }
            `}
          >
            {workspace.map((item) => {
              const Icon = item.icon;

              return (
                <motion.button
                  key={item.title}
                  type="button"
                  onClick={() => navigate(item.path)}
                  whileHover={{
                    y: -1,
                  }}
                  className={`
                    group flex min-h-[125px]
                    items-center gap-4
                    p-5 text-left
                    transition-all duration-300
                    ${
                      isDark
                        ? `
                          bg-[#08090e]/90
                          hover:bg-white/[0.035]
                        `
                        : `
                          bg-white
                          hover:bg-slate-50
                        `
                    }
                  `}
                >
                  <div
                    className={`
                      flex h-11 w-11 shrink-0
                      items-center justify-center
                      rounded-xl border
                      transition-all duration-300
                      ${
                        isDark
                          ? `
                            border-white/[0.07]
                            bg-white/[0.025]
                            text-white/35
                          `
                          : `
                            border-slate-200
                            bg-slate-50
                            text-slate-400
                          `
                      }
                      group-hover:border-violet-400/20
                      group-hover:bg-violet-500/[0.08]
                      group-hover:text-violet-500
                    `}
                  >
                    <Icon size={19} />
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <h3
                        className={`
                          text-sm font-medium
                          ${
                            isDark
                              ? "text-white/75"
                              : "text-slate-800"
                          }
                        `}
                      >
                        {item.title}
                      </h3>

                      <ArrowRight
                        size={13}
                        className={`
                          transition-all duration-300
                          ${
                            isDark
                              ? "text-white/10"
                              : "text-slate-300"
                          }
                          group-hover:translate-x-1
                          group-hover:text-violet-500
                        `}
                      />
                    </div>

                    <p
                      className={`
                        mt-1 text-xs leading-5
                        ${
                          isDark
                            ? "text-white/28"
                            : "text-slate-500"
                        }
                      `}
                    >
                      {item.description}
                    </p>
                  </div>
                </motion.button>
              );
            })}
          </div>
        </motion.section>
      </div>
    </PageShell>
  );
}

export default Dashboard;