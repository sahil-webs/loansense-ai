import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ErrorNote } from "../components/ui";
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
    <div className="mx-auto max-w-sm px-4 py-16">
      <div className="panel p-6 sm:p-8">
        <h1>Sign in</h1>
        <p className="mt-1 text-sm text-muted">Loan review for society staff</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="username" className="field-label">Username</label>
            <input id="username" name="username" autoComplete="username" autoCapitalize="none" autoFocus required className="field" />
          </div>
          <div>
            <div className="flex justify-between">
              <label htmlFor="password" className="field-label">Password</label>
              <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} className="btn-text mb-1.5 text-sm">{show ? "Hide" : "Show"}</button>
            </div>
            <input id="password" name="password" type={show ? "text" : "password"} autoComplete="current-password" required className="field" />
          </div>
          <ErrorNote>{error}</ErrorNote>
          <button disabled={busy} className="btn-main w-full">{busy ? "Signing in..." : "Sign in"}</button>
        </form>
      </div>
      <p className="mt-4 text-sm text-muted">Practice system with fake data. Never enter real member records, Aadhaar or PAN.</p>
    </div>
  );
}
