import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bot,
  ChevronRight,
  Clock3,
  Loader2,
  MessageSquare,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";

import Sidebar from "../components/layout/Sidebar";
import Topbar from "../components/layout/Topbar";
import AuraBackground from "../components/ui/AuraBackground";

import {
  deleteAllConversations,
  deleteConversation,
  getConversation,
  getConversations,
} from "../api/conversations";

import { useTheme } from "../context/ThemeContext";

function History() {
  const navigate = useNavigate();
  const { isDark } = useTheme();

  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [error, setError] = useState("");

  const [selectedConversation, setSelectedConversation] =
    useState(null);

  const [loadingConversation, setLoadingConversation] =
    useState(false);

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [clearHistoryOpen, setClearHistoryOpen] =
    useState(false);

  const [clearingHistory, setClearingHistory] =
    useState(false);

  useEffect(() => {
    loadHistory();
  }, []);

  async function loadHistory() {
    try {
      setLoading(true);
      setError("");

      const data = await getConversations();

      setConversations(
        Array.isArray(data) ? data : []
      );
    } catch (err) {
      console.error("HISTORY LOAD ERROR:", err);

      setError(
        err?.response?.data?.detail ||
          "Unable to load your conversation history."
      );
    } finally {
      setLoading(false);
    }
  }

  const filteredConversations = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    if (!query) {
      return conversations;
    }

    return conversations.filter((conversation) => {
      const title =
        conversation.title ||
        "Untitled conversation";

      return title.toLowerCase().includes(query);
    });
  }, [conversations, searchQuery]);

  async function openConversation(conversation) {
    try {
      setLoadingConversation(true);
      setError("");

      const data = await getConversation(
        conversation.id
      );

      setSelectedConversation(data);
    } catch (err) {
      console.error(
        "HISTORY CONVERSATION ERROR:",
        err
      );

      setError(
        err?.response?.data?.detail ||
          "Unable to open this conversation."
      );
    } finally {
      setLoadingConversation(false);
    }
  }

  function continueConversation() {
    if (!selectedConversation) {
      return;
    }

    const conversationId =
      selectedConversation.id;

    const documentId =
      selectedConversation.document_id;

    setSelectedConversation(null);

    if (
      documentId !== null &&
      documentId !== undefined
    ) {
      navigate(
        `/app/documents/${documentId}/chat?conversation=${conversationId}`
      );

      return;
    }

    navigate(
      `/app/agent?conversation=${conversationId}`
    );
  }

  function requestDelete(event, conversation) {
    event.stopPropagation();
    setDeleteTarget(conversation);
  }

  function cancelDelete() {
    if (deleting) {
      return;
    }

    setDeleteTarget(null);
  }

  async function confirmDelete() {
    if (!deleteTarget || deleting) {
      return;
    }

    try {
      setDeleting(true);
      setError("");

      await deleteConversation(
        deleteTarget.id
      );

      setConversations((current) =>
        current.filter(
          (conversation) =>
            conversation.id !== deleteTarget.id
        )
      );

      if (
        selectedConversation?.id ===
        deleteTarget.id
      ) {
        setSelectedConversation(null);
      }

      setDeleteTarget(null);
    } catch (err) {
      console.error(
        "DELETE CONVERSATION ERROR:",
        err
      );

      setError(
        err?.response?.data?.detail ||
          "Unable to delete this conversation."
      );
    } finally {
      setDeleting(false);
    }
  }

  function requestClearHistory() {
    if (conversations.length === 0) {
      return;
    }

    setClearHistoryOpen(true);
  }

  function cancelClearHistory() {
    if (clearingHistory) {
      return;
    }

    setClearHistoryOpen(false);
  }

  async function confirmClearHistory() {
    if (clearingHistory) {
      return;
    }

    try {
      setClearingHistory(true);
      setError("");

      await deleteAllConversations();

      setConversations([]);
      setSelectedConversation(null);
      setClearHistoryOpen(false);
    } catch (err) {
      console.error(
        "CLEAR HISTORY ERROR:",
        err
      );

      setError(
        err?.response?.data?.detail ||
          "Unable to clear conversation history."
      );
    } finally {
      setClearingHistory(false);
    }
  }

  function formatDate(value) {
    if (!value) {
      return "";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return "";
    }

    return date.toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  }

  function formatTime(value) {
    if (!value) {
      return "";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return "";
    }

    return date.toLocaleTimeString(undefined, {
      hour: "numeric",
      minute: "2-digit",
    });
  }

  function getConversationTitle(conversation) {
    return (
      conversation.title ||
      "Untitled conversation"
    );
  }

  function getConversationType(conversation) {
    if (
      conversation.document_id !== null &&
      conversation.document_id !== undefined
    ) {
      return "Document chat";
    }

    return "AURA Agent";
  }

  const surface = isDark
    ? "border-white/[0.06] bg-white/[0.018]"
    : "border-slate-200 bg-white/80";

  const rowHover = isDark
    ? "hover:bg-white/[0.025]"
    : "hover:bg-slate-50";

  const primaryText = isDark
    ? "text-white/85"
    : "text-slate-800";

  const secondaryText = isDark
    ? "text-white/40"
    : "text-slate-500";

  const mutedText = isDark
    ? "text-white/25"
    : "text-slate-400";

  const subtleText = isDark
    ? "text-white/30"
    : "text-slate-500";

  return (
    <div
      className={`
        min-h-screen transition-colors duration-300
        ${
          isDark
            ? "bg-[#05060a] text-white"
            : "bg-[#f6f7fb] text-slate-900"
        }
      `}
    >
      <AuraBackground />

      <Sidebar />
      <Topbar />

      <main className="relative z-10 min-h-screen pt-16 md:pl-64">
        <div className="mx-auto w-full max-w-[1100px] px-5 py-8 md:px-8 md:py-10">

          {/* HEADER */}

          <motion.div
            initial={{
              opacity: 0,
              y: 8,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            transition={{
              duration: 0.3,
              ease: [0.22, 1, 0.36, 1],
            }}
            className="mb-8"
          >
            <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="
                  mb-3 text-xs font-medium uppercase
                  tracking-[0.22em] text-violet-500/70
                ">
                  Conversations
                </p>

                <h1
                  className={`
                    text-3xl font-medium
                    tracking-tight md:text-4xl
                    ${
                      isDark
                        ? "text-white"
                        : "text-slate-900"
                    }
                  `}
                >
                  History
                </h1>

                <p className={`mt-3 text-sm ${secondaryText}`}>
                  Your conversations with AURA.
                </p>
              </div>

              {conversations.length > 0 && (
                <button
                  type="button"
                  onClick={requestClearHistory}
                  className="
                    inline-flex items-center justify-center
                    gap-2 rounded-lg border
                    border-red-400/15
                    bg-red-500/[0.04]
                    px-3.5 py-2.5
                    text-xs font-medium
                    text-red-500/75
                    transition-all duration-200
                    hover:border-red-400/25
                    hover:bg-red-500/[0.08]
                    hover:text-red-500
                  "
                >
                  <Trash2 size={14} />
                  Clear history
                </button>
              )}
            </div>
          </motion.div>

          {/* ERROR */}

          <AnimatePresence>
            {error && (
              <motion.div
                initial={{
                  opacity: 0,
                  y: -6,
                }}
                animate={{
                  opacity: 1,
                  y: 0,
                }}
                exit={{
                  opacity: 0,
                  y: -6,
                }}
                className="
                  mb-5 flex items-start gap-3
                  rounded-xl border border-red-400/15
                  bg-red-500/[0.05]
                  px-4 py-3
                "
              >
                <X
                  size={15}
                  className="mt-0.5 shrink-0 text-red-400"
                />

                <p className="text-sm text-red-500/80">
                  {error}
                </p>

                <button
                  type="button"
                  onClick={() => setError("")}
                  className={`
                    ml-auto transition-colors
                    ${
                      isDark
                        ? "text-white/25 hover:text-white/60"
                        : "text-slate-400 hover:text-slate-700"
                    }
                  `}
                >
                  <X size={15} />
                </button>
              </motion.div>
            )}
          </AnimatePresence>

          {/* SEARCH */}

          <div className="mb-6">
            <div className="relative max-w-xl">
              <Search
                size={16}
                className={`
                  pointer-events-none absolute
                  left-4 top-1/2 -translate-y-1/2
                  ${mutedText}
                `}
              />

              <input
                type="text"
                value={searchQuery}
                onChange={(event) =>
                  setSearchQuery(
                    event.target.value
                  )
                }
                placeholder="Search history..."
                className={`
                  h-11 w-full rounded-xl border
                  pl-11 pr-4 text-sm
                  transition-all focus:border-violet-500/30
                  focus:outline-none
                  ${
                    isDark
                      ? "border-white/[0.07] bg-white/[0.025] text-white placeholder:text-white/25 focus:bg-white/[0.035]"
                      : "border-slate-200 bg-white text-slate-800 placeholder:text-slate-400 focus:bg-white"
                  }
                `}
              />
            </div>
          </div>

          {/* HISTORY LIST */}

          <section
            className={`
              overflow-hidden rounded-2xl border
              ${surface}
            `}
          >
            {loading ? (
              <div className="flex min-h-[320px] items-center justify-center">
                <Loader2
                  size={21}
                  className="animate-spin text-violet-500/70"
                />
              </div>
            ) : filteredConversations.length === 0 ? (
              <EmptyHistory
                searching={Boolean(
                  searchQuery.trim()
                )}
                isDark={isDark}
              />
            ) : (
              <div>
                {filteredConversations.map(
                  (conversation, index) => (
                    <motion.div
                      key={conversation.id}
                      initial={{
                        opacity: 0,
                        y: 5,
                      }}
                      animate={{
                        opacity: 1,
                        y: 0,
                      }}
                      transition={{
                        duration: 0.22,
                        delay: index * 0.025,
                      }}
                      onClick={() =>
                        openConversation(
                          conversation
                        )
                      }
                      className={`
                        group flex cursor-pointer
                        items-center gap-4
                        border-b px-4 py-4
                        transition-colors
                        last:border-b-0 sm:px-5
                        ${
                          isDark
                            ? "border-white/[0.05]"
                            : "border-slate-100"
                        }
                        ${rowHover}
                      `}
                    >
                      {/* ICON */}

                      <div
                        className={`
                          flex h-10 w-10 shrink-0
                          items-center justify-center
                          rounded-xl border
                          ${
                            isDark
                              ? "border-white/[0.06] bg-white/[0.025]"
                              : "border-slate-200 bg-slate-50"
                          }
                        `}
                      >
                        {conversation.document_id !==
                          null &&
                        conversation.document_id !==
                          undefined ? (
                          <MessageSquare
                            size={16}
                            className="text-violet-500/70"
                          />
                        ) : (
                          <Bot
                            size={17}
                            className="text-indigo-500/70"
                          />
                        )}
                      </div>

                      {/* CONTENT */}

                      <div className="min-w-0 flex-1">
                        <div className="flex min-w-0 items-center gap-2">
                          <h2
                            className={`
                              truncate text-sm font-medium
                              ${primaryText}
                            `}
                          >
                            {getConversationTitle(
                              conversation
                            )}
                          </h2>
                        </div>

                        <div
                          className={`
                            mt-1.5 flex flex-wrap
                            items-center gap-x-3 gap-y-1
                            text-xs ${subtleText}
                          `}
                        >
                          <span>
                            {getConversationType(
                              conversation
                            )}
                          </span>

                          {conversation.updated_at && (
                            <>
                              <span
                                className={
                                  isDark
                                    ? "text-white/10"
                                    : "text-slate-300"
                                }
                              >
                                •
                              </span>

                              <span className="inline-flex items-center gap-1.5">
                                <Clock3 size={11} />
                                {formatDate(
                                  conversation.updated_at
                                )}
                              </span>

                              <span
                                className={`
                                  hidden sm:inline
                                  ${
                                    isDark
                                      ? "text-white/10"
                                      : "text-slate-300"
                                  }
                                `}
                              >
                                •
                              </span>

                              <span className="hidden sm:inline">
                                {formatTime(
                                  conversation.updated_at
                                )}
                              </span>
                            </>
                          )}
                        </div>
                      </div>

                      {/* DELETE */}

                      <button
                        type="button"
                        onClick={(event) =>
                          requestDelete(
                            event,
                            conversation
                          )
                        }
                        className="
                          flex h-9 w-9 shrink-0
                          items-center justify-center
                          rounded-lg
                          text-slate-400/70
                          opacity-100
                          transition-all duration-200
                          hover:bg-red-500/[0.08]
                          hover:text-red-500
                          sm:opacity-0
                          sm:group-hover:opacity-100
                        "
                        aria-label={`Delete ${getConversationTitle(
                          conversation
                        )}`}
                      >
                        <Trash2 size={15} />
                      </button>

                      <ChevronRight
                        size={16}
                        className="
                          shrink-0 text-slate-400/60
                          transition-all duration-200
                          group-hover:translate-x-0.5
                          group-hover:text-violet-500/70
                        "
                      />
                    </motion.div>
                  )
                )}
              </div>
            )}
          </section>
        </div>
      </main>

      {/* CONVERSATION VIEWER */}

      <AnimatePresence>
        {selectedConversation && (
          <ConversationModal
            conversation={selectedConversation}
            loading={loadingConversation}
            onClose={() =>
              setSelectedConversation(null)
            }
            onContinue={
              continueConversation
            }
            isDark={isDark}
          />
        )}
      </AnimatePresence>

      {/* DELETE CONVERSATION */}

      <AnimatePresence>
        {deleteTarget && (
          <DeleteConversationModal
            conversation={deleteTarget}
            deleting={deleting}
            onCancel={cancelDelete}
            onConfirm={confirmDelete}
            isDark={isDark}
          />
        )}
      </AnimatePresence>

      {/* CLEAR HISTORY */}

      <AnimatePresence>
        {clearHistoryOpen && (
          <ClearHistoryModal
            count={conversations.length}
            clearing={clearingHistory}
            onCancel={cancelClearHistory}
            onConfirm={confirmClearHistory}
            isDark={isDark}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

function EmptyHistory({
  searching,
  isDark,
}) {
  return (
    <div className="flex min-h-[320px] flex-col items-center justify-center px-6 text-center">
      <div
        className={`
          mb-5 flex h-12 w-12 items-center
          justify-center rounded-2xl border
          ${
            isDark
              ? "border-white/[0.07] bg-white/[0.025]"
              : "border-slate-200 bg-slate-50"
          }
        `}
      >
        <Clock3
          size={19}
          className="text-violet-500/60"
        />
      </div>

      <h2
        className={`
          text-sm font-medium
          ${isDark ? "text-white/70" : "text-slate-700"}
        `}
      >
        {searching
          ? "No matching conversations"
          : "No conversation history"}
      </h2>

      <p
        className={`
          mt-2 max-w-sm text-xs leading-5
          ${isDark ? "text-white/30" : "text-slate-400"}
        `}
      >
        {searching
          ? "Try a different search term."
          : "Your conversations with AURA will appear here."}
      </p>
    </div>
  );
}

function ConversationModal({
  conversation,
  onClose,
  onContinue,
  isDark,
}) {
  const messages =
    conversation.messages || [];

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="
        fixed inset-0 z-[100]
        flex items-center justify-center
        bg-black/65 px-4
        backdrop-blur-sm
      "
      onMouseDown={(event) => {
        if (
          event.target ===
          event.currentTarget
        ) {
          onClose();
        }
      }}
    >
      <motion.div
        initial={{
          opacity: 0,
          y: 12,
          scale: 0.98,
        }}
        animate={{
          opacity: 1,
          y: 0,
          scale: 1,
        }}
        exit={{
          opacity: 0,
          y: 8,
          scale: 0.98,
        }}
        transition={{
          duration: 0.2,
          ease: [0.22, 1, 0.36, 1],
        }}
        className={`
          flex w-full max-w-2xl max-h-[80vh]
          flex-col overflow-hidden rounded-2xl
          border shadow-[0_30px_100px_rgba(0,0,0,0.35)]
          ${
            isDark
              ? "border-white/[0.08] bg-[#0b0c12]"
              : "border-slate-200 bg-white"
          }
        `}
      >
        {/* HEADER */}

        <div
          className={`
            flex items-center gap-4
            border-b px-5 py-4
            ${
              isDark
                ? "border-white/[0.06]"
                : "border-slate-200"
            }
          `}
        >
          <div className="min-w-0 flex-1">
            <p
              className={`
                truncate text-sm font-medium
                ${
                  isDark
                    ? "text-white/85"
                    : "text-slate-800"
                }
              `}
            >
              {conversation.title ||
                "Untitled conversation"}
            </p>

            <p
              className={`
                mt-1 text-xs
                ${
                  isDark
                    ? "text-white/30"
                    : "text-slate-400"
                }
              `}
            >
              {conversation.document_id
                ? "Document conversation"
                : "AURA Agent conversation"}
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className={`
              flex h-8 w-8 items-center
              justify-center rounded-lg
              transition-colors
              ${
                isDark
                  ? "text-white/30 hover:bg-white/[0.05] hover:text-white/70"
                  : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              }
            `}
          >
            <X size={16} />
          </button>
        </div>

        {/* MESSAGES */}

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
          {messages.length === 0 ? (
            <p
              className={`
                py-10 text-center text-sm
                ${
                  isDark
                    ? "text-white/30"
                    : "text-slate-400"
                }
              `}
            >
              This conversation has no messages.
            </p>
          ) : (
            <div className="space-y-5">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={
                    message.role === "user"
                      ? "flex justify-end"
                      : "flex justify-start"
                  }
                >
                  <div
                    className={`
                      max-w-[85%] rounded-2xl
                      px-4 py-3 text-sm leading-6
                      ${
                        message.role === "user"
                          ? isDark
                            ? "bg-violet-500/[0.12] text-white/80"
                            : "bg-violet-100 text-slate-800"
                          : isDark
                            ? "border border-white/[0.05] bg-white/[0.025] text-white/65"
                            : "border border-slate-200 bg-slate-50 text-slate-700"
                      }
                    `}
                  >
                    {message.content}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* FOOTER */}

        <div
          className={`
            flex justify-end border-t px-5 py-4
            ${
              isDark
                ? "border-white/[0.06]"
                : "border-slate-200"
            }
          `}
        >
          <button
            type="button"
            onClick={onContinue}
            className="
              inline-flex items-center gap-2
              rounded-lg border
              border-violet-400/20
              bg-violet-500/[0.08]
              px-3.5 py-2.5
              text-xs font-medium
              text-violet-500
              transition-all
              hover:border-violet-400/30
              hover:bg-violet-500/[0.13]
            "
          >
            Continue conversation
            <ArrowRight size={14} />
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}

function DeleteConversationModal({
  conversation,
  deleting,
  onCancel,
  onConfirm,
  isDark,
}) {
  const title =
    conversation.title ||
    "this conversation";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="
        fixed inset-0 z-[110]
        flex items-center justify-center
        bg-black/65 px-5
        backdrop-blur-sm
      "
      onMouseDown={(event) => {
        if (
          event.target ===
          event.currentTarget
        ) {
          onCancel();
        }
      }}
    >
      <motion.div
        initial={{
          opacity: 0,
          y: 12,
          scale: 0.98,
        }}
        animate={{
          opacity: 1,
          y: 0,
          scale: 1,
        }}
        exit={{
          opacity: 0,
          y: 8,
          scale: 0.98,
        }}
        className={`
          w-full max-w-md rounded-2xl
          border p-6
          shadow-[0_30px_100px_rgba(0,0,0,0.35)]
          ${
            isDark
              ? "border-white/[0.08] bg-[#0b0c12]"
              : "border-slate-200 bg-white"
          }
        `}
      >
        <div className="flex items-start gap-4">
          <div className="
            flex h-10 w-10 shrink-0
            items-center justify-center
            rounded-xl border
            border-red-400/15
            bg-red-500/[0.07]
          ">
            <Trash2
              size={17}
              className="text-red-500"
            />
          </div>

          <div className="min-w-0">
            <h2
              className={`
                text-base font-medium
                ${
                  isDark
                    ? "text-white/90"
                    : "text-slate-900"
                }
              `}
            >
              Delete conversation?
            </h2>

            <p
              className={`
                mt-2 text-sm leading-6
                ${
                  isDark
                    ? "text-white/40"
                    : "text-slate-500"
                }
              `}
            >
              This will permanently delete{" "}
              <span
                className={
                  isDark
                    ? "text-white/65"
                    : "text-slate-700"
                }
              >
                {title}
              </span>{" "}
              and its messages.
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={deleting}
            className={`
              rounded-lg border
              px-4 py-2.5 text-sm
              transition-colors
              disabled:opacity-40
              ${
                isDark
                  ? "border-white/[0.07] bg-white/[0.025] text-white/55 hover:bg-white/[0.05] hover:text-white/80"
                  : "border-slate-200 bg-slate-50 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
              }
            `}
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={onConfirm}
            disabled={deleting}
            className="
              inline-flex items-center gap-2
              rounded-lg border
              border-red-400/20
              bg-red-500/[0.10]
              px-4 py-2.5
              text-sm font-medium
              text-red-500
              transition-colors
              hover:bg-red-500/[0.16]
              disabled:opacity-50
            "
          >
            {deleting ? (
              <>
                <Loader2
                  size={15}
                  className="animate-spin"
                />
                Deleting...
              </>
            ) : (
              <>
                <Trash2 size={15} />
                Delete
              </>
            )}
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}

function ClearHistoryModal({
  count,
  clearing,
  onCancel,
  onConfirm,
  isDark,
}) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="
        fixed inset-0 z-[110]
        flex items-center justify-center
        bg-black/65 px-5
        backdrop-blur-sm
      "
      onMouseDown={(event) => {
        if (
          event.target ===
          event.currentTarget
        ) {
          onCancel();
        }
      }}
    >
      <motion.div
        initial={{
          opacity: 0,
          y: 12,
          scale: 0.98,
        }}
        animate={{
          opacity: 1,
          y: 0,
          scale: 1,
        }}
        exit={{
          opacity: 0,
          y: 8,
          scale: 0.98,
        }}
        className={`
          w-full max-w-md rounded-2xl
          border p-6
          shadow-[0_30px_100px_rgba(0,0,0,0.35)]
          ${
            isDark
              ? "border-white/[0.08] bg-[#0b0c12]"
              : "border-slate-200 bg-white"
          }
        `}
      >
        <div className="flex items-start gap-4">
          <div className="
            flex h-10 w-10 shrink-0
            items-center justify-center
            rounded-xl border
            border-red-400/15
            bg-red-500/[0.07]
          ">
            <Trash2
              size={17}
              className="text-red-500"
            />
          </div>

          <div>
            <h2
              className={`
                text-base font-medium
                ${
                  isDark
                    ? "text-white/90"
                    : "text-slate-900"
                }
              `}
            >
              Clear conversation history?
            </h2>

            <p
              className={`
                mt-2 text-sm leading-6
                ${
                  isDark
                    ? "text-white/40"
                    : "text-slate-500"
                }
              `}
            >
              This will permanently delete all{" "}
              <span
                className={
                  isDark
                    ? "text-white/70"
                    : "text-slate-700"
                }
              >
                {count}
              </span>{" "}
              conversations and their messages.
              This action cannot be undone.
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={clearing}
            className={`
              rounded-lg border
              px-4 py-2.5 text-sm
              transition-colors
              disabled:opacity-40
              ${
                isDark
                  ? "border-white/[0.07] bg-white/[0.025] text-white/55 hover:bg-white/[0.05] hover:text-white/80"
                  : "border-slate-200 bg-slate-50 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
              }
            `}
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={onConfirm}
            disabled={clearing}
            className="
              inline-flex items-center gap-2
              rounded-lg border
              border-red-400/20
              bg-red-500/[0.10]
              px-4 py-2.5
              text-sm font-medium
              text-red-500
              transition-colors
              hover:bg-red-500/[0.16]
              disabled:opacity-50
            "
          >
            {clearing ? (
              <>
                <Loader2
                  size={15}
                  className="animate-spin"
                />
                Clearing...
              </>
            ) : (
              <>
                <Trash2 size={15} />
                Clear history
              </>
            )}
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}

export default History;
