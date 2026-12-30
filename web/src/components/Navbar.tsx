import { Link, NavLink } from "react-router-dom";
import { useSession } from "../lib/session";

const LINKS = {
  officer: [["Applications", "/applications"], ["Policy", "/policy"], ["Calculator", "/calculator"], ["Risk demo", "/risk-demo"]],
  admin: [["Users", "/users"]],
  visitor: [["Sign in", "/"], ["Calculator", "/calculator"]],
};

export default function Navbar() {
  const { user, signOut } = useSession();
  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-8 px-4 sm:px-6">
        <Link to="/" className="py-4 text-lg font-semibold text-brand">LoanSense</Link>
        <nav aria-label="Main" className="order-last flex w-full gap-5 overflow-x-auto text-sm md:order-none md:w-auto">
          {LINKS[user?.role ?? "visitor"].map(([label, to]) => (
            <NavLink key={to} to={to} className={({ isActive }) =>
              `whitespace-nowrap border-b-2 py-3 font-medium md:py-5 ${isActive ? "border-brand text-brand" : "border-transparent text-muted hover:text-ink"}`}>
              {label}
            </NavLink>
          ))}
        </nav>
        {user && (
          <div className="ml-auto flex items-center gap-4 text-sm">
            <span className="text-muted">{user.username} ({user.role})</span>
            <button onClick={signOut} className="btn-text">Sign out</button>
          </div>
        )}
      </div>
    </header>
  );
}
