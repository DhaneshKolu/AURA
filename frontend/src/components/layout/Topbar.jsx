import {  LogOut } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  Bell,
} from "lucide-react";
function Topbar() {
  const { user, logout } = useAuth();

  const initial =
    user?.email?.charAt(0)?.toUpperCase() || "U";

  return (
    <header className="fixed left-0 right-0 top-0 z-30 h-16 md:left-64">

      <div className="flex h-full items-center justify-end px-4 md:px-8">

        {/* ================================================
            MOBILE BRAND
        ================================================= */}

        <div className="absolute left-1/2 -translate-x-1/2 sm:hidden">
          <span className="text-sm font-semibold tracking-[0.18em] text-white/90">
            AURA
          </span>
        </div>

        {/* ================================================
            RIGHT ACTIONS
        ================================================= */}

        <div className="flex items-center gap-2">

          {/* ==============================================
              NOTIFICATIONS
          ============================================== */}

      

          {/* ==============================================
              PROFILE / LOGOUT
          ============================================== */}

          <button
            type="button"
            onClick={logout}
            aria-label="Logout"
            title={`Logout ${user?.email || ""}`}
            className="
              group
              flex
              h-10
              w-10
              items-center
              overflow-hidden
              rounded-full
              border
              border-white/[0.08]
              bg-white/[0.035]
              shadow-[0_4px_20px_rgba(0,0,0,0.15)]
              transition-all
              duration-300
              ease-out

              hover:w-[112px]
              hover:border-violet-500/25
              hover:bg-violet-500/[0.08]
              hover:shadow-[0_4px_25px_rgba(139,92,246,0.12)]
            "
          >

            {/* AVATAR */}

            <span
              className="
                flex
                h-10
                w-10
                shrink-0
                items-center
                justify-center
                rounded-full
                bg-gradient-to-br
                from-violet-500
                to-indigo-600
                text-sm
                font-medium
                text-white
                shadow-[0_0_18px_rgba(139,92,246,0.20)]
                transition-transform
                duration-300
                group-hover:scale-[0.88]
              "
            >
              {initial}
            </span>

            {/* LOGOUT */}

            <span
              className="
                flex
                min-w-[72px]
                items-center
                justify-center
                gap-1.5
                whitespace-nowrap
                text-xs
                font-medium
                text-white/60
                opacity-0
                transition-all
                duration-200
                group-hover:text-white/85
                group-hover:opacity-100
              "
            >
              <LogOut
                size={14}
                strokeWidth={1.8}
              />

              Logout
            </span>

          </button>

        </div>
      </div>
    </header>
  );
}

export default Topbar;