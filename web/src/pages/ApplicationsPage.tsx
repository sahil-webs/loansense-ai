import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorNote, Modal, statusName, StatusTag } from "../components/ui";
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
      <form onSubmit={submit} className="space-y-4">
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
        <button disabled={busy} className="btn-main w-full">Create application</button>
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
  const shown = (rows ?? []).filter((row) => (!filter || row.status === filter)
    && (row.applicant_name.toLowerCase().includes(wanted) || String(row.id) === wanted));

  return (
    <div className="page">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1>Loan applications</h1>
        <button onClick={() => setAdding(true)} className="btn-main">New application</button>
      </div>
      <div className="mb-4 flex flex-wrap gap-3">
        <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search by name or number" placeholder="Search by name or number" className="field sm:!w-72" />
        <select value={filter ?? ""} onChange={(event) => setFilter((event.target.value || null) as Status | null)} aria-label="Status" className="field sm:!w-52">
          <option value="">All statuses</option>
          {FILTERS.map((status) => <option key={status} value={status}>{statusName(status)}</option>)}
        </select>
      </div>
      <ErrorNote>{error}</ErrorNote>
      {shown.length > 0 && (
        <div className="panel overflow-x-auto">
          <table className="w-full">
            <thead><tr><th className="hidden sm:table-cell">No.</th><th>Applicant</th><th className="!text-right">Loan</th><th className="hidden sm:table-cell">Months</th><th>Status</th></tr></thead>
            <tbody>
              {shown.map((row) => (
                <tr key={row.id} className="hover:bg-page">
                  <td className="hidden tabular-nums text-muted sm:table-cell">{row.id}</td>
                  <td className="break-words"><Link to={`/applications/${row.id}`} className="btn-text">{row.applicant_name}</Link></td>
                  <td className="text-right tabular-nums">{rupees(row.amount)}</td>
                  <td className="hidden tabular-nums sm:table-cell">{row.months}</td>
                  <td><StatusTag status={row.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {rows && shown.length === 0 && (
        <p className="panel p-8 text-center text-muted">{rows.length ? "No application matches." : "No applications yet. Create the first one to start."}</p>
      )}
      {adding && <NewApplication onClose={() => setAdding(false)} />}
    </div>
  );
}
