import { useEffect, useState } from "react";
import { LogOut, Menu, X } from "lucide-react";
import { motion } from "motion/react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useSession } from "../lib/session";

const LINKS = {
  officer: [["Home", "/"], ["Applications", "/applications"], ["Policy", "/policy"], ["Risk demo", "/risk-demo"]],
  admin: [["Home", "/"], ["Users", "/users"]],
};

export default function Navbar() {
  const { user, signOut } = useSession();
  const { pathname } = useLocation();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const links = user ? LINKS[user.role] : [];

  useEffect(() => {
    const check = () => setScrolled(window.scrollY > 40);
    window.addEventListener("scroll", check, { passive: true });
    return () => window.removeEventListener("scroll", check);
  }, []);
  useEffect(() => setOpen(false), [pathname, user]);

  const items = links.map(([label, to]) => (
    <NavLink key={to} to={to} end={to === "/"}
      className={({ isActive }) => `relative py-2 font-medium transition-colors hover:text-white ${isActive ? "text-emerald-300" : "text-white/85"}`}>
      {({ isActive }) => (
        <>
          {label}
          {isActive && <motion.span layoutId="here" className="absolute inset-x-0 bottom-0 hidden h-0.5 rounded bg-emerald-300 md:block" />}
        </>
      )}
    </NavLink>
  ));
  const account = user ? (
    <>
      <span className="text-sm text-slate-300"><b className="text-white">{user.username}</b>, {user.role}</span>
      <button onClick={signOut} className="btn-glass !px-4 !py-2 text-sm"><LogOut size={15} /> Sign out</button>
    </>
  ) : pathname !== "/sign-in" && <Link to="/sign-in" className="btn-glass !px-5 !py-2 text-sm">Sign in</Link>;

  return (
    <motion.header initial={{ y: -80 }} animate={{ y: 0 }} transition={{ duration: 0.5 }}
      className={`fixed inset-x-0 top-0 z-40 transition-colors duration-300 ${scrolled || open ? "bg-slate-950/85 shadow-md backdrop-blur-md" : ""}`}>
      <div className="mx-auto flex h-18 max-w-6xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-10">
          <Link to="/" className="font-serif text-2xl font-bold">LoanSense</Link>
          <nav className="hidden items-center gap-8 md:flex" aria-label="Main">{items}</nav>
        </div>
        <div className="hidden items-center gap-4 md:flex">{account}</div>
        <button onClick={() => setOpen(!open)} className="p-2 md:hidden" aria-label="Menu" aria-expanded={open}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
      {open && (
        <div className="flex flex-col items-start gap-3 border-t border-white/10 px-4 py-5 md:hidden">
          {items}{account}
        </div>
      )}
    </motion.header>
  );
}
