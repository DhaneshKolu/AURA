import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  FileText,
  Upload,
  Search,
  LoaderCircle,
  AlertCircle,
  ArrowUpRight,
  Files,
  CheckCircle2,
  Trash2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import PageShell from "../components/ui/PageShell";
import { useTheme } from "../context/ThemeContext";

import {
  uploadDocument,
  getDocuments,
  getDocument,
  deleteDocument,
} from "../api/documents";

function Documents() {
  const navigate = useNavigate();
  const { isDark } = useTheme();

  const fileInputRef = useRef(null);
  const pollingRefs = useRef({});

  const [documents, setDocuments] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [search, setSearch] = useState("");

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const [error, setError] = useState("");

  const [documentToDelete, setDocumentToDelete] =
    useState(null);
  const [deletingDocument, setDeletingDocument] =
    useState(false);
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    loadDocuments();

    return () => {
      Object.values(pollingRefs.current).forEach(
        (interval) => clearInterval(interval)
      );
    };
  }, []);

  async function loadDocuments() {
    try {
      setLoading(true);
      setError("");

      const data = await getDocuments();

      setDocuments(data);

      data.forEach((document) => {
        const status = document.status?.toLowerCase();

        if (
          status === "pending" ||
          status === "processing"
        ) {
          startPolling(document.id);
        }
      });
    } catch (err) {
      console.error("DOCUMENT LOAD ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to load documents."
      );
    } finally {
      setLoading(false);
    }
  }

  function startPolling(documentId) {
    if (pollingRefs.current[documentId]) {
      return;
    }

    const interval = setInterval(async () => {
      try {
        const updatedDocument =
          await getDocument(documentId);

        setDocuments((previous) =>
          previous.map((document) =>
            document.id === documentId
              ? updatedDocument
              : document
          )
        );

        const status =
          updatedDocument.status?.toLowerCase();

        if (
          status === "completed" ||
          status === "failed"
        ) {
          clearInterval(interval);
          delete pollingRefs.current[documentId];
        }
      } catch (err) {
        console.error(
          `Polling failed for document ${documentId}:`,
          err
        );

        clearInterval(interval);
        delete pollingRefs.current[documentId];
      }
    }, 2000);

    pollingRefs.current[documentId] = interval;
  }

  function openFilePicker() {
    fileInputRef.current?.click();
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0];

    if (!file) {
      return;
    }

    setSelectedFile(file);
    setError("");

    handleUpload(file);
  }

  async function handleUpload(file) {
    try {
      setUploading(true);
      setError("");

      const document = await uploadDocument(file);

      setDocuments((previous) => [
        document,
        ...previous,
      ]);

      setSelectedFile(null);

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

      startPolling(document.id);
    } catch (err) {
      console.error("UPLOAD ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to upload document."
      );
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteDocument() {
    if (!documentToDelete) {
      return;
    }

    try {
      setDeletingDocument(true);
      setDeleteError("");

      await deleteDocument(documentToDelete.id);

      if (
        pollingRefs.current[documentToDelete.id]
      ) {
        clearInterval(
          pollingRefs.current[
            documentToDelete.id
          ]
        );

        delete pollingRefs.current[
          documentToDelete.id
        ];
      }

      setDocuments((previous) =>
        previous.filter(
          (document) =>
            document.id !== documentToDelete.id
        )
      );

      setDocumentToDelete(null);
    } catch (err) {
      console.error(
        "DELETE DOCUMENT ERROR:",
        err
      );

      setDeleteError(
        err.response?.data?.detail ||
          "Failed to delete document."
      );
    } finally {
      setDeletingDocument(false);
    }
  }

  function getStatusStyle(status) {
    switch (status?.toLowerCase()) {
      case "pending":
        return {
          dot: "bg-amber-400",
          text: isDark
            ? "text-amber-300"
            : "text-amber-600",
          label: "Pending",
        };

      case "processing":
        return {
          dot: "bg-blue-400",
          text: isDark
            ? "text-blue-300"
            : "text-blue-600",
          label: "Processing",
        };

      case "completed":
        return {
          dot: "bg-emerald-400",
          text: isDark
            ? "text-emerald-300"
            : "text-emerald-600",
          label: "Ready",
        };

      case "failed":
        return {
          dot: "bg-red-400",
          text: isDark
            ? "text-red-300"
            : "text-red-600",
          label: "Failed",
        };

      default:
        return {
          dot: isDark
            ? "bg-white/30"
            : "bg-slate-300",
          text: isDark
            ? "text-white/40"
            : "text-slate-400",
          label: status || "Unknown",
        };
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
    let index = 0;

    while (
      size >= 1024 &&
      index < units.length - 1
    ) {
      size /= 1024;
      index++;
    }

    return `${size.toFixed(1)} ${units[index]}`;
  }

  const filteredDocuments = documents.filter(
    (document) =>
      document.filename
        .toLowerCase()
        .includes(search.toLowerCase())
  );

  const completedCount = documents.filter(
    (document) =>
      document.status?.toLowerCase() ===
      "completed"
  ).length;

  const processingCount = documents.filter(
    (document) => {
      const status =
        document.status?.toLowerCase();

      return (
        status === "pending" ||
        status === "processing"
      );
    }
  ).length;

  return (
    <PageShell>
      <div className="mx-auto max-w-7xl px-5 py-8 sm:px-8 md:px-10 md:py-10">

        {/* Hidden file input */}
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          onChange={handleFileChange}
        />

        {/* Header */}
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
            duration: 0.45,
            ease: [0.22, 1, 0.36, 1],
          }}
          className="
            flex flex-col gap-7
            lg:flex-row lg:items-end
            lg:justify-between
          "
        >
          <div>
            <div className="mb-4 flex items-center gap-2">
              <div
                className={`
                  flex h-7 w-7 items-center
                  justify-center rounded-lg border
                  ${
                    isDark
                      ? "border-violet-400/10 bg-violet-500/10"
                      : "border-violet-200 bg-violet-50"
                  }
                `}
              >
                <Files
                  size={14}
                  className="text-violet-500"
                />
              </div>

              <span
                className={`
                  text-xs font-medium uppercase
                  tracking-[0.18em]
                  ${
                    isDark
                      ? "text-violet-300/70"
                      : "text-violet-600"
                  }
                `}
              >
                Knowledge
              </span>
            </div>

            <h1
              className={`
                text-3xl font-semibold
                tracking-tight sm:text-4xl
                ${
                  isDark
                    ? "text-white"
                    : "text-slate-900"
                }
              `}
            >
              Your knowledge base
            </h1>

            <p
              className={`
                mt-3 max-w-2xl
                text-sm leading-6
                ${
                  isDark
                    ? "text-white/40"
                    : "text-slate-500"
                }
              `}
            >
              Everything you give AURA becomes
              part of the knowledge it can retrieve,
              understand, and reason over.
            </p>
          </div>

          <motion.button
            type="button"
            onClick={openFilePicker}
            disabled={uploading}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.98 }}
            className="
              group relative flex shrink-0
              items-center justify-center gap-2.5
              overflow-hidden rounded-xl
              border border-violet-400/20
              bg-violet-500/10 px-5 py-3
              text-sm font-medium
              text-violet-600
              shadow-[0_0_35px_rgba(139,92,246,0.06)]
              transition-all duration-300
              hover:border-violet-400/35
              hover:bg-violet-500/15
              hover:shadow-[0_0_45px_rgba(139,92,246,0.12)]
              disabled:cursor-not-allowed
              disabled:opacity-50
              dark:text-violet-100
            "
          >
            <span
              className="
                absolute inset-0
                -translate-x-full
                bg-gradient-to-r
                from-transparent
                via-white/[0.06]
                to-transparent
                transition-transform
                duration-700
                group-hover:translate-x-full
              "
            />

            {uploading ? (
              <LoaderCircle
                size={17}
                className="relative animate-spin"
              />
            ) : (
              <Upload
                size={17}
                className="relative"
              />
            )}

            <span className="relative">
              {uploading
                ? "Uploading..."
                : "Add knowledge"}
            </span>
          </motion.button>
        </motion.section>

        {/* Stats */}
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
            duration: 0.4,
            delay: 0.08,
          }}
          className={`
            mt-8 grid grid-cols-2 gap-px
            overflow-hidden rounded-2xl
            border sm:grid-cols-3
            ${
              isDark
                ? "border-white/[0.07] bg-white/[0.06]"
                : "border-slate-200 bg-slate-200"
            }
          `}
        >
          <div
            className={`
              px-5 py-4
              ${
                isDark
                  ? "bg-[#080a10]/80"
                  : "bg-white"
              }
            `}
          >
            <p
              className={`
                text-[11px] uppercase
                tracking-[0.16em]
                ${
                  isDark
                    ? "text-white/25"
                    : "text-slate-400"
                }
              `}
            >
              Documents
            </p>

            <p
              className={`
                mt-1.5 text-xl font-semibold
                ${
                  isDark
                    ? "text-white/90"
                    : "text-slate-900"
                }
              `}
            >
              {documents.length}
            </p>
          </div>

          <div
            className={`
              px-5 py-4
              ${
                isDark
                  ? "bg-[#080a10]/80"
                  : "bg-white"
              }
            `}
          >
            <p
              className={`
                text-[11px] uppercase
                tracking-[0.16em]
                ${
                  isDark
                    ? "text-white/25"
                    : "text-slate-400"
                }
              `}
            >
              Ready
            </p>

            <p className="mt-1.5 text-xl font-semibold text-emerald-500">
              {completedCount}
            </p>
          </div>

          <div
            className={`
              col-span-2 px-5 py-4
              sm:col-span-1
              ${
                isDark
                  ? "bg-[#080a10]/80"
                  : "bg-white"
              }
            `}
          >
            <p
              className={`
                text-[11px] uppercase
                tracking-[0.16em]
                ${
                  isDark
                    ? "text-white/25"
                    : "text-slate-400"
                }
              `}
            >
              Processing
            </p>

            <p className="mt-1.5 text-xl font-semibold text-blue-500">
              {processingCount}
            </p>
          </div>
        </motion.div>

        {/* Error */}
        {error && (
          <motion.div
            initial={{
              opacity: 0,
              y: 8,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            className="
              mt-6 flex items-center gap-3
              rounded-xl
              border border-red-500/15
              bg-red-500/[0.04]
              px-4 py-3
            "
          >
            <AlertCircle
              size={17}
              className="shrink-0 text-red-400"
            />

            <p
              className={`
                text-sm
                ${
                  isDark
                    ? "text-red-300/80"
                    : "text-red-600"
                }
              `}
            >
              {error}
            </p>
          </motion.div>
        )}

        {/* Search */}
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
            duration: 0.4,
            delay: 0.12,
          }}
          className="
            mt-8 flex flex-col gap-4
            sm:flex-row sm:items-center
            sm:justify-between
          "
        >
          <div className="relative w-full sm:max-w-md">
            <Search
              size={17}
              className={`
                pointer-events-none
                absolute left-4 top-1/2
                -translate-y-1/2
                ${
                  isDark
                    ? "text-white/25"
                    : "text-slate-400"
                }
              `}
            />

            <input
              type="text"
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
              placeholder="Search your knowledge..."
              className={`
                h-11 w-full rounded-xl
                border pl-11 pr-4 text-sm
                outline-none backdrop-blur-xl
                transition-all duration-200
                focus:border-violet-400/30
                ${
                  isDark
                    ? `
                      border-white/[0.07]
                      bg-white/[0.025]
                      text-white
                      placeholder:text-white/20
                      focus:bg-white/[0.035]
                    `
                    : `
                      border-slate-200
                      bg-white
                      text-slate-900
                      placeholder:text-slate-400
                      focus:bg-white
                      shadow-sm
                    `
                }
              `}
            />
          </div>

          {documents.length > 0 && (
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
              {filteredDocuments.length}{" "}
              {filteredDocuments.length === 1
                ? "document"
                : "documents"}
            </p>
          )}
        </motion.div>

        {/* Loading */}
        {loading && (
          <div
            className={`
              mt-8 flex min-h-[340px]
              items-center justify-center
              rounded-2xl border
              ${
                isDark
                  ? "border-white/[0.07] bg-white/[0.015]"
                  : "border-slate-200 bg-white"
              }
            `}
          >
            <div className="flex flex-col items-center gap-4">
              <div
                className={`
                  flex h-10 w-10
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
                Loading your knowledge...
              </p>
            </div>
          </div>
        )}

        {/* Empty */}
        {!loading && documents.length === 0 && (
          <motion.div
            initial={{
              opacity: 0,
              y: 10,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            transition={{
              duration: 0.45,
            }}
            className={`
              relative mt-8 overflow-hidden
              rounded-2xl border
              px-6 py-20 text-center
              ${
                isDark
                  ? "border-white/[0.07] bg-white/[0.015]"
                  : "border-slate-200 bg-white"
              }
            `}
          >
            <div
              className="
                pointer-events-none
                absolute left-1/2 top-0
                h-40 w-72
                -translate-x-1/2
                rounded-full
                bg-violet-500/[0.05]
                blur-[80px]
              "
            />

            <div
              className={`
                relative mx-auto flex
                h-14 w-14 items-center
                justify-center rounded-2xl
                border
                ${
                  isDark
                    ? "border-violet-400/10 bg-violet-500/[0.07]"
                    : "border-violet-200 bg-violet-50"
                }
              `}
            >
              <FileText
                size={23}
                className="text-violet-500"
              />
            </div>

            <h2
              className={`
                relative mt-6
                text-lg font-medium
                ${
                  isDark
                    ? "text-white/90"
                    : "text-slate-900"
                }
              `}
            >
              Nothing here yet
            </h2>

            <p
              className={`
                relative mx-auto mt-2
                max-w-md text-sm
                leading-6
                ${
                  isDark
                    ? "text-white/35"
                    : "text-slate-500"
                }
              `}
            >
              Upload your first document and
              start building the knowledge layer
              behind AURA.
            </p>

            <button
              type="button"
              onClick={openFilePicker}
              className={`
                relative mt-7 inline-flex
                items-center gap-2
                rounded-xl border
                px-4 py-2.5 text-sm
                transition-all duration-200
                ${
                  isDark
                    ? `
                      border-white/[0.08]
                      bg-white/[0.035]
                      text-white/65
                      hover:border-violet-400/20
                      hover:bg-violet-500/[0.06]
                      hover:text-white
                    `
                    : `
                      border-slate-200
                      bg-slate-50
                      text-slate-600
                      hover:border-violet-300
                      hover:bg-violet-50
                      hover:text-violet-700
                    `
                }
              `}
            >
              <Upload size={15} />
              Upload your first document
            </button>
          </motion.div>
        )}

        {/* No search results */}
        {!loading &&
          documents.length > 0 &&
          filteredDocuments.length === 0 && (
            <motion.div
              initial={{
                opacity: 0,
              }}
              animate={{
                opacity: 1,
              }}
              className={`
                mt-8 flex min-h-[280px]
                flex-col items-center
                justify-center rounded-2xl border
                ${
                  isDark
                    ? "border-white/[0.07] bg-white/[0.015]"
                    : "border-slate-200 bg-white"
                }
              `}
            >
              <Search
                size={22}
                className={
                  isDark
                    ? "text-white/20"
                    : "text-slate-300"
                }
              />

              <p
                className={`
                  mt-4 text-sm
                  ${
                    isDark
                      ? "text-white/40"
                      : "text-slate-500"
                  }
                `}
              >
                No documents match your search.
              </p>

              <button
                type="button"
                onClick={() => setSearch("")}
                className="mt-3 text-xs text-violet-500 transition hover:text-violet-600"
              >
                Clear search
              </button>
            </motion.div>
          )}

        {/* Documents */}
        {!loading &&
          filteredDocuments.length > 0 && (
            <motion.div
              initial={{
                opacity: 0,
              }}
              animate={{
                opacity: 1,
              }}
              transition={{
                duration: 0.4,
              }}
              className={`
                mt-8 overflow-hidden
                rounded-2xl border
                ${
                  isDark
                    ? "border-white/[0.07] bg-white/[0.012]"
                    : "border-slate-200 bg-white"
                }
              `}
            >
              <div
                className={`
                  divide-y
                  ${
                    isDark
                      ? "divide-white/[0.055]"
                      : "divide-slate-100"
                  }
                `}
              >
                {filteredDocuments.map(
                  (document, index) => {
                    const status =
                      document.status?.toLowerCase();

                    const statusStyle =
                      getStatusStyle(
                        document.status
                      );

                    return (
                      <motion.div
                        key={document.id}
                        initial={{
                          opacity: 0,
                        }}
                        animate={{
                          opacity: 1,
                        }}
                        transition={{
                          duration: 0.3,
                          delay: index * 0.035,
                        }}
                        className={`
                          group flex w-full
                          items-center gap-4
                          px-4 py-4
                          transition-all
                          duration-200
                          sm:px-5
                          ${
                            isDark
                              ? "hover:bg-white/[0.025]"
                              : "hover:bg-slate-50"
                          }
                        `}
                      >
                        {/* Main */}
                        <button
                          type="button"
                          onClick={() =>
                            navigate(
                              `/app/documents/${document.id}`
                            )
                          }
                          className="
                            flex min-w-0 flex-1
                            items-center gap-4
                            text-left
                          "
                        >
                          <div
                            className={`
                              flex h-10 w-10
                              shrink-0 items-center
                              justify-center
                              rounded-xl border
                              transition-all
                              duration-200
                              ${
                                isDark
                                  ? "border-white/[0.06] bg-violet-500/[0.06]"
                                  : "border-violet-100 bg-violet-50"
                              }
                              group-hover:border-violet-400/20
                              group-hover:bg-violet-500/[0.1]
                            `}
                          >
                            <FileText
                              size={18}
                              className="text-violet-500"
                            />
                          </div>

                          <div className="min-w-0 flex-1">
                            <div
                              className="
                                flex min-w-0
                                items-center gap-2.5
                              "
                            >
                              <h3
                                className={`
                                  truncate text-sm
                                  font-medium
                                  transition
                                  ${
                                    isDark
                                      ? "text-white/80 group-hover:text-white"
                                      : "text-slate-800 group-hover:text-slate-950"
                                  }
                                `}
                              >
                                {document.filename}
                              </h3>

                              {status ===
                                "completed" && (
                                <CheckCircle2
                                  size={14}
                                  className="hidden shrink-0 text-emerald-500 sm:block"
                                />
                              )}
                            </div>

                            <div
                              className={`
                                mt-1.5 flex
                                items-center gap-2
                                text-[11px]
                                ${
                                  isDark
                                    ? "text-white/25"
                                    : "text-slate-400"
                                }
                              `}
                            >
                              <span>
                                {document.file_type}
                              </span>

                              <span
                                className={
                                  isDark
                                    ? "text-white/10"
                                    : "text-slate-200"
                                }
                              >
                                •
                              </span>

                              <span>
                                {formatFileSize(
                                  document.file_size
                                )}
                              </span>

                              <span
                                className={`
                                  hidden sm:inline
                                  ${
                                    isDark
                                      ? "text-white/10"
                                      : "text-slate-200"
                                  }
                                `}
                              >
                                •
                              </span>

                              <span className="hidden sm:inline">
                                {new Date(
                                  document.created_at
                                ).toLocaleDateString()}
                              </span>
                            </div>
                          </div>
                        </button>

                        {/* Status */}
                        <div
                          className={`
                            hidden items-center
                            gap-2 text-[11px]
                            font-medium sm:flex
                            ${statusStyle.text}
                          `}
                        >
                          {status === "pending" ||
                          status ===
                            "processing" ? (
                            <LoaderCircle
                              size={12}
                              className="animate-spin"
                            />
                          ) : (
                            <span
                              className={`
                                h-1.5 w-1.5
                                rounded-full
                                ${statusStyle.dot}
                              `}
                            />
                          )}

                          {statusStyle.label}
                        </div>

                        {/* Delete */}
                        <button
                          type="button"
                          onClick={(event) => {
                            event.stopPropagation();

                            setDeleteError("");
                            setDocumentToDelete(
                              document
                            );
                          }}
                          className={`
                            flex h-8 w-8
                            shrink-0 items-center
                            justify-center
                            rounded-lg border
                            border-transparent
                            transition-all
                            duration-200
                            ${
                              isDark
                                ? "text-white/15"
                                : "text-slate-300"
                            }
                            hover:border-red-400/15
                            hover:bg-red-400/[0.07]
                            hover:text-red-500
                          `}
                          title="Delete document"
                          aria-label={`Delete ${document.filename}`}
                        >
                          <Trash2 size={15} />
                        </button>

                        {/* Arrow */}
                        <div
                          className={`
                            flex h-8 w-8
                            shrink-0 items-center
                            justify-center rounded-lg
                            transition-all duration-200
                            ${
                              isDark
                                ? "text-white/15"
                                : "text-slate-300"
                            }
                            group-hover:bg-violet-500/[0.08]
                            group-hover:text-violet-500
                          `}
                        >
                          <ArrowUpRight size={16} />
                        </div>
                      </motion.div>
                    );
                  }
                )}
              </div>
            </motion.div>
          )}
      </div>

      {/* Delete modal */}
      {documentToDelete && (
        <div
          className={`
            fixed inset-0 z-50
            flex items-center justify-center
            px-4 backdrop-blur-md
            ${
              isDark
                ? "bg-black/60"
                : "bg-slate-900/25"
            }
          `}
          onClick={() => {
            if (!deletingDocument) {
              setDocumentToDelete(null);
              setDeleteError("");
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
            transition={{
              duration: 0.2,
            }}
            className={`
              w-full max-w-md
              rounded-2xl border
              p-6 shadow-2xl
              ${
                isDark
                  ? "border-white/[0.08] bg-[#0a0b11]/95 shadow-black/40"
                  : "border-slate-200 bg-white shadow-slate-900/10"
              }
            `}
            onClick={(event) =>
              event.stopPropagation()
            }
          >
            <div className="flex items-start gap-4">
              <div
                className="
                  flex h-11 w-11 shrink-0
                  items-center justify-center
                  rounded-xl
                  border border-red-400/10
                  bg-red-500/[0.08]
                "
              >
                <Trash2
                  size={19}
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
                  Delete document?
                </h2>

                <p
                  className={`
                    mt-1.5 text-sm leading-6
                    ${
                      isDark
                        ? "text-white/40"
                        : "text-slate-500"
                    }
                  `}
                >
                  This will permanently remove{" "}
                  <span
                    className={
                      isDark
                        ? "text-white/70"
                        : "font-medium text-slate-700"
                    }
                  >
                    {documentToDelete.filename}
                  </span>{" "}
                  from your knowledge base and delete chats currently linked to it. To keep a chat, select All files and send a message there first.
                </p>
              </div>
            </div>

            {deleteError && (
              <div
                className="
                  mt-4 rounded-xl
                  border border-red-500/15
                  bg-red-500/[0.05]
                  px-4 py-3
                  text-sm text-red-500
                "
              >
                {deleteError}
              </div>
            )}

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                disabled={deletingDocument}
                onClick={() => {
                  setDocumentToDelete(null);
                  setDeleteError("");
                }}
                className={`
                  rounded-xl border
                  px-4 py-2.5 text-sm
                  transition
                  ${
                    isDark
                      ? `
                        border-white/[0.08]
                        bg-white/[0.03]
                        text-white/55
                        hover:bg-white/[0.06]
                        hover:text-white
                      `
                      : `
                        border-slate-200
                        bg-slate-50
                        text-slate-600
                        hover:bg-slate-100
                        hover:text-slate-900
                      `
                  }
                  disabled:opacity-40
                `}
              >
                Cancel
              </button>

              <button
                type="button"
                disabled={deletingDocument}
                onClick={handleDeleteDocument}
                className="
                  flex items-center gap-2
                  rounded-xl
                  border border-red-400/15
                  bg-red-500/10
                  px-4 py-2.5
                  text-sm text-red-500
                  transition
                  hover:bg-red-500/15
                  disabled:cursor-not-allowed
                  disabled:opacity-50
                "
              >
                {deletingDocument ? (
                  <>
                    <LoaderCircle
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
        </div>
      )}
    </PageShell>
  );
}

export default Documents;