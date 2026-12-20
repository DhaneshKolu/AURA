import { Link, NavLink } from "react-router-dom";
import { Plus, Orbit } from "lucide-react";
import { pages } from "./navigation";
export default function Sidebar() {
  return (
    <aside className="rail hidden md:flex">
      <Link to="/app" className="a-brand">
        <Orbit /> AURA
      </Link>
      <Link className="a-new" to="/app/agent">
        <Plus size={17} /> New conversation
      </Link>
      <small>Personal space</small>
      {pages.map(([label, path, Icon]) => (
        <NavLink key={path} end={path === "/app"} to={path}>
          <Icon size={18} />
          {label}
        </NavLink>
      ))}
    </aside>
  );
}
