import { useState, useRef, useEffect } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  LogOut,
  Sun,
  Moon,
  Search,
  Menu,
  X,
  MessageCircle,
  FileText,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { pages, thread } from "./navigation";
import api from "../../api/client";
export default function Topbar() {
  const { user, logout } = useAuth(),
    { isDark, toggleTheme } = useTheme(),
    { pathname } = useLocation();
  const modal = useRef(null),
    input = useRef(null),
    go = useNavigate();
  const [q, setQ] = useState(""),
    [items, setItems] = useState([]);
  const matches = [...pages, ...items].filter(([label]) =>
    label.toLowerCase().includes(q.toLowerCase()),
  );
  useEffect(() => {
    function key(e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        modal.current.showModal();
        input.current.focus();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  function search() {
    setQ("");
    modal.current.showModal();
    input.current.focus();
  }
  function recent() {
    api
      .get("/memories/workspace")
      .then(({ data }) =>
        setItems([
          ...data.recent.map((c) => [
            c.title || "Conversation",
            thread(c),
            MessageCircle,
          ]),
          ...data.files.map((f) => [
            f.title,
            "/app/documents/" + f.id,
            FileText,
          ]),
        ]),
      )
      .catch(() => setItems([]));
  }
  return (
    <header className="bar">
      <button className="md:hidden" onClick={search} aria-label="Navigation">
        <Menu size={20} />
      </button>
      <strong>
        {pages.find((p) => p[1] === pathname)?.[0] || "Documents"}
      </strong>
      <button
        className="lookup"
        onClick={search}
        aria-label="Find pages and recent items"
      >
        <Search size={16} />
        <span className="hidden sm:inline">Quick find</span>
        <kbd className="hidden sm:inline">Ctrl K</kbd>
      </button>
      <button onClick={toggleTheme} aria-label="Change theme">
        {isDark ? <Sun size={18} /> : <Moon size={18} />}
      </button>
      <Link className="avatar" to="/app/settings" title={user.email}>
        {user.email[0].toUpperCase()}
      </Link>
      <button aria-label="Sign out" title="Sign out" onClick={logout}>
        <LogOut size={17} />
      </button>
      <dialog
        ref={modal}
        className="finder"
        aria-label="Quick find"
        onClose={() => setQ("")}
      >
        <div>
          <Search size={18} />
          <input
            ref={input}
            value={q}
            onFocus={recent}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && matches.length) {
                modal.current.close();
                go(matches[0][1]);
              }
            }}
            placeholder="Find a page or recent item…"
            aria-label="Quick find"
          />
          <button onClick={() => modal.current.close()} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        {matches.map(([label, path, Icon]) => (
          <Link key={path} to={path} onClick={() => modal.current.close()}>
            <Icon size={17} />
            <span className="truncate">{label}</span>
          </Link>
        ))}
        {!matches.length && <p className="p-5">No matches</p>}
      </dialog>
    </header>
  );
}
