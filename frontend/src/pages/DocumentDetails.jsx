import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { useTheme } from "../context/ThemeContext";
import {
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  FileText,
  HardDrive,
  LoaderCircle,
  MessageSquare,
  AlertCircle,
} from "lucide-react";

import Sidebar from "../components/layout/Sidebar";
import Topbar from "../components/layout/Topbar";
import AuraBackground from "../components/ui/AuraBackground";

import { getDocument } from "../api/documents";

function DocumentDetails() {
  const { isDark } = useTheme();
  const { documentId } = useParams();
  const navigate = useNavigate();

  const [document, setDocument] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadDocument();
  }, [documentId]);

  async function loadDocument() {
    try {
      setLoading(true);
      setError("");

      const data = await getDocument(documentId);

      setDocument(data);
    } catch (err) {
      console.error("DOCUMENT DETAILS ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to load document"
      );
    } finally {
      setLoading(false);
    }
  }

  function formatFileSize(bytes) {
    if (!bytes) {
      return "0 B";
    }

    const units = [
      "B",
      "KB",
      "MB",
      "GB",
    ];

    let size = bytes;
    let unitIndex = 0;

    while (
      size >= 1024 &&
      unitIndex < units.length - 1
    ) {
      size /= 1024;
      unitIndex++;
    }

    return `${size.toFixed(2)} ${units[unitIndex]}`;
  }

  function getStatusConfig(status) {
    switch (status?.toLowerCase()) {
      case "pending":
        return {
          label: "Pending",
          text: "text-amber-300",
          dot: "bg-amber-400",
          icon: Clock3,
          description:
            "Your document is waiting to be processed.",
        };

      case "processing":
        return {
          label: "Processing",
          text: "text-blue-300",
          dot: "bg-blue-400",
          icon: LoaderCircle,
          description:
            "AURA is processing this document and preparing it for retrieval.",
        };

      case "completed":
        return {
          label: "Ready",
          text: "text-emerald-300",
          dot: "bg-emerald-400",
          icon: CheckCircle2,
          description:
            "This document has been processed and is ready to chat with.",
        };

      case "failed":
        return {
          label: "Failed",
          text: "text-red-300",
          dot: "bg-red-400",
          icon: AlertCircle,
          description:
            "AURA could not finish processing this document.",
        };

      default:
        return {
          label: status || "Unknown",
          text: "text-white/50",
          dot: "bg-white/30",
          icon: Clock3,
          description:
            "The document status is currently unavailable.",
        };
    }
  }

  if (loading) {
    return (
      <div className={isDark ? "min-h-screen bg-[#05060a] text-white" : "min-h-screen bg-[#f6f7fb] text-slate-900"}>
        <AuraBackground />
        <Sidebar />
        <Topbar />

        <main className="relative min-h-screen pt-16 md:ml-64">
          <div className="flex min-h-[calc(100vh-64px)] items-center justify-center">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex flex-col items-center gap-4"
            >
              <div className={`flex h-11 w-11 items-center justify-center rounded-xl border ${isDark ? "border-violet-400/10 bg-violet-500/[0.06]" : "border-violet-200 bg-violet-50"}`}>
                <LoaderCircle
                  size={19}
                  className="animate-spin text-violet-300"
                />
              </div>

              <p className={isDark ? "text-sm text-white/30" : "text-sm text-slate-500"}>
                Loading document...
              </p>
            </motion.div>
          </div>
        </main>
      </div>
    );
  }

  if (error) {
    return (
      <div className={isDark ? "min-h-screen bg-[#05060a] text-white" : "min-h-screen bg-[#f6f7fb] text-slate-900"}>
        <AuraBackground />
        <Sidebar />
        <Topbar />

        <main className="relative min-h-screen pt-16 md:ml-64">
          <div className="mx-auto max-w-5xl px-5 py-8 sm:px-8 md:px-10">
            <button
              type="button"
              onClick={() =>
                navigate("/app/documents")
              }
              className="
                group flex items-center gap-2
                text-sm text-white/35
                transition-colors hover:text-white/80
              "
            >
              <ArrowLeft
                size={16}
                className="transition-transform duration-200 group-hover:-translate-x-1"
              />
              Back to Documents
            </button>

            <motion.div
              initial={{
                opacity: 0,
                y: 10,
              }}
              animate={{
                opacity: 1,
                y: 0,
              }}
              className="
                mx-auto mt-20 max-w-lg
                rounded-2xl border
                border-red-500/15
                bg-red-500/[0.035]
                p-8 text-center
              "
            >
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-red-500/[0.08]">
                <AlertCircle
                  size={20}
                  className="text-red-400"
                />
              </div>

              <p className={isDark ? "mt-4 text-sm text-red-300/80" : "mt-4 text-sm text-red-600"}>
                {error}
              </p>
            </motion.div>
          </div>
        </main>
      </div>
    );
  }

  if (!document) {
    return null;
  }

  const status =
    document.status?.toLowerCase();

  const statusConfig =
    getStatusConfig(document.status);

  const StatusIcon = statusConfig.icon;

  const isReady = status === "completed";

  return (
    <div className={isDark ? "min-h-screen bg-[#05060a] text-white" : "min-h-screen bg-[#f6f7fb] text-slate-900"}>
      <AuraBackground />

      <Sidebar />
      <Topbar />

      <main className="relative min-h-screen pt-16 md:ml-64">
        <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8 md:px-10 md:py-10">

          {/* Back */}
          <motion.button
            type="button"
            initial={{
              opacity: 0,
              x: -6,
            }}
            animate={{
              opacity: 1,
              x: 0,
            }}
            onClick={() =>
              navigate("/app/documents")
            }
            className="
              group flex items-center gap-2
              text-sm text-white/35
              transition-colors
              hover:text-white/75
            "
          >
            <ArrowLeft
              size={16}
              className="
                transition-transform duration-200
                group-hover:-translate-x-1
              "
            />

            Back to Documents
          </motion.button>

          {/* Document identity */}
          <motion.section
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
              ease: [0.22, 1, 0.36, 1],
            }}
            className={`relative mt-8 overflow-hidden rounded-2xl border ${isDark ? "border-white/[0.07] bg-white/[0.018]" : "border-slate-200 bg-white/80 shadow-sm"}`}
          >
            {/* Ambient glow */}
            <div className="pointer-events-none absolute -left-20 -top-28 h-64 w-64 rounded-full bg-violet-500/[0.07] blur-[90px]" />

            <div className="relative flex flex-col gap-6 p-6 sm:p-8 md:flex-row md:items-center md:justify-between">
              <div className="flex min-w-0 items-center gap-4">
                <div className="
                  flex h-14 w-14 shrink-0
                  items-center justify-center
                  rounded-2xl border
                  border-violet-400/10
                  bg-violet-500/[0.07]
                ">
                  <FileText
                    size={25}
                    className="text-violet-300"
                  />
                </div>

                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className={isDark ? "text-[10px] font-medium uppercase tracking-[0.18em] text-violet-300/60" : "text-[10px] font-medium uppercase tracking-[0.18em] text-violet-600/70"}>
                      Knowledge source
                    </span>
                  </div>

                  <h1 className={`mt-1 break-words text-xl font-semibold tracking-tight sm:text-2xl ${isDark ? "text-white/90" : "text-slate-900"}`}>
                    {document.filename}
                  </h1>

                  <p className={isDark ? "mt-1 text-xs text-white/25" : "mt-1 text-xs text-slate-400"}>
                    Document #{document.id}
                  </p>
                </div>
              </div>

              {/* Status */}
              <div
                className={`
                  inline-flex shrink-0 items-center gap-2
                  self-start rounded-full
                  border border-white/[0.07]
                  bg-white/[0.025]
                  px-3 py-1.5
                  text-xs font-medium
                  ${statusConfig.text}
                  md:self-center
                `}
              >
                {status === "pending" ||
                status === "processing" ? (
                  <LoaderCircle
                    size={12}
                    className="animate-spin"
                  />
                ) : (
                  <span
                    className={`
                      h-1.5 w-1.5 rounded-full
                      ${statusConfig.dot}
                    `}
                  />
                )}

                {statusConfig.label}
              </div>
            </div>
          </motion.section>

          {/* Information */}
          <div className="mt-5 grid gap-5 lg:grid-cols-[1fr_0.9fr]">

            {/* Processing */}
            <motion.section
              initial={{
                opacity: 0,
                y: 10,
              }}
              animate={{
                opacity: 1,
                y: 0,
              }}
              transition={{
                duration: 0.4,
                delay: 0.08,
              }}
              className={`rounded-2xl border p-6 sm:p-7 ${isDark ? "border-white/[0.07] bg-white/[0.018]" : "border-slate-200 bg-white/80 shadow-sm"}`}
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className={isDark ? "text-[10px] font-medium uppercase tracking-[0.18em] text-white/25" : "text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400"}>
                    Processing state
                  </p>

                  <h2 className={`mt-1.5 text-base font-medium ${isDark ? "text-white/80" : "text-slate-800"}`}>
                    Document readiness
                  </h2>
                </div>

                <div className="
                  flex h-9 w-9
                  items-center justify-center
                  rounded-xl bg-white/[0.035]
                ">
                  <StatusIcon
                    size={17}
                    className={`
                      ${statusConfig.text}
                      ${
                        status === "processing" ||
                        status === "pending"
                          ? "animate-spin"
                          : ""
                      }
                    `}
                  />
                </div>
              </div>

              <div className="mt-7">
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full ${statusConfig.dot}`}
                  />

                  <span
                    className={`text-sm font-medium ${statusConfig.text}`}
                  >
                    {statusConfig.label}
                  </span>
                </div>

                <p className={`mt-3 max-w-lg text-sm leading-6 ${isDark ? "text-white/35" : "text-slate-500"}`}>
                  {statusConfig.description}
                </p>
              </div>

              {document.error_message && (
                <div className="
                  mt-6 rounded-xl
                  border border-red-500/15
                  bg-red-500/[0.035]
                  p-4
                ">
                  <div className="flex items-center gap-2">
                    <AlertCircle
                      size={14}
                      className="text-red-400"
                    />

                    <p className="text-[10px] font-medium uppercase tracking-[0.16em] text-red-400/80">
                      Processing error
                    </p>
                  </div>

                  <p className={`mt-2 text-sm leading-6 ${isDark ? "text-white/45" : "text-slate-600"}`}>
                    {document.error_message}
                  </p>
                </div>
              )}
            </motion.section>

            {/* File information */}
            <motion.section
              initial={{
                opacity: 0,
                y: 10,
              }}
              animate={{
                opacity: 1,
                y: 0,
              }}
              transition={{
                duration: 0.4,
                delay: 0.14,
              }}
              className={`rounded-2xl border p-6 sm:p-7 ${isDark ? "border-white/[0.07] bg-white/[0.018]" : "border-slate-200 bg-white/80 shadow-sm"}`}
            >
              <div className="flex items-center gap-3">
                <div className="
                  flex h-9 w-9
                  items-center justify-center
                  rounded-xl bg-white/[0.035]
                ">
                  <HardDrive
                    size={16}
                    className="text-white/40"
                  />
                </div>

                <div>
                  <p className={isDark ? "text-[10px] font-medium uppercase tracking-[0.18em] text-white/25" : "text-[10px] font-medium uppercase tracking-[0.18em] text-slate-400"}>
                    Metadata
                  </p>

                  <h2 className="mt-1 text-base font-medium text-white/80">
                    File information
                  </h2>
                </div>
              </div>

              <div className={`mt-7 divide-y ${isDark ? "divide-white/[0.05]" : "divide-slate-100"}`}>
                <div className="flex items-center justify-between gap-4 py-3 first:pt-0">
                  <span className={isDark ? "text-xs text-white/25" : "text-xs text-slate-400"}>
                    Type
                  </span>

                  <span className={`text-right text-sm ${isDark ? "text-white/60" : "text-slate-600"}`}>
                    {document.file_type}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-4 py-3">
                  <span className={isDark ? "text-xs text-white/25" : "text-xs text-slate-400"}>
                    Size
                  </span>

                  <span className={`text-right text-sm ${isDark ? "text-white/60" : "text-slate-600"}`}>
                    {formatFileSize(
                      document.file_size
                    )}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-4 py-3 last:pb-0">
                  <span className={isDark ? "text-xs text-white/25" : "text-xs text-slate-400"}>
                    Uploaded
                  </span>

                  <span className={`text-right text-sm ${isDark ? "text-white/60" : "text-slate-600"}`}>
                    {new Date(
                      document.created_at
                    ).toLocaleString()}
                  </span>
                </div>
              </div>
            </motion.section>
          </div>

          {/* Chat CTA */}
          <motion.section
            initial={{
              opacity: 0,
              y: 10,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            transition={{
              duration: 0.4,
              delay: 0.2,
            }}
            className="
              relative mt-5 overflow-hidden
              rounded-2xl border
              border-violet-400/[0.13]
              bg-violet-500/[0.035]
            "
          >
            <div className="
              pointer-events-none absolute
              -right-20 -top-24
              h-64 w-64 rounded-full
              bg-violet-500/[0.07]
              blur-[90px]
            " />

            <div className="
              relative flex flex-col
              gap-6 p-6
              sm:p-7
              md:flex-row
              md:items-center
              md:justify-between
            ">
              <div className="flex items-start gap-4">
                <div className="
                  flex h-11 w-11
                  shrink-0 items-center
                  justify-center rounded-xl
                  border border-violet-400/10
                  bg-violet-500/[0.08]
                ">
                  <MessageSquare
                    size={19}
                    className="text-violet-300"
                  />
                </div>

                <div>
                  <p className={isDark ? "text-[10px] font-medium uppercase tracking-[0.18em] text-violet-300/60" : "text-[10px] font-medium uppercase tracking-[0.18em] text-violet-600/70"}>
                    AURA retrieval
                  </p>

                  <h2 className={`mt-1.5 text-base font-medium ${isDark ? "text-white/85" : "text-slate-900"}`}>
                    Explore this knowledge
                  </h2>

                  <p className={`mt-2 max-w-xl text-sm leading-6 ${isDark ? "text-white/35" : "text-slate-600"}`}>
                    Ask questions and retrieve
                    information from this document
                    using AURA's knowledge system.
                  </p>
                </div>
              </div>

              <motion.button
                type="button"
                disabled={!isReady}
                whileHover={
                  isReady
                    ? {
                        y: -2,
                      }
                    : {}
                }
                whileTap={
                  isReady
                    ? {
                        scale: 0.98,
                      }
                    : {}
                }
                onClick={() =>
                  navigate(
                    `/app/documents/${document.id}/chat`
                  )
                }
                className="
                  group flex shrink-0
                  items-center justify-center
                  gap-2 rounded-xl
                  border border-violet-400/20
                  bg-violet-500/10
                  px-5 py-3
                  text-sm font-medium
                  text-violet-100
                  transition-all duration-300
                  hover:border-violet-400/35
                  hover:bg-violet-500/15
                  disabled:cursor-not-allowed
                  disabled:border-white/[0.06]
                  disabled:bg-white/[0.025]
                  disabled:text-white/25
                "
              >
                {isReady
                  ? "Open Chat"
                  : "Processing..."}

                {isReady && (
                  <ArrowUpRight
                    size={15}
                    className="
                      transition-transform duration-200
                      group-hover:-translate-y-0.5
                      group-hover:translate-x-0.5
                    "
                  />
                )}
              </motion.button>
            </div>
          </motion.section>
        </div>
      </main>
    </div>
  );
}

export default DocumentDetails;