import { useEffect, useState, type FormEvent } from "react";
import { ChevronRight, Plus, Search } from "lucide-react";
import { motion } from "motion/react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorNote, Modal, rise, statusName, StatusTag } from "../components/ui";
import { api, messageOf, type Application, type Row, type Status } from "../lib/api";
import { rupees } from "../lib/format";

const FILTERS: Status[] = ["new", "extracted", "reviewed", "approved", "rejected"];

function NewApplication({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    try {
      const made = await api<Application>("POST", "/applications", Object.fromEntries(form));
      navigate(`/applications/${made.id}`);
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  };
  return (
    <Modal title="New application" onClose={onClose}>
      <form onSubmit={submit} className="space-y-5">
        <div>
          <label htmlFor="name" className="field-label">Applicant name</label>
          <input id="name" name="applicant_name" required maxLength={500} autoFocus autoComplete="off" className="field" />
        </div>
        <div>
          <label htmlFor="amount" className="field-label">Loan amount (₹)</label>
          <input id="amount" name="amount" type="number" required min={1} step="0.01" defaultValue={100000} className="field" />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="rate" className="field-label">Interest a year (%)</label>
            <input id="rate" name="annual_rate" type="number" required min={0} max={50} step="0.01" defaultValue={12} className="field" />
          </div>
          <div>
            <label htmlFor="months" className="field-label">Months to repay</label>
            <input id="months" name="months" type="number" required min={1} max={360} defaultValue={24} className="field" />
          </div>
        </div>
        <ErrorNote>{error}</ErrorNote>
        <button disabled={busy} className="btn-primary w-full">Create application</button>
      </form>
    </Modal>
  );
}

export default function ApplicationsPage() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<Status | null>(null);
  const [adding, setAdding] = useState(false);
  useEffect(() => { api<Row[]>("GET", "/applications").then(setRows, (problem) => setError(messageOf(problem))); }, []);

  const wanted = search.trim().toLowerCase();
  const matching = (rows ?? []).filter((row) => row.applicant_name.toLowerCase().includes(wanted) || String(row.id) === wanted);
  const shown = matching.filter((row) => !filter || row.status === filter);
  const chip = (on: boolean) => `rounded-full border px-4 py-2 text-sm font-medium transition ${on
    ? "border-emerald-300 bg-emerald-400 text-slate-950" : "border-white/20 bg-slate-950/60 hover:border-white/50"}`;

  return (
    <div className="page">
      <motion.div {...rise} className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="title">Loan applications</h1>
        <button onClick={() => setAdding(true)} className="btn-primary"><Plus size={18} /> New application</button>
      </motion.div>
      <div className="mt-8 space-y-4">
        <div className="relative">
          <Search size={18} className="pointer-events-none absolute left-4 top-3.5 z-10 text-slate-300" />
          <input value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search by name or number" placeholder="Search by name or number" className="field !bg-slate-950/70 pl-11" />
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by status">
          <button onClick={() => setFilter(null)} aria-pressed={!filter} className={chip(!filter)}>All {matching.length}</button>
          {FILTERS.map((status) => (
            <button key={status} onClick={() => setFilter(filter === status ? null : status)} aria-pressed={filter === status} className={chip(filter === status)}>
              {statusName(status)} {matching.filter((row) => row.status === status).length}
            </button>
          ))}
        </div>
        <ErrorNote>{error}</ErrorNote>
        <ul className="space-y-3">
          {shown.map((row, index) => (
            <motion.li key={row.id} layout initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index, 10) * 0.04 }}>
              <Link to={`/applications/${row.id}`} className="group flex items-center gap-4 rounded-2xl border border-white/15 bg-slate-950/75 p-4 transition hover:border-emerald-300 sm:px-6">
                <span className="grid size-11 shrink-0 place-items-center rounded-full bg-emerald-400/15 font-semibold text-emerald-200">{row.id}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-lg font-semibold">{row.applicant_name}</span>
                  <span className="text-sm text-slate-300">{rupees(row.amount)} over {row.months} months</span>
                </span>
                <StatusTag status={row.status} />
                <ChevronRight className="hidden text-slate-400 transition group-hover:translate-x-1 group-hover:text-emerald-300 sm:block" />
              </Link>
            </motion.li>
          ))}
        </ul>
        {rows && shown.length === 0 && (
          <div className="glass p-10 text-center">
            <p className="text-lg font-semibold">{rows.length ? "No application matches." : "No applications yet"}</p>
            {!rows.length && <p className="mt-2 text-slate-300">Create the first one, then add a salary slip and a credit report.</p>}
          </div>
        )}
      </div>
      {adding && <NewApplication onClose={() => setAdding(false)} />}
    </div>
  );
}
