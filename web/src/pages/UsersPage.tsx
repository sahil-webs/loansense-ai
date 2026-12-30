import { useEffect, useState, type FormEvent } from "react";
import { UserPlus } from "lucide-react";
import { motion } from "motion/react";
import { ErrorNote, Modal, rise } from "../components/ui";
import { api, messageOf, type Account } from "../lib/api";
import { useSession } from "../lib/session";

function AddUser({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const [error, setError] = useState("");
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    try {
      await api("POST", "/users", Object.fromEntries(new FormData(event.currentTarget)));
      onAdded();
      onClose();
    } catch (problem) {
      setError(messageOf(problem));
    }
  };
  return (
    <Modal title="Add a user" onClose={onClose}>
      <form onSubmit={submit} className="space-y-5">
        <div>
          <label htmlFor="new-username" className="field-label">Username (letters, numbers, . _ -)</label>
          <input id="new-username" name="username" required minLength={3} maxLength={50} autoFocus autoComplete="off" autoCapitalize="none" className="field" />
        </div>
        <div>
          <label htmlFor="new-password" className="field-label">Password (at least 10 characters)</label>
          <input id="new-password" name="password" type="password" required minLength={10} autoComplete="new-password" className="field" />
        </div>
        <fieldset>
          <legend className="field-label">Role</legend>
          <div className="grid grid-cols-2 gap-3">
            {[["officer", "Reviews loans"], ["admin", "Manages users"]].map(([role, text], index) => (
              <label key={role} className="cursor-pointer rounded-xl border border-white/20 p-3 transition has-checked:border-emerald-300 has-checked:bg-emerald-400/15 has-focus-visible:outline-2">
                <input type="radio" name="role" value={role} defaultChecked={index === 0} className="sr-only" />
                <span className="block font-semibold capitalize">{role}</span><span className="text-sm text-slate-300">{text}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <ErrorNote>{error}</ErrorNote>
        <button className="btn-primary w-full">Add user</button>
      </form>
    </Modal>
  );
}

export default function UsersPage() {
  const { user } = useSession();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const load = () => { api<Account[]>("GET", "/users").then(setAccounts, (problem) => setError(messageOf(problem))); };
  useEffect(load, []);
  const toggle = async (account: Account) => {
    setError("");
    try {
      const changed = await api<Account>("PATCH", `/users/${account.id}`, { active: !account.active });
      setAccounts((now) => now.map((other) => other.id === changed.id ? changed : other));
    } catch (problem) {
      setError(messageOf(problem));
    }
  };
  return (
    <div className="page">
      <motion.div {...rise} className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title">Users</h1>
          <p className="mt-2 text-lg text-slate-100 drop-shadow">Officers review loans. Admins manage accounts and cannot see loans.</p>
        </div>
        <button onClick={() => setAdding(true)} className="btn-primary"><UserPlus size={18} /> Add user</button>
      </motion.div>
      <div className="mt-8 space-y-4">
        <ErrorNote>{error}</ErrorNote>
        {accounts.map((account, index) => {
          const me = account.username === user?.username;
          return (
            <motion.div key={account.id} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index, 10) * 0.05 }} className="glass flex items-center gap-4 !rounded-2xl p-4 sm:px-6">
              <span className={`grid size-11 shrink-0 place-items-center rounded-full font-semibold uppercase ${account.active ? "bg-emerald-400/20 text-emerald-200" : "bg-white/10 text-slate-400"}`}>{account.username[0]}</span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-lg font-semibold">{account.username}{me && " (you)"}</span>
                <span className="text-sm capitalize text-slate-300">{account.role}</span>
              </span>
              <span className="text-sm text-slate-300">{account.active ? "Active" : "Disabled"}</span>
              <button role="switch" aria-checked={account.active} disabled={me} onClick={() => toggle(account)} aria-label={`${account.username} can sign in`}
                className={`flex h-7 w-12 items-center rounded-full p-1 transition-colors disabled:opacity-40 ${account.active ? "justify-end bg-emerald-400" : "bg-white/25"}`}>
                <motion.span layout transition={{ type: "spring", stiffness: 500, damping: 30 }} className="size-5 rounded-full bg-white shadow" />
              </button>
            </motion.div>
          );
        })}
      </div>
      {adding && <AddUser onClose={() => setAdding(false)} onAdded={load} />}
    </div>
  );
}
