import Sidebar from "../layout/Sidebar";
import Topbar from "../layout/Topbar";
import AuraBackground from "./AuraBackground";
import { useTheme } from "../../context/ThemeContext";

function PageShell({ children, className = "" }) {
  const { isDark } = useTheme();

  return (
    <div
      className={`
        min-h-screen
        transition-colors duration-500
        ${
          isDark
            ? "bg-[#05060a] text-white"
            : "bg-[#f5f7fb] text-slate-900"
        }
      `}
    >
      <AuraBackground />

      <Sidebar />
      <Topbar />

      <main
        className={`
          relative z-10 min-h-screen
          pt-16 md:pl-64
          ${className}
        `}
      >
        {children}
      </main>
    </div>
  );
}

export default PageShell;