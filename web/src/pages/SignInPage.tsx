import { useState, type FormEvent } from "react";
import { Eye, EyeOff, LoaderCircle } from "lucide-react";
import { motion } from "motion/react";
import { Navigate, useLocation } from "react-router-dom";
import { ErrorNote, rise } from "../components/ui";
import { api, messageOf, type User } from "../lib/api";
import { useSession } from "../lib/session";

export default function SignInPage() {
  const { user, signIn } = useSession();
  const { state } = useLocation();
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (user) return <Navigate to={user.role === "admin" ? "/users" : state?.from ?? "/applications"} replace />;

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      signIn(await api<User>("POST", "/auth/login", { username: form.get("username"), password: form.get("password") }));
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-28">
      <motion.div {...rise} className="glass w-full max-w-md p-7 sm:p-10">
        <h1 className="font-serif text-4xl font-bold">Welcome back</h1>
        <p className="mt-2 text-slate-300">Use the account your admin made for you.</p>
        <form onSubmit={submit} className="mt-8 space-y-5">
          <div>
            <label htmlFor="username" className="field-label">Username</label>
            <input id="username" name="username" autoComplete="username" autoCapitalize="none" autoFocus required className="field" />
          </div>
          <div>
            <label htmlFor="password" className="field-label">Password</label>
            <div className="relative">
              <input id="password" name="password" type={show ? "text" : "password"} autoComplete="current-password" required className="field pr-12" />
              <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 px-4 text-slate-300 hover:text-white">
                {show ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </div>
          <ErrorNote>{error}</ErrorNote>
          <button disabled={busy} className="btn-primary w-full">
            {busy ? <><LoaderCircle size={18} className="animate-spin" /> Signing in...</> : "Sign in"}
          </button>
        </form>
      </motion.div>
    </div>
  );
}
