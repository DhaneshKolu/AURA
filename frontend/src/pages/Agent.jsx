import Practice from "../components/ui/Practice";
import { useEffect, useRef, useState } from "react";

import {
  ArrowUp,
  Bot,
  ChevronDown,
  LoaderCircle,
  MessageSquarePlus,
  Sparkles,
  User,
  Brain,
  FileSearch,
  WandSparkles,
  Layers3,
  CircleDot,
} from "lucide-react";

import { useNavigate, useSearchParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";

import Sidebar from "../components/layout/Sidebar";
import Topbar from "../components/layout/Topbar";
import AuraBackground from "../components/ui/AuraBackground";

import { runAgent } from "../api/agent";
import { getConversation } from "../api/conversations";
import { useTheme } from "../context/ThemeContext";

function Agent() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { isDark } = useTheme();

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [error, setError] = useState("");

  const textareaRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    const conversation = searchParams.get("conversation");
    if (!conversation) return;

    const id = Number(conversation);
    if (!Number.isInteger(id) || id <= 0) return;

    loadConversation(id);
  }, [searchParams]);

  async function loadConversation(id) {
    try {
      setLoadingConversation(true);
      setError("");

      const conversation = await getConversation(id);
      setConversationId(conversation.id);

      const loadedMessages = (conversation.messages || []).map((message) => ({
        id: `history-${message.id}`,
        role: message.role,
        content: message.content,
        sources: [],
      }));

      setMessages(loadedMessages);
    } catch (err) {
      console.error("AGENT CONVERSATION LOAD ERROR:", err);
      setError(
        err?.response?.data?.detail ||
          "Unable to load this conversation."
      );
    } finally {
      setLoadingConversation(false);
    }
  }

  async function handleSubmit(event) {
    event?.preventDefault();

    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || loading) return;

    const userMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmedQuestion,
      sources: [],
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const response = await runAgent({
        question: trimmedQuestion,
        documentId: null,
        conversationId,
      });

      setConversationId(response.conversation_id);

      const assistantMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: response.answer || "I couldn't generate an answer.",
        sources: response.sources || [],
        quiz:response.quiz,
        steps: response.steps || [],
      };

      setMessages((previous) => [...previous, assistantMessage]);
    } catch (err) {
      console.error("AGENT ERROR:", err);
      setError(
        err?.response?.data?.detail ||
          "Something went wrong while talking to AURA."
      );
    } finally {
      setLoading(false);
      setTimeout(() => textareaRef.current?.focus(), 50);
    }
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSubmit();
    }
  }

  function handleNewChat() {
    setMessages([]);
    setQuestion("");
    setConversationId(null);
    setError("");

    navigate("/app/agent", { replace: true });
    setTimeout(() => textareaRef.current?.focus(), 50);
  }

  function handleSuggestion(text) {
    setQuestion(text);
    setTimeout(() => textareaRef.current?.focus(), 50);
  }

  const pageClass = isDark
    ? "bg-[#05060a] text-white"
    : "bg-[#f6f7fb] text-slate-900";

  const headerClass = isDark
    ? "border-white/[0.06] bg-[#070910]/55"
    : "border-slate-200/80 bg-white/75";

  const mainText = isDark ? "text-white/90" : "text-slate-900";
  const secondaryText = isDark ? "text-white/30" : "text-slate-500";
  const mutedText = isDark ? "text-white/20" : "text-slate-400";

  return (
    <div className={`min-h-screen transition-colors duration-300 ${pageClass}`}>
      <AuraBackground />
      <Sidebar />
      <Topbar />

      <main className="relative z-10 min-h-screen pt-16 md:pl-64">
        <div className="flex min-h-[calc(100vh-4rem)] flex-col">
          <header className={`border-b backdrop-blur-2xl ${headerClass}`}>
            <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4 sm:px-8">
              <div className="flex items-center gap-3">
                <motion.div
                  animate={{
                    boxShadow: [
                      "0 0 0 rgba(139,92,246,0)",
                      "0 0 30px rgba(139,92,246,0.12)",
                      "0 0 0 rgba(139,92,246,0)",
                    ],
                  }}
                  transition={{ duration: 4, repeat: Infinity }}
                  className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-violet-400/15 bg-violet-500/[0.08]"
                >
                  <Brain size={19} className="text-violet-300" />
                  <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.5)]" />
                </motion.div>

                <div>
                  <div className="flex items-center gap-2">
                    <h1 className={`text-sm font-semibold tracking-tight ${mainText}`}>
                      AURA Agent
                    </h1>
                    <span className="rounded-full border border-emerald-400/15 bg-emerald-400/[0.06] px-2 py-0.5 text-[9px] font-medium uppercase tracking-wider text-emerald-500/80">
                      {loading ? "Working" : "Chat"}
                    </span>
                  </div>
                  <p className={`mt-0.5 text-[11px] ${secondaryText}`}>
                    Adaptive reasoning workspace
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={handleNewChat}
                className={`group flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-medium transition-all duration-200 ${
                  isDark
                    ? "border-white/[0.07] bg-white/[0.025] text-white/45 hover:border-violet-400/20 hover:bg-violet-500/[0.06] hover:text-white/80"
                    : "border-slate-200 bg-white text-slate-500 hover:border-violet-300 hover:bg-violet-50 hover:text-violet-700"
                }`}
              >
                <MessageSquarePlus size={15} className="transition-transform duration-200 group-hover:rotate-3" />
                <span className="hidden sm:inline">New session</span>
              </button>
            </div>
          </header>

          <div className="flex flex-1 flex-col">
            <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-5 sm:px-8">
              {loadingConversation && (
                <div className="flex flex-1 items-center justify-center">
                  <div className="flex flex-col items-center gap-3">
                    <LoaderCircle size={20} className="animate-spin text-violet-300" />
                    <span className={`text-xs ${secondaryText}`}>
                      Restoring reasoning session...
                    </span>
                  </div>
                </div>
              )}

              {!loadingConversation && messages.length === 0 && (
                <div className="flex flex-1 items-center justify-center py-12">
                  <div className="w-full max-w-3xl">
                    <motion.div
                      initial={{ opacity: 0, y: 14 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
                      className="text-center"
                    >
                      <div className="relative mx-auto mb-8 h-24 w-24">
                        <motion.div
                          animate={{ scale: [1, 1.06, 1], opacity: [0.35, 0.55, 0.35] }}
                          transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
                          className="absolute inset-0 rounded-full bg-violet-500/[0.08] blur-2xl"
                        />
                        <div className={`relative flex h-20 w-20 translate-x-2 translate-y-2 items-center justify-center rounded-[24px] border border-violet-400/15 shadow-[0_0_50px_rgba(139,92,246,0.09)] ${isDark ? "bg-[#0b0d15]/90" : "bg-white/90"}`}>
                          <Sparkles size={28} className="text-violet-300" />
                        </div>
                        <motion.span
                          animate={{ rotate: 360 }}
                          transition={{ duration: 12, repeat: Infinity, ease: "linear" }}
                          className="absolute inset-0 rounded-full border border-dashed border-violet-400/10"
                        />
                      </div>

                      <p className="text-[10px] font-medium uppercase tracking-[0.25em] text-violet-500/60">
                        Adaptive reasoning
                      </p>
                      <h2 className={`mt-3 text-3xl font-semibold tracking-tight sm:text-4xl ${mainText}`}>
                        What should we <span className="text-violet-500">work on?</span>
                      </h2>
                      <p className={`mx-auto mt-4 max-w-xl text-sm leading-6 ${secondaryText}`}>
                        AURA can search your knowledge, use persistent memory, and choose the appropriate capability for the task.
                      </p>

                      <div className="mx-auto mt-8 flex max-w-xl flex-wrap items-center justify-center gap-2">
                        <Capability icon={FileSearch} label="Knowledge" isDark={isDark} />
                        <Capability icon={Brain} label="Memory" isDark={isDark} />
                        <Capability icon={WandSparkles} label="Generation" isDark={isDark} />
                        <Capability icon={Layers3} label="Planning" isDark={isDark} />
                      </div>

                      <div className="mt-9 grid gap-2 sm:grid-cols-2">
                        {[
                          { text: "What do you know about me?", icon: Brain },
                          { text: "Summarize my uploaded knowledge", icon: FileSearch },
                          { text: "Help me understand my project", icon: WandSparkles },
                          { text: "Create a study plan for me", icon: Layers3 },
                        ].map(({ text, icon: Icon }) => (
                          <button
                            key={text}
                            type="button"
                            onClick={() => handleSuggestion(text)}
                            className={`group flex items-center gap-3 rounded-xl border px-4 py-3.5 text-left transition-all duration-200 ${
                              isDark
                                ? "border-white/[0.06] bg-white/[0.018] hover:border-violet-400/15 hover:bg-violet-500/[0.04]"
                                : "border-slate-200 bg-white/75 hover:border-violet-300 hover:bg-violet-50"
                            }`}
                          >
                            <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition ${isDark ? "bg-white/[0.035] group-hover:bg-violet-500/[0.08]" : "bg-slate-100 group-hover:bg-violet-100"}`}>
                              <Icon size={14} className="text-slate-400 transition group-hover:text-violet-500" />
                            </div>
                            <span className={`text-xs transition group-hover:text-violet-600 ${isDark ? "text-white/40" : "text-slate-600"}`}>
                              {text}
                            </span>
                          </button>
                        ))}
                      </div>
                    </motion.div>
                  </div>
                </div>
              )}

              {!loadingConversation && messages.length > 0 && (
                <div className="flex-1 space-y-8 py-8">
                  <AnimatePresence initial={false}>
                    {messages.map((message) => {
                      const isUser = message.role === "user";

                      return (
                        <motion.div
                          key={message.id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ duration: 0.25 }}
                          className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                        >
                          {!isUser && <AgentAvatar />}

                          <div className="max-w-[88%] sm:max-w-[760px]">
                            <div className="mb-1.5 flex items-center gap-2">
                              <span className={`text-[10px] font-medium uppercase tracking-[0.14em] ${mutedText}`}>
                                {isUser ? "You" : "AURA"}
                              </span>
                              {!isUser && (
                                <span className="flex items-center gap-1 text-[9px] text-emerald-500/60">
                                  <CircleDot size={8} />
                                  Agent
                                </span>
                              )}
                            </div>

                            <div className={`rounded-2xl whitespace-pre-wrap px-4 py-3.5 text-sm leading-7 ${
                              isUser
                                ? `rounded-br-md ${isDark ? "bg-violet-500/[0.12] text-white/85" : "bg-violet-100 text-slate-800"}`
                                : `rounded-bl-md border ${isDark ? "border-white/[0.07] bg-white/[0.018] text-white/65" : "border-slate-200 bg-white text-slate-700 shadow-sm"}`
                            }`}>
                              {message.quiz?.length ? <Practice questions={message.quiz}/> : message.content}
                            </div>

                            {!isUser && <AnswerActions message={message} />}
                            {!isUser && message.sources?.length > 0 && (
                              <SourcePanel sources={message.sources} isDark={isDark} />
                            )}
                          </div>

                          {isUser && (
                            <div className={`mt-5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border ${isDark ? "border-white/[0.07] bg-white/[0.035]" : "border-slate-200 bg-white"}`}>
                              <User size={14} className={isDark ? "text-white/35" : "text-slate-400"} />
                            </div>
                          )}
                        </motion.div>
                      );
                    })}
                  </AnimatePresence>

                  {loading && <ThinkingIndicator isDark={isDark} />}
                  <div ref={bottomRef} />
                </div>
              )}

              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: 5 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 5 }}
                    className="mb-3 rounded-xl border border-red-400/10 bg-red-500/[0.04] px-4 py-3 text-xs text-red-500/80"
                  >
                    {error}
                  </motion.div>
                )}
              </AnimatePresence>

              <div className="sticky bottom-0 pb-5 pt-3">
                <form
                  onSubmit={handleSubmit}
                  className={`relative rounded-2xl border p-2 backdrop-blur-2xl ${isDark ? "border-white/[0.08] bg-[#0a0c13]/90 shadow-[0_20px_70px_rgba(0,0,0,0.35)]" : "border-slate-200 bg-white/90 shadow-[0_20px_70px_rgba(15,23,42,0.10)]"}`}
                >
                  <div className="pointer-events-none absolute -inset-px rounded-2xl bg-gradient-to-r from-violet-500/[0.05] via-transparent to-indigo-500/[0.04]" />

                  <div className="relative flex items-end gap-2">
                    <textarea
                      ref={textareaRef}
                      value={question}
                      onChange={(event) => setQuestion(event.target.value)}
                      onKeyDown={handleKeyDown}
                      rows={1}
                      placeholder="Ask AURA to reason through something..."
                      disabled={loading}
                      className={`max-h-40 min-h-[46px] flex-1 resize-none bg-transparent px-3 py-3 text-sm leading-6 outline-none disabled:cursor-not-allowed disabled:opacity-40 ${isDark ? "text-white placeholder:text-white/20" : "text-slate-800 placeholder:text-slate-400"}`}
                    />

                    <button
                      type="submit"
                      disabled={loading || !question.trim()}
                      className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-500/90 text-white shadow-[0_0_25px_rgba(139,92,246,0.12)] transition-all duration-200 hover:bg-violet-400 hover:shadow-[0_0_35px_rgba(139,92,246,0.18)] disabled:cursor-not-allowed disabled:opacity-25"
                    >
                      {loading ? <LoaderCircle size={17} className="animate-spin" /> : <ArrowUp size={18} />}
                    </button>
                  </div>

                  <div className="relative flex items-center justify-between px-3 pb-1 pt-1">
                    <span className={`text-[9px] uppercase tracking-[0.14em] ${mutedText}`}>
                      AURA reasoning
                    </span>
                    <span className={`text-[10px] ${mutedText}`}>
                      Enter to send · Shift + Enter for newline
                    </span>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

function Capability({ icon: Icon, label, isDark }) {
  return (
    <div className={`flex items-center gap-2 rounded-full border px-3 py-1.5 ${isDark ? "border-white/[0.06] bg-white/[0.018]" : "border-slate-200 bg-white/80"}`}>
      <Icon size={12} className="text-violet-500/70" />
      <span className={`text-[10px] ${isDark ? "text-white/25" : "text-slate-500"}`}>
        {label}
      </span>
    </div>
  );
}

function AgentAvatar() {
  return (
    <div className="relative mt-5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-violet-400/12 bg-violet-500/[0.07]">
      <Bot size={14} className="text-violet-500/80" />
      <span className="absolute -bottom-0.5 -right-0.5 h-1.5 w-1.5 rounded-full bg-emerald-400/80" />
    </div>
  );
}

function AnswerActions({message}){
 const [label,setLabel]=useState("Copy")
 return <div className="mt-2 flex flex-wrap gap-4 text-xs text-violet-400">
 <button onClick={async()=>{try{await navigator.clipboard.writeText(message.content);setLabel("Copied")}catch{setLabel("Select text to copy")}}}>{label}</button>
 {!!message.steps?.length && <details><summary className="cursor-pointer">How AURA answered</summary>
 {message.steps.map((s,i)=><div key={i} className="mt-2">{s.tool.replaceAll("_"," ")} · {s.duration_ms} ms {s.selected!=null && <span> · {s.selected} memories · {s.chars}/{s.budget} characters</span>}</div>)}</details>}
 </div>
}

function ThinkingIndicator({ isDark }) {
  const [elapsed,setElapsed]=useState(0)
  useEffect(()=>{const start=Date.now();const t=setInterval(()=>setElapsed(Math.floor((Date.now()-start)/1000)),1000);return ()=>clearInterval(t)},[])
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex items-start gap-3"
    >
      <AgentAvatar />
      <div className={`rounded-2xl rounded-bl-md border px-4 py-3.5 ${isDark ? "border-white/[0.07] bg-white/[0.018]" : "border-slate-200 bg-white shadow-sm"}`}>
        <div className="flex items-center gap-2">
          <span className={`text-xs ${isDark ? "text-white/30" : "text-slate-500"}`}>
            Waiting for response · {elapsed}s
          </span>
          <span className="flex gap-1">
            {[0, 1, 2].map((index) => (
              <motion.span
                key={index}
                animate={{ opacity: [0.2, 1, 0.2], scale: [0.8, 1, 0.8] }}
                transition={{ duration: 1, repeat: Infinity, delay: index * 0.16 }}
                className="h-1.5 w-1.5 rounded-full bg-violet-400"
              />
            ))}
          </span>
        </div>
      </div>
    </motion.div>
  );
}

function SourcePanel({ sources, isDark }) {
  return (
    <div className="mt-3">
      <details className="group">
        <summary className={`flex cursor-pointer list-none items-center gap-2 text-[10px] uppercase tracking-[0.12em] transition ${isDark ? "text-white/20 hover:text-white/40" : "text-slate-400 hover:text-slate-600"}`}>
          <ChevronDown size={12} className="transition-transform group-open:rotate-180" />
          <span>
            {sources.length} knowledge {sources.length === 1 ? "source" : "sources"}
          </span>
        </summary>

        <div className="mt-2 space-y-2">
          {sources.map((source, index) => (
            <div key={`${source.chunk_id}-${index}`} className={`rounded-xl border p-3 ${isDark ? "border-white/[0.06] bg-white/[0.015]" : "border-slate-200 bg-white"}`}>
              <div className={`mb-2 flex items-center gap-2 text-[9px] uppercase tracking-wider ${isDark ? "text-white/20" : "text-slate-400"}`}>
                <span>{source.filename}</span>
                <span>·</span>
                <span>{Number(source.score).toFixed(2)}</span>
              </div>
              <p className={`line-clamp-3 text-xs leading-5 ${isDark ? "text-white/35" : "text-slate-500"}`}>
                {source.content}
              </p>
            </div>
          ))}
        </div>
      </details>
    </div>
  );
}

export default Agent;
