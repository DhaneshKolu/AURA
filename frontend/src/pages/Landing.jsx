import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Brain,
  Bot,
  FileText,
  Sparkles,
} from "lucide-react";

import AuraBackground from "../components/ui/AuraBackground";

function Landing() {
  return (
    <div className="relative min-h-screen overflow-hidden bg-[#05060b] text-white">
      <AuraBackground />

      {/* Navigation */}
      <header className="relative z-10 flex items-center justify-between px-6 py-6 md:px-10">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/20">
            <Sparkles size={19} />
          </div>

          <div>
            <h1 className="font-semibold tracking-wide">
              AURA
            </h1>

            <p className="hidden text-[9px] uppercase tracking-[0.2em] text-white/30 sm:block">
              Intelligent Workspace
            </p>
          </div>
        </div>

        {/* Auth */}
        <div className="flex items-center gap-3">
          <Link
            to="/login"
            className="rounded-xl px-4 py-2 text-sm text-white/60 transition hover:text-white"
          >
            Sign in
          </Link>

          <Link
            to="/register"
            className="rounded-xl bg-white px-4 py-2 text-sm font-medium text-black transition hover:bg-white/90"
          >
            Get started
          </Link>
        </div>
      </header>

      {/* Hero */}
      <main className="relative z-10 mx-auto flex min-h-[calc(100vh-88px)] max-w-6xl items-center px-6 py-20 md:px-10">
        <div className="w-full">

          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-7 inline-flex items-center gap-2 rounded-full border border-violet-400/20 bg-violet-500/[0.06] px-4 py-2"
          >
            <div className="h-1.5 w-1.5 rounded-full bg-violet-400 shadow-lg shadow-violet-400/50" />

            <span className="text-xs text-violet-300">
              Adaptive AI workspace
            </span>
          </motion.div>

          {/* Heading */}
          <motion.h2
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="max-w-4xl text-5xl font-semibold leading-[1.05] tracking-tight sm:text-6xl md:text-7xl"
          >
            An AI that{" "}
            <span className="bg-gradient-to-r from-violet-400 via-purple-300 to-indigo-400 bg-clip-text text-transparent">
              remembers,
            </span>{" "}
            understands,
            <br className="hidden md:block" /> and reasons.
          </motion.h2>

          {/* Description */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            className="mt-7 max-w-2xl text-base leading-7 text-white/45 md:text-lg"
          >
            AURA brings your documents, persistent memory, semantic
            knowledge and AI reasoning together into one personalized
            workspace.
          </motion.p>

          {/* Buttons */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mt-9 flex flex-wrap gap-3"
          >
            <Link
              to="/register"
              className="group flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 text-sm font-medium transition-all duration-300 hover:bg-violet-500 hover:shadow-xl hover:shadow-violet-600/20"
            >
              Start with AURA

              <ArrowRight
                size={16}
                className="transition-transform duration-300 group-hover:translate-x-1"
              />
            </Link>

            <Link
              to="/login"
              className="rounded-xl border border-white/10 bg-white/[0.03] px-5 py-3 text-sm text-white/70 transition hover:bg-white/[0.06] hover:text-white"
            >
              Sign in
            </Link>
          </motion.div>

          {/* Capabilities */}
          <motion.div
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.4 }}
            className="mt-20 grid max-w-4xl grid-cols-1 gap-4 sm:grid-cols-3"
          >
            <Capability
              icon={FileText}
              title="Understand"
              description="Connect with your documents and knowledge."
            />

            <Capability
              icon={Brain}
              title="Remember"
              description="Maintain useful persistent memories."
            />

            <Capability
              icon={Bot}
              title="Reason"
              description="Use tools to plan and execute tasks."
            />
          </motion.div>
        </div>
      </main>
    </div>
  );
}

function Capability({
  icon: Icon,
  title,
  description,
}) {
  return (
    <motion.div
      whileHover={{ y: -3 }}
      className="rounded-2xl border border-white/10 bg-white/[0.025] p-5 backdrop-blur-sm"
    >
      <div className="mb-4 flex h-9 w-9 items-center justify-center rounded-xl bg-violet-500/10 text-violet-300">
        <Icon size={18} />
      </div>

      <h3 className="text-sm font-medium">
        {title}
      </h3>

      <p className="mt-2 text-xs leading-5 text-white/35">
        {description}
      </p>
    </motion.div>
  );
}

export default Landing;