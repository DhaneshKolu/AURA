import { Outlet } from "react-router-dom";
import { motion } from "framer-motion";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

function AppLayout() {
  return (
    <div className="min-h-screen bg-[#05060b] text-white">
      {/* Background glow */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute left-[25%] top-[10%] h-96 w-96 rounded-full bg-violet-600/10 blur-[140px]" />

        <div className="absolute bottom-[10%] right-[10%] h-80 w-80 rounded-full bg-indigo-600/10 blur-[140px]" />
      </div>

      <Sidebar />
      <Topbar />

      <main className="relative ml-64 min-h-screen pt-16">
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="p-8"
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  );
}

export default AppLayout;