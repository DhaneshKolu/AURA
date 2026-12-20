import Practice from "../components/ui/Practice";
import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUp,
  Bot,
  CheckCircle2,
  ChevronDown,
  FileText,
  LoaderCircle,
  MessageSquare,
  Plus,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import {
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";

import {
  getConversations,
  getConversation,
  deleteConversation,
} from "../api/conversations";

import { sendChatMessage } from "../api/chat";
import { getDocument } from "../api/documents";

import PageShell from "../components/ui/PageShell";
import { useTheme } from "../context/ThemeContext";


function Chat() {
  const { documentId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const { isDark } = useTheme();

  const conversationParam =
    searchParams.get("conversation");

  const [document, setDocument] = useState(null);

  const [conversations, setConversations] =
    useState([]);

  const [loadingConversations, setLoadingConversations] =
    useState(true);

  const [conversationId, setConversationId] =
    useState(null);

  const [messages, setMessages] =
    useState([]);

  const [question, setQuestion] =
    useState("");

  const [loadingDocument, setLoadingDocument] =
    useState(true);

  const [loadingConversation, setLoadingConversation] =
    useState(false);

  const [sending, setSending] =
    useState(false);

  const [error, setError] =
    useState("");

  const [conversationToDelete, setConversationToDelete] =
    useState(null);

  const [deletingConversation, setDeletingConversation] =
    useState(false);

  const [deleteError, setDeleteError] =
    useState("");

  const textareaRef = useRef(null);
  const messagesEndRef = useRef(null);


  // =========================================================
  // LOAD DOCUMENT
  // =========================================================

  useEffect(() => {
    if (!documentId) {
      return;
    }

    loadDocument();
  }, [documentId]);


  async function loadDocument() {
    try {
      setLoadingDocument(true);
      setError("");

      const data = await getDocument(
        Number(documentId)
      );

      setDocument(data);
    } catch (err) {
      console.error(
        "DOCUMENT LOAD ERROR:",
        err
      );

      setError(
        err.response?.data?.detail ||
          "Failed to load document."
      );
    } finally {
      setLoadingDocument(false);
    }
  }


  // =========================================================
  // LOAD CONVERSATIONS
  // =========================================================

  useEffect(() => {
    if (!documentId) {
      return;
    }

    loadConversations(
      Number(documentId)
    );
  }, [documentId]);


  async function loadConversations(
    currentDocumentId
  ) {
    try {
      setLoadingConversations(true);

      const data = await getConversations(
        currentDocumentId
      );

      setConversations(
        Array.isArray(data) ? data : []
      );
    } catch (err) {
      console.error(
        "CONVERSATION LOAD ERROR:",
        err
      );

      setError(
        err.response?.data?.detail ||
          "Failed to load saved conversations."
      );
    } finally {
      setLoadingConversations(false);
    }
  }


  // =========================================================
  // LOAD CONVERSATION FROM URL
  // =========================================================

  useEffect(() => {
    if (!conversationParam) {
      return;
    }

    const id = Number(conversationParam);

    if (!Number.isInteger(id) || id <= 0) {
      return;
    }

    loadConversationFromHistory(id);
  }, [conversationParam, documentId]);


  async function loadConversationFromHistory(
    selectedConversationId
  ) {
    try {
      setLoadingConversation(true);
      setError("");

      const data = await getConversation(
        selectedConversationId
      );

      if (
        data.document_id !==
        Number(documentId)
      ) {
        setError(
          "This conversation does not belong to the current document."
        );

        return;
      }

      setConversationId(data.id);

      const loadedMessages =
        (data.messages || []).map(
          (message) => ({
            id: `history-${message.id}`,
            role: message.role,
            content: message.content,
            sources: [],
          })
        );

      setMessages(loadedMessages);
    } catch (err) {
      console.error(
        "HISTORY CONVERSATION LOAD ERROR:",
        err
      );

      setError(
        err.response?.data?.detail ||
          "Failed to load conversation."
      );
    } finally {
      setLoadingConversation(false);
    }
  }


  // =========================================================
  // AUTO SCROLL
  // =========================================================

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, sending]);


  // =========================================================
  // SEND
  // =========================================================

  async function handleSend() {
    const trimmedQuestion =
      question.trim();

    if (
      !trimmedQuestion ||
      sending
    ) {
      return;
    }

    setError("");

    const userMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmedQuestion,
    };

    setMessages((previous) => [
      ...previous,
      userMessage,
    ]);

    setQuestion("");
    setSending(true);

    try {
      const response =
        await sendChatMessage({
          question: trimmedQuestion,
          conversationId,
          documentId: Number(documentId),
        });

      setConversationId(
        response.conversation_id
      );

      const assistantMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content:
          response.answer,
        quiz: response.quiz,
        sources:
          response.sources || [],
      };

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ]);

      await loadConversations(
        Number(documentId)
      );
    } catch (err) {
      console.error(
        "CHAT ERROR:",
        err
      );

      setError(
        err.response?.data?.detail ||
          "Failed to get a response from AURA."
      );
    } finally {
      setSending(false);
    }
  }


  // =========================================================
  // SELECT SAVED CONVERSATION
  // =========================================================

  async function handleConversationSelect(
    selectedConversationId
  ) {
    try {
      setError("");
      setLoadingConversation(true);

      const data =
        await getConversation(
          selectedConversationId
        );

      if (
        data.document_id !==
        Number(documentId)
      ) {
        setError(
          "This conversation does not belong to the current document."
        );

        return;
      }

      setConversationId(data.id);

      const loadedMessages =
        (data.messages || []).map(
          (message) => ({
            id: `history-${message.id}`,
            role: message.role,
            content: message.content,
            sources: [],
          })
        );

      setMessages(
        loadedMessages
      );

      navigate(
        `/app/documents/${documentId}/chat`,
        { replace: true }
      );
    } catch (err) {
      console.error(
        "CONVERSATION SELECT ERROR:",
        err
      );

      setError(
        err.response?.data?.detail ||
          "Failed to load conversation."
      );
    } finally {
      setLoadingConversation(false);
    }
  }


  // =========================================================
  // DELETE CONVERSATION
  // =========================================================

  function openDeleteConversation(
    conversation
  ) {
    setDeleteError("");
    setConversationToDelete(
      conversation
    );
  }


  function closeDeleteConversation() {
    if (deletingConversation) {
      return;
    }

    setConversationToDelete(null);
    setDeleteError("");
  }


  async function handleDeleteConversation() {
    if (!conversationToDelete) {
      return;
    }

    try {
      setDeletingConversation(true);
      setDeleteError("");

      const deletedId =
        conversationToDelete.id;

      await deleteConversation(
        deletedId
      );

      setConversations(
        (previous) =>
          previous.filter(
            (conversation) =>
              conversation.id !== deletedId
          )
      );

      if (
        conversationId === deletedId
      ) {
        setConversationId(null);
        setMessages([]);
        setQuestion("");

        navigate(
          `/app/documents/${documentId}/chat`,
          { replace: true }
        );
      }

      setConversationToDelete(null);
    } catch (err) {
      console.error(
        "DELETE CONVERSATION ERROR:",
        err
      );

      setDeleteError(
        err.response?.data?.detail ||
          "Failed to delete conversation."
      );
    } finally {
      setDeletingConversation(false);
    }
  }


  // =========================================================
  // NEW CHAT
  // =========================================================

  function handleNewChat() {
    setConversationId(null);
    setMessages([]);
    setQuestion("");
    setError("");

    navigate(
      `/app/documents/${documentId}/chat`,
      { replace: true }
    );

    setTimeout(() => {
      textareaRef.current?.focus();
    }, 100);
  }


  // =========================================================
  // ENTER
  // =========================================================

  function handleKeyDown(event) {
    if (
      event.key === "Enter" &&
      !event.shiftKey
    ) {
      event.preventDefault();
      handleSend();
    }
  }


  // =========================================================
  // DOCUMENT LOADING
  // =========================================================

  if (loadingDocument) {
    return (
      <PageShell>
        <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center">
          <div className="flex flex-col items-center gap-4">
            <div
              className={`
                flex h-11 w-11
                items-center justify-center
                rounded-xl border
                ${
                  isDark
                    ? "border-violet-400/10 bg-violet-500/[0.06]"
                    : "border-violet-200 bg-violet-50"
                }
              `}
            >
              <LoaderCircle
                size={19}
                className="animate-spin text-violet-500"
              />
            </div>

            <p
              className={`
                text-sm
                ${
                  isDark
                    ? "text-white/30"
                    : "text-slate-400"
                }
              `}
            >
              Loading knowledge source...
            </p>
          </div>
        </div>
      </PageShell>
    );
  }


  const isReady =
    document?.status?.toLowerCase() ===
    "completed";


  return (
    <PageShell>
      <div
        className={`
          min-h-[calc(100vh-4rem)]
          transition-colors duration-500
          ${
            isDark
              ? "text-white"
              : "text-slate-900"
          }
        `}
      >
        <div className="mx-auto flex h-[calc(100vh-4rem)] max-w-[1600px]">

          {/* =================================================
              CONVERSATION RAIL
          ================================================= */}

          <aside
            className={`
              hidden w-[280px] shrink-0
              border-r
              backdrop-blur-xl
              lg:flex lg:flex-col
              transition-colors duration-500
              ${
                isDark
                  ? "border-white/[0.06] bg-[#070910]/70"
                  : "border-slate-200 bg-white/80"
              }
            `}
          >

            {/* Rail header */}

            <div
              className={`
                border-b px-5 py-5
                ${
                  isDark
                    ? "border-white/[0.06]"
                    : "border-slate-200"
                }
              `}
            >
              <div className="flex items-center justify-between">

                <div>
                  <p
                    className={`
                      text-sm font-medium
                      ${
                        isDark
                          ? "text-white/75"
                          : "text-slate-800"
                      }
                    `}
                  >
                    Conversations
                  </p>

                  <p
                    className={`
                      mt-1 text-[11px]
                      ${
                        isDark
                          ? "text-white/25"
                          : "text-slate-400"
                      }
                    `}
                  >
                    {conversations.length} saved
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleNewChat}
                  className={`
                    flex h-8 w-8
                    items-center justify-center
                    rounded-lg border
                    transition-all duration-200
                    ${
                      isDark
                        ? `
                          border-white/[0.07]
                          bg-white/[0.025]
                          text-white/35
                          hover:border-violet-400/20
                          hover:bg-violet-500/[0.07]
                          hover:text-violet-300
                        `
                        : `
                          border-slate-200
                          bg-slate-50
                          text-slate-400
                          hover:border-violet-300
                          hover:bg-violet-50
                          hover:text-violet-600
                        `
                    }
                  `}
                  title="New conversation"
                >
                  <Plus size={16} />
                </button>

              </div>
            </div>


            {/* Conversation list */}

            <div className="flex-1 overflow-y-auto px-3 py-3">

              {loadingConversations ? (
                <div className="flex justify-center py-10">
                  <LoaderCircle
                    size={16}
                    className="animate-spin text-violet-500"
                  />
                </div>

              ) : conversations.length === 0 ? (

                <div className="px-4 py-12 text-center">
                  <MessageSquare
                    size={20}
                    className={
                      isDark
                        ? "mx-auto text-white/15"
                        : "mx-auto text-slate-300"
                    }
                  />

                  <p
                    className={`
                      mt-3 text-xs
                      ${
                        isDark
                          ? "text-white/30"
                          : "text-slate-500"
                      }
                    `}
                  >
                    No conversations yet.
                  </p>

                  <p
                    className={`
                      mt-1 text-[10px] leading-5
                      ${
                        isDark
                          ? "text-white/18"
                          : "text-slate-400"
                      }
                    `}
                  >
                    Ask AURA something to begin.
                  </p>
                </div>

              ) : (

                <div className="space-y-1">

                  {conversations.map(
                    (conversation) => {

                      const active =
                        conversation.id ===
                        conversationId;

                      return (
                        <div
                          key={conversation.id}
                          className={`
                            group relative flex
                            items-center gap-1
                            rounded-xl
                            transition-all duration-200
                            ${
                              active
                                ? isDark
                                  ? "bg-violet-500/[0.08]"
                                  : "bg-violet-50"
                                : isDark
                                  ? "hover:bg-white/[0.025]"
                                  : "hover:bg-slate-50"
                            }
                          `}
                        >

                          {active && (
                            <span
                              className="
                                absolute left-0
                                top-2 bottom-2
                                w-0.5 rounded-full
                                bg-violet-500
                              "
                            />
                          )}


                          <button
                            type="button"
                            onClick={() =>
                              handleConversationSelect(
                                conversation.id
                              )
                            }
                            className="
                              min-w-0 flex-1
                              rounded-xl
                              px-3 py-3
                              text-left
                            "
                          >

                            <div className="flex gap-3">

                              <MessageSquare
                                size={14}
                                className={`
                                  mt-0.5 shrink-0
                                  ${
                                    active
                                      ? "text-violet-500"
                                      : isDark
                                        ? "text-white/20"
                                        : "text-slate-300"
                                  }
                                `}
                              />

                              <div className="min-w-0">

                                <p
                                  className={`
                                    truncate text-xs
                                    font-medium
                                    ${
                                      active
                                        ? isDark
                                          ? "text-white/80"
                                          : "text-slate-800"
                                        : isDark
                                          ? "text-white/45"
                                          : "text-slate-500"
                                    }
                                  `}
                                >
                                  {conversation.title ||
                                    "Untitled conversation"}
                                </p>

                                <p
                                  className={`
                                    mt-1 text-[10px]
                                    ${
                                      isDark
                                        ? "text-white/18"
                                        : "text-slate-400"
                                    }
                                  `}
                                >
                                  Conversation #
                                  {conversation.id}
                                </p>

                              </div>

                            </div>

                          </button>


                          <button
                            type="button"
                            onClick={(event) => {
                              event.stopPropagation();

                              openDeleteConversation(
                                conversation
                              );
                            }}
                            className={`
                              mr-2 flex h-8 w-8
                              shrink-0 items-center
                              justify-center
                              rounded-lg
                              opacity-0
                              transition-all duration-200
                              group-hover:opacity-100
                              ${
                                isDark
                                  ? "text-white/15 hover:bg-red-500/[0.08] hover:text-red-300/80"
                                  : "text-slate-300 hover:bg-red-50 hover:text-red-500"
                              }
                            `}
                            title="Delete conversation"
                          >
                            <Trash2 size={14} />
                          </button>

                        </div>
                      );
                    }
                  )}

                </div>

              )}

            </div>


            {/* Rail footer */}

            <div
              className={`
                border-t p-4
                ${
                  isDark
                    ? "border-white/[0.06]"
                    : "border-slate-200"
                }
              `}
            >
              <div
                className={`
                  flex items-center gap-2 text-[10px]
                  ${
                    isDark
                      ? "text-white/20"
                      : "text-slate-400"
                  }
                `}
              >
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                Document context active
              </div>
            </div>

          </aside>


          {/* =================================================
              CHAT AREA
          ================================================= */}

          <section className="flex min-w-0 flex-1 flex-col">

            {/* Header */}

            <header
              className={`
                flex shrink-0 items-center
                justify-between
                border-b px-5 py-4
                transition-colors duration-500
                sm:px-7
                ${
                  isDark
                    ? "border-white/[0.06]"
                    : "border-slate-200"
                }
              `}
            >

              <div className="flex min-w-0 items-center gap-3">

                <button
                  type="button"
                  onClick={() =>
                    navigate(
                      `/app/documents/${documentId}`
                    )
                  }
                  className={`
                    flex h-8 w-8 shrink-0
                    items-center justify-center
                    rounded-lg transition
                    ${
                      isDark
                        ? "text-white/30 hover:bg-white/[0.04] hover:text-white/70"
                        : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    }
                  `}
                >
                  <ArrowLeft size={16} />
                </button>


                <div
                  className={`
                    flex h-9 w-9 shrink-0
                    items-center justify-center
                    rounded-xl border
                    ${
                      isDark
                        ? "border-violet-400/10 bg-violet-500/[0.07]"
                        : "border-violet-200 bg-violet-50"
                    }
                  `}
                >
                  <FileText
                    size={16}
                    className="text-violet-500"
                  />
                </div>


                <div className="min-w-0">

                  <p
                    className={`
                      truncate text-sm font-medium
                      ${
                        isDark
                          ? "text-white/75"
                          : "text-slate-800"
                      }
                    `}
                  >
                    {document?.filename}
                  </p>

                  <div className="mt-0.5 flex items-center gap-2">

                    <span
                      className={`
                        flex items-center gap-1.5
                        text-[10px]
                        ${
                          isDark
                            ? "text-emerald-300/60"
                            : "text-emerald-600"
                        }
                      `}
                    >
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                      Knowledge ready
                    </span>

                  </div>

                </div>

              </div>


              <div
                className={`
                  hidden items-center gap-2
                  rounded-full border
                  px-3 py-1.5
                  sm:flex
                  ${
                    isDark
                      ? "border-violet-400/10 bg-violet-500/[0.04]"
                      : "border-violet-200 bg-violet-50"
                  }
                `}
              >
                <Sparkles
                  size={12}
                  className="text-violet-500"
                />

                <span
                  className={`
                    text-[10px]
                    ${
                      isDark
                        ? "text-white/35"
                        : "text-violet-600"
                    }
                  `}
                >
                  Grounded chat
                </span>
              </div>

            </header>


            {/* Error */}

            <AnimatePresence>
              {error && (
                <motion.div
                  initial={{
                    opacity: 0,
                    height: 0,
                  }}
                  animate={{
                    opacity: 1,
                    height: "auto",
                  }}
                  exit={{
                    opacity: 0,
                    height: 0,
                  }}
                  className="overflow-hidden"
                >
                  <div
                    className={`
                      mx-5 mt-4 rounded-xl
                      border px-4 py-3 text-xs
                      sm:mx-7
                      ${
                        isDark
                          ? "border-red-500/15 bg-red-500/[0.035] text-red-300/80"
                          : "border-red-200 bg-red-50 text-red-600"
                      }
                    `}
                  >
                    {error}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>


            {/* Messages */}

            <div className="flex-1 overflow-y-auto px-5 py-8 sm:px-7">

              {loadingConversation ? (

                <div className="flex h-full items-center justify-center">

                  <div className="flex flex-col items-center gap-4">

                    <LoaderCircle
                      size={19}
                      className="animate-spin text-violet-500"
                    />

                    <p
                      className={`
                        text-xs
                        ${
                          isDark
                            ? "text-white/25"
                            : "text-slate-400"
                        }
                      `}
                    >
                      Restoring conversation...
                    </p>

                  </div>

                </div>

              ) : messages.length === 0 ? (

                <EmptyChat
                  filename={
                    document?.filename
                  }
                  isDark={isDark}
                />

              ) : (

                <div className="mx-auto max-w-4xl space-y-8">

                  {messages.map(
                    (message) => (
                      <Message
                        key={message.id}
                        message={message}
                        isDark={isDark}
                      />
                    )
                  )}


                  {sending && (
                    <motion.div
                      initial={{
                        opacity: 0,
                        y: 8,
                      }}
                      animate={{
                        opacity: 1,
                        y: 0,
                      }}
                      className="flex gap-3"
                    >

                      <AuraAvatar
                        isDark={isDark}
                      />

                      <div
                        className={`
                          rounded-2xl
                          rounded-bl-md
                          border px-4 py-3
                          ${
                            isDark
                              ? "border-white/[0.07] bg-white/[0.025]"
                              : "border-slate-200 bg-white"
                          }
                        `}
                      >

                        <div className="flex items-center gap-2">

                          <span className="flex gap-1">

                            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-violet-500" />

                            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-violet-400 [animation-delay:150ms]" />

                            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-violet-300 [animation-delay:300ms]" />

                          </span>

                          <span
                            className={`
                              text-xs
                              ${
                                isDark
                                  ? "text-white/30"
                                  : "text-slate-400"
                              }
                            `}
                          >
                            AURA is reasoning
                          </span>

                        </div>

                      </div>

                    </motion.div>
                  )}


                  <div ref={messagesEndRef} />

                </div>

              )}

            </div>


            {/* Input */}

            <div className="shrink-0 px-5 pb-5 pt-2 sm:px-7 sm:pb-7">

              <div className="mx-auto max-w-4xl">

                <div
                  className={`
                    relative rounded-2xl
                    border p-2
                    backdrop-blur-2xl
                    transition-all duration-300
                    focus-within:border-violet-400/30
                    ${
                      isDark
                        ? `
                          border-white/[0.08]
                          bg-[#090b12]/90
                          shadow-[0_-10px_50px_rgba(0,0,0,0.18)]
                          focus-within:shadow-[0_-10px_60px_rgba(99,102,241,0.07)]
                        `
                        : `
                          border-slate-200
                          bg-white/95
                          shadow-[0_-10px_50px_rgba(15,23,42,0.07)]
                          focus-within:shadow-[0_-10px_60px_rgba(99,102,241,0.08)]
                        `
                    }
                  `}
                >

                  <div className="flex items-end gap-2">

                    <textarea
                      ref={textareaRef}
                      value={question}
                      onChange={(event) =>
                        setQuestion(
                          event.target.value
                        )
                      }
                      onKeyDown={handleKeyDown}
                      rows={1}
                      placeholder={
                        isReady
                          ? "Ask something about this document..."
                          : "Document is still processing..."
                      }
                      disabled={
                        !isReady ||
                        loadingConversation
                      }
                      className={`
                        max-h-40 min-h-[48px]
                        flex-1 resize-none
                        bg-transparent
                        px-3 py-3
                        text-sm leading-6
                        outline-none
                        disabled:cursor-not-allowed
                        disabled:opacity-40
                        ${
                          isDark
                            ? "text-white/85 placeholder:text-white/20"
                            : "text-slate-900 placeholder:text-slate-400"
                        }
                      `}
                    />


                    <button
                      type="button"
                      onClick={handleSend}
                      disabled={
                        !question.trim() ||
                        sending ||
                        loadingConversation ||
                        !isReady
                      }
                      className={`
                        flex h-10 w-10
                        shrink-0 items-center
                        justify-center
                        rounded-xl
                        bg-violet-500
                        text-white
                        shadow-[0_0_20px_rgba(139,92,246,0.18)]
                        transition-all duration-200
                        hover:bg-violet-400
                        hover:shadow-[0_0_28px_rgba(139,92,246,0.25)]
                        disabled:cursor-not-allowed
                        disabled:bg-slate-200
                        disabled:text-slate-400
                        disabled:shadow-none
                        ${
                          isDark
                            ? "disabled:bg-white/[0.05] disabled:text-white/20"
                            : ""
                        }
                      `}
                    >
                      {sending ? (
                        <LoaderCircle
                          size={17}
                          className="animate-spin"
                        />
                      ) : (
                        <ArrowUp size={17} />
                      )}
                    </button>

                  </div>


                  <div className="flex items-center justify-between px-3 pb-1 pt-1">

                    <span
                      className={`
                        text-[10px]
                        ${
                          isDark
                            ? "text-white/15"
                            : "text-slate-400"
                        }
                      `}
                    >
                      Enter to send · Shift + Enter for new line
                    </span>

                    <span
                      className={`
                        hidden text-[10px] sm:block
                        ${
                          isDark
                            ? "text-white/15"
                            : "text-slate-400"
                        }
                      `}
                    >
                      AURA · grounded in your document
                    </span>

                  </div>

                </div>

              </div>

            </div>

          </section>

        </div>
      </div>


      {/* =====================================================
          DELETE CONFIRMATION MODAL
      ===================================================== */}

      <AnimatePresence>
        {conversationToDelete && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className={`
              fixed inset-0 z-[100]
              flex items-center justify-center
              px-5 backdrop-blur-md
              ${
                isDark
                  ? "bg-black/60"
                  : "bg-slate-900/25"
              }
            `}
            onMouseDown={(event) => {
              if (
                event.target ===
                event.currentTarget
              ) {
                closeDeleteConversation();
              }
            }}
          >

            <motion.div
              initial={{
                opacity: 0,
                scale: 0.96,
                y: 8,
              }}
              animate={{
                opacity: 1,
                scale: 1,
                y: 0,
              }}
              exit={{
                opacity: 0,
                scale: 0.96,
                y: 8,
              }}
              transition={{
                duration: 0.2,
              }}
              className={`
                w-full max-w-md
                rounded-2xl
                border p-6
                shadow-2xl
                ${
                  isDark
                    ? `
                      border-white/[0.09]
                      bg-[#0b0d14]
                      shadow-[0_25px_100px_rgba(0,0,0,0.55)]
                    `
                    : `
                      border-slate-200
                      bg-white
                      shadow-[0_25px_100px_rgba(15,23,42,0.16)]
                    `
                }
              `}
            >

              <div className="flex items-start justify-between gap-4">

                <div>

                  <div
                    className="
                      flex h-10 w-10
                      items-center justify-center
                      rounded-xl
                      border border-red-400/10
                      bg-red-500/[0.07]
                    "
                  >
                    <Trash2
                      size={17}
                      className="text-red-500"
                    />
                  </div>

                  <h2
                    className={`
                      mt-5 text-base font-medium
                      ${
                        isDark
                          ? "text-white/85"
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
                          ? "text-white/35"
                          : "text-slate-500"
                      }
                    `}
                  >
                    This will permanently remove
                    this conversation from your
                    history.
                  </p>

                </div>


                <button
                  type="button"
                  onClick={closeDeleteConversation}
                  disabled={deletingConversation}
                  className={`
                    flex h-8 w-8
                    items-center justify-center
                    rounded-lg
                    transition
                    disabled:opacity-30
                    ${
                      isDark
                        ? "text-white/25 hover:bg-white/[0.04] hover:text-white/60"
                        : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    }
                  `}
                >
                  <X size={16} />
                </button>

              </div>


              <div
                className={`
                  mt-5 rounded-xl
                  border px-4 py-3
                  ${
                    isDark
                      ? "border-white/[0.05] bg-white/[0.02]"
                      : "border-slate-200 bg-slate-50"
                  }
                `}
              >
                <p
                  className={`
                    truncate text-xs font-medium
                    ${
                      isDark
                        ? "text-white/55"
                        : "text-slate-700"
                    }
                  `}
                >
                  {conversationToDelete.title ||
                    "Untitled conversation"}
                </p>

                <p
                  className={`
                    mt-1 text-[10px]
                    ${
                      isDark
                        ? "text-white/20"
                        : "text-slate-400"
                    }
                  `}
                >
                  Conversation #
                  {conversationToDelete.id}
                </p>
              </div>


              {deleteError && (
                <div
                  className={`
                    mt-4 rounded-xl
                    border px-4 py-3
                    text-xs leading-5
                    ${
                      isDark
                        ? "border-red-500/15 bg-red-500/[0.04] text-red-300/80"
                        : "border-red-200 bg-red-50 text-red-600"
                    }
                  `}
                >
                  {deleteError}
                </div>
              )}


              <div className="mt-6 flex justify-end gap-3">

                <button
                  type="button"
                  onClick={closeDeleteConversation}
                  disabled={deletingConversation}
                  className={`
                    rounded-xl
                    border px-4 py-2.5
                    text-xs font-medium
                    transition
                    disabled:cursor-not-allowed
                    disabled:opacity-30
                    ${
                      isDark
                        ? `
                          border-white/[0.07]
                          bg-white/[0.025]
                          text-white/45
                          hover:bg-white/[0.05]
                          hover:text-white/70
                        `
                        : `
                          border-slate-200
                          bg-slate-50
                          text-slate-500
                          hover:bg-slate-100
                          hover:text-slate-800
                        `
                    }
                  `}
                >
                  Cancel
                </button>


                <button
                  type="button"
                  onClick={handleDeleteConversation}
                  disabled={deletingConversation}
                  className="
                    flex items-center gap-2
                    rounded-xl
                    bg-red-500/90
                    px-4 py-2.5
                    text-xs font-medium
                    text-white
                    transition
                    hover:bg-red-500
                    disabled:cursor-not-allowed
                    disabled:opacity-50
                  "
                >

                  {deletingConversation ? (
                    <>
                      <LoaderCircle
                        size={14}
                        className="animate-spin"
                      />
                      Deleting...
                    </>
                  ) : (
                    <>
                      <Trash2 size={14} />
                      Delete
                    </>
                  )}

                </button>

              </div>

            </motion.div>

          </motion.div>
        )}
      </AnimatePresence>

    </PageShell>
  );
}


// =========================================================
// EMPTY CHAT
// =========================================================

function EmptyChat({
  filename,
  isDark,
}) {
  return (
    <div className="flex h-full items-center justify-center">

      <motion.div
        initial={{
          opacity: 0,
          y: 12,
        }}
        animate={{
          opacity: 1,
          y: 0,
        }}
        transition={{
          duration: 0.45,
        }}
        className="relative max-w-lg px-6 text-center"
      >

        <div
          className="
            pointer-events-none absolute
            left-1/2 top-1/2
            h-72 w-72
            -translate-x-1/2
            -translate-y-1/2
            rounded-full
            bg-violet-500/[0.045]
            blur-[100px]
          "
        />


        <div
          className={`
            relative mx-auto
            flex h-16 w-16
            items-center justify-center
            rounded-2xl
            border
            ${
              isDark
                ? "border-violet-400/10 bg-violet-500/[0.07] shadow-[0_0_50px_rgba(139,92,246,0.06)]"
                : "border-violet-200 bg-violet-50 shadow-[0_0_50px_rgba(139,92,246,0.08)]"
            }
          `}
        >
          <Bot
            size={27}
            className="text-violet-500"
          />
        </div>


        <div className="relative">

          <p
            className={`
              mt-6 text-[10px] font-medium
              uppercase tracking-[0.2em]
              ${
                isDark
                  ? "text-violet-300/50"
                  : "text-violet-600"
              }
            `}
          >
            Grounded knowledge
          </p>

          <h1
            className={`
              mt-2 text-2xl font-semibold
              tracking-tight
              ${
                isDark
                  ? "text-white/90"
                  : "text-slate-900"
              }
            `}
          >
            Ask AURA about your document
          </h1>

          <p
            className={`
              mt-3 text-sm leading-7
              ${
                isDark
                  ? "text-white/30"
                  : "text-slate-500"
              }
            `}
          >
            Ask questions about{" "}
            <span
              className={
                isDark
                  ? "text-white/55"
                  : "font-medium text-slate-700"
              }
            >
              {filename}
            </span>
            . AURA will retrieve relevant
            knowledge from the document and
            use it to answer.
          </p>

        </div>

      </motion.div>

    </div>
  );
}


// =========================================================
// AURA AVATAR
// =========================================================

function AuraAvatar({ isDark }) {
  return (
    <div
      className={`
        flex h-8 w-8
        shrink-0 items-center
        justify-center
        rounded-xl border
        ${
          isDark
            ? "border-violet-400/10 bg-violet-500/[0.07]"
            : "border-violet-200 bg-violet-50"
        }
      `}
    >
      <Bot
        size={15}
        className="text-violet-500"
      />
    </div>
  );
}


// =========================================================
// MESSAGE
// =========================================================

function Message({
  message,
  isDark,
}) {
  const isUser =
    message.role === "user";

  return (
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
      }}
      className={`flex gap-3 ${
        isUser
          ? "justify-end"
          : "justify-start"
      }`}
    >

      {!isUser && (
        <AuraAvatar
          isDark={isDark}
        />
      )}

      <div
        className={`
          max-w-[88%]
          ${
            isUser
              ? "rounded-2xl rounded-br-md bg-violet-500 px-4 py-3"
              : `
                rounded-2xl rounded-bl-md
                border px-5 py-4
                ${
                  isDark
                    ? "border-white/[0.07] bg-white/[0.025]"
                    : "border-slate-200 bg-white"
                }
              `
          }
        `}
      >

        {message.quiz?.length ? <Practice questions={message.quiz}/> : <p
          className={`
            whitespace-pre-wrap
            text-sm leading-7
            ${
              isUser
                ? "text-white"
                : isDark
                  ? "text-white/80"
                  : "text-slate-700"
            }
          `}
        >
          {message.content}
        </p>}


        {!isUser &&
          message.sources?.length > 0 && (
            <Sources
              sources={message.sources}
              isDark={isDark}
            />
          )}

      </div>


      {isUser && (
        <div
          className={`
            flex h-8 w-8
            shrink-0 items-center
            justify-center
            rounded-xl border
            ${
              isDark
                ? "border-white/[0.06] bg-white/[0.035]"
                : "border-slate-200 bg-slate-50"
            }
          `}
        >
          <User
            size={15}
            className={
              isDark
                ? "text-white/40"
                : "text-slate-400"
            }
          />
        </div>
      )}

    </motion.div>
  );
}


