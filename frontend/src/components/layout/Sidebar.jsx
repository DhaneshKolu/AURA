import { NavLink } from "react-router-dom";
import {
  Home,
  FileText,
  Brain,
  Bot,
  History,
  Settings,
  Sparkles,
  ChevronRight,
} from "lucide-react";

const navigation = [
  {
    name: "Home",
    path: "/app",
    icon: Home,
  },
  {
    name: "Documents",
    path: "/app/documents",
    icon: FileText,
  },
  {
    name: "Memories",
    path: "/app/memories",
    icon: Brain,
  },
  {
    name: "Agent",
    path: "/app/agent",
    icon: Bot,
  },
  {
    name: "History",
    path: "/app/history",
    icon: History,
  },
  {
    name: "Settings",
    path: "/app/settings",
    icon: Settings,
  },
];

function Sidebar() {
  return (
    <aside
      className="
        fixed
        left-0
        top-0
        z-40
        hidden
        h-screen
        w-64
        flex-col
        border-r
        border-white/[0.06]
        bg-[#070910]/75
        backdrop-blur-2xl
        md:flex
      "
    >
      {/* =================================================
          LOGO
      ================================================= */}

      <div className="px-5 pb-8 pt-6">

        <div className="flex items-center gap-3">

          {/* AURA MARK */}

          <div
            className="
              relative
              flex
              h-10
              w-10
              shrink-0
              items-center
              justify-center
              rounded-xl
              bg-gradient-to-br
              from-violet-500
              to-indigo-600
              shadow-[0_0_25px_rgba(139,92,246,0.18)]
            "
          >
            <Sparkles
              size={18}
              strokeWidth={1.8}
              className="text-white"
            />

            {/* subtle glow */}
            <div className="absolute inset-0 -z-10 rounded-xl bg-violet-500/20 blur-xl" />
          </div>

          {/* BRAND */}

          <div className="min-w-0">
            <h1 className="text-[15px] font-semibold tracking-[0.16em] text-white">
              AURA
            </h1>

            <p className="mt-0.5 truncate text-[9px] uppercase tracking-[0.16em] text-white/25">
              Intelligent workspace
            </p>
          </div>

        </div>
      </div>

      {/* =================================================
          NAVIGATION
      ================================================= */}

      <div className="px-3">

        <p className="mb-3 px-3 text-[9px] font-medium uppercase tracking-[0.18em] text-white/20">
          Workspace
        </p>

        <nav className="space-y-1">

          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.name}
                to={item.path}
                end={item.path === "/app"}
                className={({ isActive }) =>
                  `
                  group
                  relative
                  flex
                  h-11
                  items-center
                  gap-3
                  rounded-xl
                  px-3
                  text-sm
                  transition-all
                  duration-200
                  ${
                    isActive
                      ? "bg-violet-500/[0.10] text-white"
                      : "text-white/40 hover:bg-white/[0.035] hover:text-white/75"
                  }
                  `
                }
              >
                {({ isActive }) => (
                  <>
                    {/* ACTIVE INDICATOR */}

                    {isActive && (
                      <span
                        className="
                          absolute
                          left-0
                          h-5
                          w-[2px]
                          rounded-full
                          bg-violet-400
                          shadow-[0_0_10px_rgba(167,139,250,0.7)]
                        "
                      />
                    )}

                    {/* ICON */}

                    <span
                      className={`
                        flex
                        h-8
                        w-8
                        items-center
                        justify-center
                        rounded-lg
                        transition-all
                        duration-200
                        ${
                          isActive
                            ? "bg-violet-500/10 text-violet-300"
                            : "text-white/35 group-hover:bg-white/[0.035] group-hover:text-white/65"
                        }
                      `}
                    >
                      <Icon
                        size={17}
                        strokeWidth={1.8}
                      />
                    </span>

                    {/* LABEL */}

                    <span className="flex-1">
                      {item.name}
                    </span>

                    {/* ACTIVE ARROW */}

                    {isActive && (
                      <ChevronRight
                        size={14}
                        className="text-violet-400/60"
                      />
                    )}
                  </>
                )}
              </NavLink>
            );
          })}

        </nav>
      </div>

      {/* =================================================
          BOTTOM STATUS
      ================================================= */}

      <div className="mt-auto px-4 pb-5">

        <div
          className="
            relative
            overflow-hidden
            rounded-2xl
            border
            border-white/[0.06]
            bg-white/[0.02]
            px-4
            py-3.5
          "
        >

          {/* ambient glow */}

          <div className="pointer-events-none absolute -right-8 -top-8 h-20 w-20 rounded-full bg-violet-500/[0.06] blur-2xl" />

          {/* STATUS */}

          <div className="relative flex items-center gap-2">

            <span className="relative flex h-2 w-2">

              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/40" />

              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />

            </span>

            <span className="text-[11px] font-medium text-white/55">
              AURA is ready
            </span>

          </div>

          <p className="relative mt-2 text-[10px] leading-5 text-white/25">
            Knowledge, memory and reasoning
            <br />
            in one workspace.
          </p>

        </div>

      </div>
    </aside>
  );
}

export default Sidebar;