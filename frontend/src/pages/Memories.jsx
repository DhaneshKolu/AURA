import { useEffect, useState } from "react";
import {
  Brain,
  LoaderCircle,
  Search,
  Sparkles,
  Target,
  UserRound,
  Lightbulb,
  Clock,
  X,
  Plus,
  Save,
  Pencil,
  Trash2,
  Check,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useTheme } from "../context/ThemeContext";

import Sidebar from "../components/layout/Sidebar";
import Topbar from "../components/layout/Topbar";
import AuraBackground from "../components/ui/AuraBackground";

import {
  getMemories,
  createMemory,
  searchMemories,
  updateMemory,
  deleteMemory,
  setArchived,
  resolveMemory,
} from "../api/memories";

const memoryIcons = {
  GOAL: Target,
  PREFERENCE: Sparkles,
  FACT: UserRound,
  INSIGHT: Lightbulb,
};

function Memories() {
  const { isDark } = useTheme();

  const [memories, setMemories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Search
  const [searchQuery, setSearchQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [isSearchMode, setIsSearchMode] = useState(false);

  // Create
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [creating, setCreating] = useState(false);

  const [newMemory, setNewMemory] = useState({
    content: "",
    memory_type: "FACT",
    importance_score: 0.5,
  });

  // Edit
  const [editingMemory, setEditingMemory] = useState(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const [view, setView] = useState("ACTIVE");
  const [changingId, setChangingId] = useState(null);

  async function decide(memory, peers, choice) {
    setChangingId(memory.id);
    setError("");
    try {
      await resolveMemory(memory, peers, choice);
      await clearSearch();
      setView("ACTIVE");
    } catch (err) {
      setError(err.response?.data?.detail || "Couldn’t save this decision.");
    } finally {
      setChangingId(null);
    }
  }

  async function toggleArchive(memory) {
    const archive = memory.status === "ACTIVE";
    try {
      setChangingId(memory.id);
      setError("");
      await setArchived(memory.id, archive);
      setView(archive ? "ARCHIVED" : "ACTIVE");
      await clearSearch();
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to change memory status.");
    } finally {
      setChangingId(null);
    }
  }

  // Delete
  const [deletingMemoryId, setDeletingMemoryId] = useState(null);

  useEffect(() => {
    loadMemories();
  }, []);

  // Only refresh the list. Repeating semantic searches would inflate access counts.
  useEffect(() => {
    if (searching || isSearchMode || loading || changingId || editingMemory || deletingMemoryId || showCreateModal) return;
    let active = true;
    let running = false;
    async function refresh() {
      if (document.hidden || running) return;
      running = true;
      try {
        const rows = await getMemories();
        if (active) setMemories(rows);
      } catch {
        // Keep the last successful snapshot while the API reconnects.
      } finally {
        running = false;
      }
    }
    const timer = setInterval(refresh, 15000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [searching, isSearchMode, loading, changingId, editingMemory, deletingMemoryId, showCreateModal]);

  // =================================================
  // LOAD MEMORIES
  // =================================================

  async function loadMemories() {
    try {
      setLoading(true);
      setError("");

      const data = await getMemories();

      setMemories(data || []);
    } catch (err) {
      console.error("MEMORY LOAD ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to load memories."
      );
    } finally {
      setLoading(false);
    }
  }

  // =================================================
  // SEARCH
  // =================================================

  async function handleSearch() {
    const query = searchQuery.trim();

    if (!query) {
      setIsSearchMode(false);
      await loadMemories();
      return;
    }

    try {
      setSearching(true);
      setError("");

      const results = await searchMemories(query, 10);

      setMemories(results || []);
      setIsSearchMode(true);
    } catch (err) {
      console.error("MEMORY SEARCH ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to search memories."
      );
    } finally {
      setSearching(false);
    }
  }

  async function clearSearch() {
    setSearchQuery("");
    setIsSearchMode(false);

    await loadMemories();
  }

  // =================================================
  // CREATE
  // =================================================

  async function handleCreateMemory(event) {
    event.preventDefault();

    const content = newMemory.content.trim();

    if (!content) {
      return;
    }

    try {
      setCreating(true);
      setError("");

      const saved = await createMemory({
        content,
        memory_type: newMemory.memory_type,
        importance_score: Number(
          newMemory.importance_score
        ),
      });

      setView(saved.status === "ACTIVE" ? "ACTIVE" : "HISTORY");
      setShowCreateModal(false);

      setNewMemory({
        content: "",
        memory_type: "FACT",
        importance_score: 0.5,
      });

      setSearchQuery("");
      setIsSearchMode(false);

      await loadMemories();
    } catch (err) {
      console.error("MEMORY CREATE ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to create memory."
      );
    } finally {
      setCreating(false);
    }
  }

  // =================================================
  // UPDATE
  // =================================================

  async function handleUpdateMemory(event) {
    event.preventDefault();

    if (!editingMemory?.content.trim()) {
      return;
    }

    try {
      setSavingEdit(true);
      setError("");

      await updateMemory(editingMemory.id, {
        content: editingMemory.content.trim(),
        memory_type: editingMemory.memory_type,
        importance_score: Number(
          editingMemory.importance_score
        ),
      });

      setEditingMemory(null);

      if (isSearchMode) {
        await handleSearch();
      } else {
        await loadMemories();
      }
    } catch (err) {
      console.error("MEMORY UPDATE ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to update memory."
      );
    } finally {
      setSavingEdit(false);
    }
  }

  // =================================================
  // DELETE
  // =================================================

  async function handleDeleteMemory(memoryId) {
    const confirmed = window.confirm(
      "Delete this memory? This action cannot be undone."
    );

    if (!confirmed) {
      return;
    }

    try {
      setDeletingMemoryId(memoryId);
      setError("");

      await deleteMemory(memoryId);

      setMemories((current) =>
        current.filter(
          (memory) => memory.id !== memoryId
        )
      );
    } catch (err) {
      console.error("MEMORY DELETE ERROR:", err);

      setError(
        err.response?.data?.detail ||
          "Failed to delete memory."
      );
    } finally {
      setDeletingMemoryId(null);
    }
  }

  // =================================================
  // HELPERS
  // =================================================

  function getMemoryLabel(type) {
    return String(type || "")
      .toLowerCase()
      .replaceAll("_", " ");
  }

  const memoryById = new Map(memories.map(m => [m.id, m]));
  const visible = isSearchMode ? memories : memories.filter((memory) => {
    if (view === "HISTORY") return ["SUPERSEDED", "CONFLICTED"].includes(memory.status);
    if (view === "REVIEW") return memory.suggested_for_archive;
    return memory.status === view;
  });
  const totalMemories = visible.length;

  const goals = visible.filter(
    (memory) => memory.memory_type === "GOAL"
  ).length;

  const trackedKnowledge = visible.filter(
    (memory) => (memory.access_count || 0) > 0
  ).length;

  const theme = {
    page: isDark
      ? "min-h-screen bg-[#05060a] text-white"
      : "min-h-screen bg-[#f6f7fb] text-slate-900",
    card: isDark
      ? "border-white/10 bg-white/[0.02]"
      : "border-slate-200 bg-white/80",
    text: isDark ? "text-white" : "text-slate-900",
    secondary: isDark ? "text-white/35" : "text-slate-500",
    muted: isDark ? "text-white/25" : "text-slate-400",
    input: isDark
      ? "border-white/10 bg-white/[0.03] text-white placeholder:text-white/25"
      : "border-slate-200 bg-white text-slate-900 placeholder:text-slate-400",
    modal: isDark
      ? "border-white/10 bg-[#0b0d15]"
      : "border-slate-200 bg-white",
    select: isDark
      ? "border-white/10 bg-[#11131d] text-white"
      : "border-slate-200 bg-white text-slate-900",
  };

  return (
    <div className={theme.page}>

      <AuraBackground />

      <Sidebar />
      <Topbar />

      <main className="relative z-10 min-h-screen md:pl-64">
        <div className="px-5 pb-16 pt-24 md:px-8">

          {/* =================================================
              HEADER
          ================================================= */}

          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">

            <div className="flex items-center gap-4">

              <div className={`flex h-12 w-12 items-center justify-center rounded-2xl border ${isDark ? "border-violet-500/20 bg-violet-500/10" : "border-violet-200 bg-violet-50"}`}>
                <Brain
                  size={23}
                  className="text-violet-400"
                />
              </div>

              <div>
                <h1 className={`text-2xl font-semibold tracking-tight ${theme.text}`}>
                  Memory
                </h1>

                <p className={`mt-1 text-sm ${theme.secondary}`}>
                  What AURA remembers about you
                </p>
              </div>

            </div>

            <div className="flex items-center gap-3">

              <div className={`hidden items-center gap-2 rounded-full border px-4 py-2 text-xs sm:flex ${isDark ? "border-violet-500/20 bg-violet-500/[0.05] text-violet-300" : "border-violet-200 bg-violet-50 text-violet-600"}`}>
                <Sparkles size={13} />
                Persistent memory
              </div>

              <button
                type="button"
                onClick={() =>
                  setShowCreateModal(true)
                }
                className="
                  flex items-center gap-2
                  rounded-xl
                  bg-violet-600
                  px-4 py-2.5
                  text-sm font-medium
                  text-white
                  shadow-lg
                  shadow-violet-500/20
                  transition-all duration-200
                  hover:bg-violet-500
                  hover:shadow-violet-500/30
                "
              >
                <Plus size={16} />
                Add Memory
              </button>

            </div>
          </div>

          {/* =================================================
              SEARCH
          ================================================= */}

          <motion.div
            initial={{
              opacity: 0,
              y: 12,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            className="mt-8"
          >
            <div className="relative">

              <Search
                size={18}
                className={`absolute left-4 top-1/2 -translate-y-1/2 ${theme.muted}`}
              />

              <input
                type="text"
                value={searchQuery}
                onChange={(event) =>
                  setSearchQuery(event.target.value)
                }
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    handleSearch();
                  }
                }}
                placeholder="Search active memories..."
                className={`h-12 w-full rounded-2xl border pl-11 pr-32 text-sm outline-none backdrop-blur-xl transition ${theme.input} focus:border-violet-500/40`}
              />

              {searchQuery && (
                <button
                  type="button"
                  onClick={clearSearch}
                  className={`absolute right-24 top-1/2 -translate-y-1/2 transition ${isDark ? "text-white/25 hover:text-white/70" : "text-slate-400 hover:text-slate-700"}`}
                >
                  <X size={16} />
                </button>
              )}

              <button
                type="button"
                onClick={handleSearch}
                disabled={
                  searching ||
                  !searchQuery.trim()
                }
                className="
                  absolute
                  right-2
                  top-1/2
                  flex
                  h-9
                  -translate-y-1/2
                  items-center
                  gap-2
                  rounded-xl
                  bg-violet-600
                  px-4
                  text-xs
                  font-medium
                  text-white
                  transition
                  hover:bg-violet-500
                  disabled:cursor-not-allowed
                  disabled:opacity-40
                "
              >
                {searching ? (
                  <LoaderCircle
                    size={14}
                    className="animate-spin"
                  />
                ) : (
                  <Search size={14} />
                )}

                Search
              </button>

            </div>

            {isSearchMode && (
              <div className={`mt-3 flex items-center gap-2 text-xs ${theme.secondary}`}>
                <Sparkles
                  size={13}
                  className="text-violet-400"
                />

                Searching active memories for

                <span className={isDark ? "text-white/55" : "text-slate-700"}>
                  "{searchQuery}"
                </span>
              </div>
            )}
          </motion.div>

          {/* =================================================
              ERROR
          ================================================= */}

          {error && (
            <div className={`mt-5 rounded-xl border px-4 py-3 text-sm ${isDark ? "border-red-500/20 bg-red-500/5 text-red-300" : "border-red-200 bg-red-50 text-red-600"}`}>
              {error}
            </div>
          )}

          {/* =================================================
              STATS
          ================================================= */}

          {!isSearchMode && (
            <div className="mt-6">
              <div className="flex flex-wrap gap-2" role="group" aria-label="Memory status">
                {Object.entries({
                  ACTIVE: "Active", REVIEW: "Review for archive",
                  ARCHIVED: "Archived", HISTORY: "History", CONFLICTED: "Needs review (" + memories.filter(m => m.status === "CONFLICTED").length + ")",
                }).map(([key, label]) => (
                  <button key={key} type="button" aria-pressed={view === key}
                    onClick={() => setView(key)}
                    className={`rounded-full border px-4 py-2 text-sm transition ${view === key
                      ? "border-violet-500 bg-violet-600 text-white"
                      : isDark ? "border-white/15 text-slate-300" : "border-slate-300 text-slate-700"}`}>
                    {label}
                  </button>
                ))}
              </div>
              <p className={`mt-3 text-sm ${theme.secondary}`}>
                {{
                  ACTIVE: "AURA uses active memories to personalize answers.",
                  REVIEW: "Low-priority memories past your inactivity threshold. You decide what to archive.",
                  ARCHIVED: "These memories stay out of answers until you restore them.",
                  CONFLICTED: "Review possible changes before AURA uses them. You can keep your existing information.",
                  HISTORY: "Replaced and conflicting memories are excluded from answers.",
                }[view]}
              </p>
            </div>
          )}

          <div className="mt-8 grid gap-4 md:grid-cols-3">

            <StatCard
              isDark={isDark}
              icon={Brain}
              value={totalMemories}
              label="Memories shown"
            />

            <StatCard
              isDark={isDark}
              icon={Target}
              value={goals}
              label="Goals"
            />

            <StatCard
              isDark={isDark}
              icon={Clock}
              value={trackedKnowledge}
              label="Tracked knowledge"
            />

          </div>

          {/* =================================================
              MEMORY CONTENT
          ================================================= */}

          <div className="mt-8">

            {loading ? (
              <div className={`flex min-h-[360px] items-center justify-center rounded-3xl border ${theme.card}`}>
                <LoaderCircle
                  size={28}
                  className="
                    animate-spin
                    text-violet-400
                  "
                />
              </div>
            ) : !isSearchMode && view !== "ACTIVE" && !visible.length ? (
              <p className={`py-12 text-center ${theme.secondary}`}>No memories in this view.</p>
            ) : visible.length === 0 ? (
              <EmptyState
                isDark={isDark}
                isSearchMode={isSearchMode}
                onAdd={() =>
                  setShowCreateModal(true)
                }
              />
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">

                {visible.map((memory) => (
                  <MemoryCard
                    isDark={isDark}
                    key={memory.id}
                    memory={memory}
                    replacement={memory.superseded_by_id && memoryById.get(memory.superseded_by_id)}
                    peers={(memory.review_ids || []).map(id => memoryById.get(id)).filter(Boolean)}
                    onDecide={decide}
                    onArchive={() => toggleArchive(memory)}
                    changing={changingId !== null}
                    getMemoryLabel={getMemoryLabel}
                    onEdit={() =>
                      setEditingMemory({
                        id: memory.id,
                        content: memory.content,
                        memory_type:
                          memory.memory_type,
                        importance_score:
                          memory.importance_score ??
                          0.5,
                      })
                    }
                    onDelete={() =>
                      handleDeleteMemory(
                        memory.id
                      )
                    }
                    deleting={
                      deletingMemoryId ===
                      memory.id
                    }
                  />
                ))}

              </div>
            )}

          </div>
        </div>
      </main>

      {/* =================================================
          CREATE MEMORY MODAL
      ================================================= */}

      <AnimatePresence>
        {showCreateModal && (
          <motion.div
            initial={{
              opacity: 0,
            }}
            animate={{
              opacity: 1,
            }}
            exit={{
              opacity: 0,
            }}
            className={`fixed inset-0 z-50 flex items-center justify-center px-4 backdrop-blur-md ${isDark ? "bg-black/70" : "bg-slate-900/35"}`}
            onMouseDown={() =>
              setShowCreateModal(false)
            }
          >

            <motion.div
              initial={{
                opacity: 0,
                scale: 0.96,
                y: 12,
              }}
              animate={{
                opacity: 1,
                scale: 1,
                y: 0,
              }}
              exit={{
                opacity: 0,
                scale: 0.96,
                y: 12,
              }}
              transition={{
                duration: 0.2,
              }}
              onMouseDown={(event) =>
                event.stopPropagation()
              }
              className={`w-full max-w-lg rounded-3xl border p-6 shadow-2xl ${theme.modal} ${isDark ? "shadow-black/50" : "shadow-slate-300/50"}`}
            >

              <div className="mb-6 flex items-start justify-between">

                <div>
                  <div className="
                    mb-3
                    flex
                    h-10
                    w-10
                    items-center
                    justify-center
                    rounded-xl
                    bg-violet-500/10
                  ">
                    <Brain
                      size={19}
                      className="text-violet-400"
                    />
                  </div>

                  <h2 className={`text-lg font-semibold ${theme.text}`}>
                    Create a memory
                  </h2>

                  <p className={`mt-1 text-sm ${theme.secondary}`}>
                    Tell AURA something worth remembering.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() =>
                    setShowCreateModal(false)
                  }
                  className={`rounded-xl p-2 transition ${isDark ? "text-white/30 hover:bg-white/5 hover:text-white" : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"}`}
                >
                  <X size={18} />
                </button>

              </div>

              <form onSubmit={handleCreateMemory}>

                {/* Content */}

                <label className="block">

                  <span className={`mb-2 block text-xs font-medium ${isDark ? "text-white/55" : "text-slate-600"}`}>
                    What should AURA remember?
                  </span>

                  <textarea
                    value={newMemory.content}
                    onChange={(event) =>
                      setNewMemory({
                        ...newMemory,
                        content:
                          event.target.value,
                      })
                    }
                    rows={4}
                    placeholder="Example: I want to become a Software Development Engineer."
                    className={`w-full resize-none rounded-2xl border px-4 py-3 text-sm outline-none focus:border-violet-500/40 ${isDark ? "border-white/10 bg-white/[0.03] text-white placeholder:text-white/20" : "border-slate-200 bg-slate-50 text-slate-900 placeholder:text-slate-400"}`}
                  />

                </label>

                {/* Type */}

                <div className="mt-5">

                  <label className={`mb-2 block text-xs font-medium ${isDark ? "text-white/55" : "text-slate-600"}`}>
                    Memory type
                  </label>

                  <select
                    value={newMemory.memory_type}
                    onChange={(event) =>
                      setNewMemory({
                        ...newMemory,
                        memory_type:
                          event.target.value,
                      })
                    }
                    className={`w-full rounded-xl border px-4 py-3 text-sm outline-none focus:border-violet-500/40 ${theme.select}`}
                  >
                    <option value="FACT">
                      Fact
                    </option>

                    <option value="GOAL">
                      Goal
                    </option>

                    <option value="PREFERENCE">
                      Preference
                    </option>

                    <option value="SKILL">Skill</option>
                    <option value="PROJECT">Project</option>
                    <option value="INTEREST">Interest</option>
                    <option value="INSIGHT">
                      Insight
                    </option>
                  </select>

                </div>

                {/* Importance */}

                <div className="mt-5">

                  <div className="
                    mb-2
                    flex
                    items-center
                    justify-between
                  ">
                    <label className="
                      text-xs
                      font-medium
                      text-white/55
                    ">
                      Importance
                    </label>

                    <span className="text-xs text-violet-300">
                      {Number(
                        newMemory.importance_score
                      ).toFixed(1)}
                    </span>
                  </div>

                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.1"
                    value={
                      newMemory.importance_score
                    }
                    onChange={(event) =>
                      setNewMemory({
                        ...newMemory,
                        importance_score:
                          event.target.value,
                      })
                    }
                    className="w-full accent-violet-500"
                  />

                </div>

                {/* Actions */}

                <div className="
                  mt-7
                  flex
                  justify-end
                  gap-3
                ">

                  <button
                    type="button"
                    onClick={() =>
                      setShowCreateModal(false)
                    }
                    className={`rounded-xl border px-4 py-2.5 text-sm transition ${isDark ? "border-white/10 text-white/50 hover:bg-white/[0.04] hover:text-white" : "border-slate-200 text-slate-500 hover:bg-slate-100 hover:text-slate-800"}`}
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    disabled={
                      creating ||
                      !newMemory.content.trim()
                    }
                    className="
                      flex
                      items-center
                      gap-2
                      rounded-xl
                      bg-violet-600
                      px-5
                      py-2.5
                      text-sm
                      font-medium
                      text-white
                      transition
                      hover:bg-violet-500
                      disabled:cursor-not-allowed
                      disabled:opacity-40
                    "
                  >
                    {creating ? (
                      <LoaderCircle
                        size={15}
                        className="animate-spin"
                      />
                    ) : (
                      <Save size={15} />
                    )}

                    Save Memory
                  </button>

                </div>

              </form>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* =================================================
          EDIT MEMORY MODAL
      ================================================= */}

      <AnimatePresence>
        {editingMemory && (
          <motion.div
            initial={{
              opacity: 0,
            }}
            animate={{
              opacity: 1,
            }}
            exit={{
              opacity: 0,
            }}
            className={`fixed inset-0 z-50 flex items-center justify-center px-4 backdrop-blur-md ${isDark ? "bg-black/70" : "bg-slate-900/35"}`}
            onMouseDown={() =>
              setEditingMemory(null)
            }
          >

            <motion.div
              initial={{
                opacity: 0,
                scale: 0.96,
                y: 12,
              }}
              animate={{
                opacity: 1,
                scale: 1,
                y: 0,
              }}
              exit={{
                opacity: 0,
                scale: 0.96,
                y: 12,
              }}
              transition={{
                duration: 0.2,
              }}
              onMouseDown={(event) =>
                event.stopPropagation()
              }
              className={`w-full max-w-lg rounded-3xl border p-6 shadow-2xl ${theme.modal} ${isDark ? "shadow-black/50" : "shadow-slate-300/50"}`}
            >

              <div className="
                mb-6
                flex
                items-start
                justify-between
              ">

                <div>

                  <div className="
                    mb-3
                    flex
                    h-10
                    w-10
                    items-center
                    justify-center
                    rounded-xl
                    bg-violet-500/10
                  ">
                    <Pencil
                      size={18}
                      className="text-violet-400"
                    />
                  </div>

                  <h2 className={`text-lg font-semibold ${theme.text}`}>
                    Edit memory
                  </h2>

                  <p className={`mt-1 text-sm ${theme.secondary}`}>
                    Update what AURA remembers.
                  </p>

                </div>

                <button
                  type="button"
                  onClick={() =>
                    setEditingMemory(null)
                  }
                  className={`rounded-xl p-2 transition ${isDark ? "text-white/30 hover:bg-white/5 hover:text-white" : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"}`}
                >
                  <X size={18} />
                </button>

              </div>

              <form onSubmit={handleUpdateMemory}>

                <textarea
                  value={editingMemory.content}
                  onChange={(event) =>
                    setEditingMemory({
                      ...editingMemory,
                      content:
                        event.target.value,
                    })
                  }
                  rows={4}
                  className="
                    w-full
                    resize-none
                    rounded-2xl
                    border border-white/10
                    bg-white/[0.03]
                    px-4
                    py-3
                    text-sm
                    text-white
                    outline-none
                    focus:border-violet-500/40
                  "
                />

                <select
                  value={editingMemory.memory_type}
                  onChange={(event) =>
                    setEditingMemory({
                      ...editingMemory,
                      memory_type:
                        event.target.value,
                    })
                  }
                  className="
                    mt-4
                    w-full
                    rounded-xl
                    border border-white/10
                    bg-[#11131d]
                    px-4
                    py-3
                    text-sm
                    text-white
                    outline-none
                  "
                >
                  <option value="FACT">
                    Fact
                  </option>

                  <option value="GOAL">
                    Goal
                  </option>

                  <option value="PREFERENCE">
                    Preference
                  </option>

                  <option value="SKILL">Skill</option>
                    <option value="PROJECT">Project</option>
                    <option value="INTEREST">Interest</option>
                    <option value="INSIGHT">
                    Insight
                  </option>
                </select>

                <div className="mt-5">

                  <div className="
                    mb-2
                    flex
                    justify-between
                  ">
                    <span className="text-xs text-white/50">
                      Importance
                    </span>

                    <span className="text-xs text-violet-300">
                      {Number(
                        editingMemory.importance_score
                      ).toFixed(1)}
                    </span>
                  </div>

                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.1"
                    value={
                      editingMemory.importance_score
                    }
                    onChange={(event) =>
                      setEditingMemory({
                        ...editingMemory,
                        importance_score:
                          event.target.value,
                      })
                    }
                    className="w-full accent-violet-500"
                  />

                </div>

                <div className="
                  mt-7
                  flex
                  justify-end
                  gap-3
                ">

                  <button
                    type="button"
                    onClick={() =>
                      setEditingMemory(null)
                    }
                    className={`rounded-xl border px-4 py-2.5 text-sm transition ${isDark ? "border-white/10 text-white/50 hover:bg-white/[0.04] hover:text-white" : "border-slate-200 text-slate-500 hover:bg-slate-100 hover:text-slate-800"}`}
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    disabled={
                      savingEdit ||
                      !editingMemory.content.trim()
                    }
                    className="
                      flex
                      items-center
                      gap-2
                      rounded-xl
                      bg-violet-600
                      px-5
                      py-2.5
                      text-sm
                      font-medium
                      text-white
                      transition
                      hover:bg-violet-500
                      disabled:opacity-40
                    "
                  >
                    {savingEdit ? (
                      <LoaderCircle
                        size={15}
                        className="animate-spin"
                      />
                    ) : (
                      <Check size={15} />
                    )}

                    Save Changes
                  </button>

                </div>

              </form>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

    </div>
  );
}

/* =================================================
   STAT CARD
================================================= */

function StatCard({
  isDark,
  icon: Icon,
  value,
  label,
}) {
  return (
    <div className={`rounded-2xl border p-5 transition ${isDark ? "border-white/10 bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.03]" : "border-slate-200 bg-white/80 hover:border-violet-200 hover:bg-violet-50/30"}`}>

      <div className="
        flex
        items-center
        justify-between
      ">

        <div className="
          flex
          h-9
          w-9
          items-center
          justify-center
          rounded-xl
          bg-violet-500/10
        ">
          <Icon
            size={17}
            className="text-violet-400"
          />
        </div>

        <span className={`text-2xl font-semibold ${isDark ? "text-white" : "text-slate-900"}`}>
          {value}
        </span>

      </div>

      <p className={`mt-4 text-xs ${isDark ? "text-white/35" : "text-slate-500"}`}>
        {label}
      </p>

    </div>
  );
}

/* =================================================
   EMPTY STATE
================================================= */

function EmptyState({
  isDark,
  isSearchMode,
  onAdd,
}) {
  return (
    <div className={`flex min-h-[360px] flex-col items-center justify-center rounded-3xl border px-6 text-center ${isDark ? "border-white/10 bg-white/[0.02]" : "border-slate-200 bg-white/80"}`}>

      <div className="
        flex
        h-16
        w-16
        items-center
        justify-center
        rounded-2xl
        border border-violet-500/20
        bg-violet-500/10
      ">
        <Brain
          size={28}
          className="text-violet-400"
        />
      </div>

      <h2 className={`mt-5 text-lg font-semibold ${isDark ? "text-white" : "text-slate-900"}`}>
        {isSearchMode
          ? "No matching memories"
          : "No memories yet"}
      </h2>

      <p className={`mt-2 max-w-md text-sm leading-relaxed ${isDark ? "text-white/30" : "text-slate-500"}`}>
        {isSearchMode
          ? "Try a different search or create a new memory."
          : "As you interact with AURA, important information can become part of your persistent memory."}
      </p>

      {!isSearchMode && (
        <button
          type="button"
          onClick={onAdd}
          className="
            mt-6
            flex
            items-center
            gap-2
            rounded-xl
            bg-violet-600
            px-4
            py-2.5
            text-sm
            font-medium
            text-white
            transition
            hover:bg-violet-500
          "
        >
          <Plus size={16} />
          Add your first memory
        </button>
      )}

    </div>
  );
}

/* =================================================
   MEMORY CARD
================================================= */

function MemoryCard({
  isDark,
  memory,
  getMemoryLabel,
  onEdit,
  onDelete,
  onArchive,
  onDecide,
  replacement,
  peers,
  changing,
  deleting,
}) {
  const Icon = Object.hasOwn(memoryIcons, memory.memory_type) ? memoryIcons[memory.memory_type] : Brain;

  const importance =
    Math.max(
      0,
      Math.min(
        1,
        Number(memory.importance_score || 0)
      )
    ) * 100;

  return (
    <motion.div
      initial={{
        opacity: 0,
        y: 10,
      }}
      animate={{
        opacity: 1,
        y: 0,
      }}
      className={`rounded-2xl border p-5 transition hover:border-violet-500/30 ${isDark
        ? "border-white/10 bg-white/[0.02]" : "border-slate-200 bg-white/80"}`}
    >

      {/* Card Header */}

      <div className="
        flex
        items-start
        justify-between
        gap-4
      ">

        <div className="
          flex
          items-center
          gap-3
        ">

          <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${isDark ? "bg-violet-500/10" : "bg-violet-50"}`}>
            <Icon
              size={18}
              className="text-violet-400"
            />
          </div>

          <div>

            <p className={`text-[11px] font-medium uppercase tracking-wider ${isDark ? "text-violet-300" : "text-violet-700"}`}>
              {getMemoryLabel(
                memory.memory_type
              )}
            </p>

            <p className={`mt-0.5 text-[10px] ${isDark ? "text-white/20" : "text-slate-400"}`}>
              Memory #{memory.id}
            </p>

          </div>
        </div>

        {/* Actions */}

        <div className="
          flex
          items-center
          gap-1
          transition-opacity
        ">

          {memory.status === "ACTIVE" && (
          <button
            type="button"
            onClick={onEdit}
            title="Edit memory"
            className={`rounded-lg p-2 transition ${isDark ? "text-white/25 hover:bg-violet-500/10 hover:text-violet-300" : "text-slate-400 hover:bg-violet-50 hover:text-violet-600"}`}
          >
            <Pencil size={15} />
          </button>
          )}

          <button
            type="button"
            onClick={onDelete}
            disabled={deleting}
            title="Delete memory"
            className={`rounded-lg p-2 transition disabled:opacity-40 ${isDark ? "text-white/25 hover:bg-red-500/10 hover:text-red-300" : "text-slate-400 hover:bg-red-50 hover:text-red-600"}`}
          >
            {deleting ? (
              <LoaderCircle
                size={15}
                className="animate-spin"
              />
            ) : (
              <Trash2 size={15} />
            )}
          </button>

        </div>

      </div>

      {/* Content */}

      <p className={`mt-5 text-sm leading-6 ${isDark ? "text-white/70" : "text-slate-700"}`}>
        {memory.content}
      </p>

      {replacement && (
        <p className="mt-3 text-sm">
          Replaced {memory.superseded_at && new Date(memory.superseded_at).toLocaleDateString()} by “{replacement.content}”
        </p>
      )}
      {memory.status === "CONFLICTED" && (
        <div className="mt-3 rounded-xl border border-violet-400/40 p-3 text-sm">
          {peers.map((peer) => <p key={peer.id}>Currently saved · {peer.content}</p>)}
          {!peers.length && <p>Review this manually in Memories. AURA has kept this out of answers.</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            {peers.length > 0 && peers.every(m => m.id < memory.id) && (
              <button className="rounded-lg bg-violet-600 px-3 py-2 text-white" disabled={changing}
                onClick={() => onDecide(memory, peers, "replace")}>Replace shown memories</button>
            )}
            <button className="rounded-lg border px-3 py-2" disabled={changing}
              onClick={() => onDecide(memory, peers, "keep")}>Archive this change</button>
          </div>
        </div>
      )}
      {/* Importance */}

      <div className="mt-5">

        <div className="
          mb-2
          flex
          items-center
          justify-between
        ">

          <span className={`text-[10px] uppercase tracking-wider ${isDark ? "text-white/60" : "text-slate-600"}`}>
            Importance
          </span>

          <span className={`text-[10px] ${isDark ? "text-white/60" : "text-slate-600"}`}>
            {importance.toFixed(0)}%
          </span>

        </div>

        <div className={`h-1.5 overflow-hidden rounded-full ${isDark ? "bg-white/5" : "bg-slate-200"}`}>
          <div
            className="
              h-full
              rounded-full
              bg-gradient-to-r
              from-violet-600
              to-indigo-500
              transition-all
            "
            style={{
              width: `${importance}%`,
            }}
          />
        </div>

      </div>

      <div className={`mt-4 flex flex-wrap items-center gap-3 text-xs ${isDark ? "text-slate-300" : "text-slate-600"}`}>
        <span className="capitalize">{memory.status.toLowerCase()}</span>
        <span>{memory.confirmation_count} confirmation{memory.confirmation_count === 1 ? "" : "s"}</span>
        {["ACTIVE", "ARCHIVED"].includes(memory.status) && (
          <button type="button" onClick={onArchive} disabled={changing || deleting}
            className="ml-auto rounded-lg border border-violet-400/40 px-3 py-1.5 hover:bg-violet-400/10 disabled:opacity-50">
            {memory.status === "ACTIVE" ? "Archive" : "Restore"}
          </button>
        )}
      </div>

      {/* Access Count */}

      <div className={`mt-4 flex items-center gap-2 text-[10px] ${isDark ? "text-white/25" : "text-slate-400"}`}>
        <Clock size={12} />

        {memory.access_count || 0} accesses
      </div>

    </motion.div>
  );
}

export default Memories;