// =========================================================
// SOURCES
// =========================================================

function Sources({
  sources,
  isDark,
}) {
  const [open, setOpen] =
    useState(false);

  return (
    <div
      className={`
        mt-4 border-t pt-3
        ${
          isDark
            ? "border-white/[0.06]"
            : "border-slate-200"
        }
      `}
    >

      <button
        type="button"
        onClick={() =>
          setOpen(
            (previous) => !previous
          )
        }
        className={`
          flex w-full
          items-center justify-between
          text-[11px]
          transition
          ${
            isDark
              ? "text-white/25 hover:text-white/50"
              : "text-slate-400 hover:text-slate-600"
          }
        `}
      >

        <span className="flex items-center gap-2">

          <CheckCircle2
            size={12}
            className="text-emerald-500"
          />

          {sources.length} retrieved source
          {sources.length !== 1
            ? "s"
            : ""}

        </span>


        <ChevronDown
          size={13}
          className={`
            transition-transform duration-200
            ${
              open
                ? "rotate-180"
                : ""
            }
          `}
        />

      </button>


      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{
              opacity: 0,
              height: 0,
            }}
            animate={{
              opacity: 1,
              height: "auto",
            }}
            exit={{
              opacity: 0,
              height: 0,
            }}
            className="overflow-hidden"
          >

            <div className="mt-3 space-y-2">

              {sources.map(
                (source) => (
                  <div
                    key={`${source.document_id}-${source.chunk_id}`}
                    className={`
                      rounded-xl
                      border p-3
                      ${
                        isDark
                          ? "border-white/[0.05] bg-black/15"
                          : "border-slate-200 bg-slate-50"
                      }
                    `}
                  >

                    <div className="flex items-center justify-between gap-3">

                      <p
                        className={`
                          truncate text-[11px]
                          font-medium
                          ${
                            isDark
                              ? "text-white/45"
                              : "text-slate-600"
                          }
                        `}
                      >
                        {source.filename}
                      </p>

                      <span className="shrink-0 text-[10px] text-violet-500">
                        {(source.score * 100).toFixed(1)}%
                      </span>

                    </div>


                    <p
                      className={`
                        mt-2 line-clamp-4
                        text-[11px] leading-5
                        ${
                          isDark
                            ? "text-white/25"
                            : "text-slate-500"
                        }
                      `}
                    >
                      {source.content}
                    </p>

                  </div>
                )
              )}

            </div>

          </motion.div>
        )}
      </AnimatePresence>

    </div>
  );
}


export default Chat;