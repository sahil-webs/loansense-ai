import { useEffect, useState, type FormEvent } from "react";
import { ErrorNote, Modal } from "../components/ui";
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
      <form onSubmit={submit} className="space-y-4">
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
          {[["officer", "Officer: reviews loans"], ["admin", "Admin: manages users"]].map(([role, text], index) => (
            <label key={role} className="flex cursor-pointer items-center gap-2 py-1">
              <input type="radio" name="role" value={role} defaultChecked={index === 0} className="size-4 accent-brand" /> {text}
            </label>
          ))}
        </fieldset>
        <ErrorNote>{error}</ErrorNote>
        <button className="btn-main w-full">Add user</button>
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
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1>Users</h1>
          <p className="mt-1 text-muted">Officers review loans. Admins manage accounts and cannot see loans.</p>
        </div>
        <button onClick={() => setAdding(true)} className="btn-main">Add user</button>
      </div>
      <ErrorNote>{error}</ErrorNote>
      {accounts.length > 0 && (
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full">
            <thead><tr><th>Username</th><th>Role</th><th>Status</th><th /></tr></thead>
            <tbody>
              {accounts.map((account) => (
                <tr key={account.id}>
                  <td className="font-medium">{account.username}</td>
                  <td className="capitalize">{account.role}</td>
                  <td className={account.active ? "" : "text-muted"}>{account.active ? "Active" : "Disabled"}</td>
                  <td className="text-right text-sm">
                    {account.username === user?.username ? <span className="text-muted">You</span> : (
                      <button onClick={() => toggle(account)} aria-label={`${account.active ? "Disable" : "Enable"} ${account.username}`} className="btn-text">{account.active ? "Disable" : "Enable"}</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && <AddUser onClose={() => setAdding(false)} onAdded={load} />}
    </div>
  );
}
