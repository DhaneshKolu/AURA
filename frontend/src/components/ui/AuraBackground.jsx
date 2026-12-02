import { motion } from "framer-motion";
import { useTheme } from "../../context/ThemeContext";

function AuraBackground() {
  const { isDark } = useTheme();

  return (
    <div
      className={`pointer-events-none fixed inset-0 -z-10 overflow-hidden transition-colors duration-500 ${
        isDark ? "bg-[#05060a]" : "bg-[#f5f7fb]"
      }`}
      aria-hidden="true"
    >
      {isDark ? (
        <>
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_0%,rgba(99,102,241,0.08),transparent_42%)]" />

          <div className="absolute inset-0 bg-[radial-gradient(circle_at_100%_100%,rgba(139,92,246,0.05),transparent_38%)]" />

          <motion.div
            className="absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full bg-violet-600/[0.07] blur-[120px]"
            animate={{
              x: [0, 80, 20, -30, 0],
              y: [0, 40, 90, 20, 0],
              scale: [1, 1.08, 0.95, 1.04, 1],
            }}
            transition={{
              duration: 24,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />

          <motion.div
            className="absolute -bottom-52 -right-40 h-[600px] w-[600px] rounded-full bg-indigo-600/[0.06] blur-[140px]"
            animate={{
              x: [0, -70, -20, 50, 0],
              y: [0, -50, -100, -20, 0],
              scale: [1, 0.94, 1.08, 0.98, 1],
            }}
            transition={{
              duration: 30,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />

          <div className="absolute inset-0 opacity-[0.018] [background-image:linear-gradient(rgba(255,255,255,0.5)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.5)_1px,transparent_1px)] [background-size:80px_80px]" />

          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_30%,rgba(0,0,0,0.28)_100%)]" />
        </>
      ) : (
        <>
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_0%,rgba(99,102,241,0.10),transparent_45%)]" />

          <div className="absolute inset-0 bg-[radial-gradient(circle_at_100%_100%,rgba(139,92,246,0.07),transparent_40%)]" />

          <motion.div
            className="absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full bg-violet-400/[0.08] blur-[120px]"
            animate={{
              x: [0, 80, 20, -30, 0],
              y: [0, 40, 90, 20, 0],
              scale: [1, 1.08, 0.95, 1.04, 1],
            }}
            transition={{
              duration: 24,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />

          <motion.div
            className="absolute -bottom-52 -right-40 h-[600px] w-[600px] rounded-full bg-indigo-300/[0.07] blur-[140px]"
            animate={{
              x: [0, -70, -20, 50, 0],
              y: [0, -50, -100, -20, 0],
              scale: [1, 0.94, 1.08, 0.98, 1],
            }}
            transition={{
              duration: 30,
              repeat: Infinity,
              ease: "easeInOut",
            }}
          />

          <div className="absolute inset-0 opacity-[0.025] [background-image:linear-gradient(rgba(99,102,241,0.35)_1px,transparent_1px),linear-gradient(90deg,rgba(99,102,241,0.35)_1px,transparent_1px)] [background-size:80px_80px]" />

          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_35%,rgba(15,23,42,0.06)_100%)]" />
        </>
      )}
    </div>
  );
}

export default AuraBackground;