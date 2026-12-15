import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { LogOut, Menu, Plus, X } from "lucide-react";
import { useAuth } from "../lib/auth";
import Logo from "./Logo";

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const links = [
    ["/", "Browse"],
    ["/mine", "My posts"],
    ["/claims", "Claims"],
    ...(user.role === "admin" ? [["/monitoring", "Monitoring"]] : []),
  ];
  const linkClass = ({ isActive }) =>
    `rounded-full px-3 py-1.5 font-bold transition-colors ${isActive ? "bg-ink text-white" : "text-ink hover:bg-ink/5"}`;

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3 sm:px-6">
          <Link to="/" aria-label="CampusFind home"><Logo /></Link>
          <nav className="ml-4 hidden items-center gap-1 md:flex" aria-label="Main">
            {links.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"} className={linkClass}>{label}</NavLink>)}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/post" className="inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 font-bold text-white hover:bg-ink/90">
              <Plus size={18} /> <span className="hidden sm:inline">Post an item</span><span className="sm:hidden">Post</span>
            </Link>
            <div className="hidden items-center gap-2 md:flex">
              <span className="text-sm text-muted">{user.name}</span>
              <button onClick={logout} className="rounded-full p-2 hover:bg-ink/5" aria-label="Log out" title="Log out"><LogOut size={18} /></button>
            </div>
            <button className="rounded-full p-2 hover:bg-ink/5 md:hidden" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Menu">
              {open ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
        {open && (
          <nav className="flex flex-col gap-1 border-t border-line px-4 py-3 md:hidden" aria-label="Main">
            {links.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"} className={linkClass} onClick={() => setOpen(false)}>{label}</NavLink>)}
            <button onClick={logout} className="rounded-full px-3 py-1.5 text-left font-bold">Log out ({user.name})</button>
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-4 pb-24 pt-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
