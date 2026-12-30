import { useState, type FormEvent } from "react";
import { Pencil, TriangleAlert } from "lucide-react";
import { motion } from "motion/react";
import { api, messageOf, type Application, type Field } from "../lib/api";
import { rupees } from "../lib/format";
import { useSeconds } from "../lib/useSeconds";
import type { StepProps } from "./DocumentsStep";
import { ErrorNote } from "./ui";

const FIELDS: Record<string, [label: string, source: string]> = {
  gross_salary: ["Gross monthly salary", "Salary slip"],
  loan_emi: ["EMI on the salary slip", "Salary slip"],
  credit_score: ["Credit score", "Credit report"],
  report_emi: ["Active EMIs in the credit report", "Credit report"],
  overdue: ["Overdue amount", "Credit report"],
  existing_emi: ["Total of all existing EMIs", "Both documents"],
};
const show = (field: Field) => field.name === "credit_score" ? field.value : rupees(field.value ?? 0);

function ValueForm({ field, onChange, onDone }: { field: Field; onChange: StepProps["onChange"]; onDone?: () => void }) {
  const [value, setValue] = useState(field.value ?? "");
  const [error, setError] = useState("");
  const save = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const changed = await api<Application>("PATCH", `/fields/${field.id}`, { value: value.replaceAll(",", "") });
      onDone?.();
      onChange(changed);
    } catch (problem) {
      setError(messageOf(problem));
    }
  };
  return (
    <form onSubmit={save} className="space-y-3">
      <div className="flex gap-2">
        <input value={value} onChange={(event) => setValue(event.target.value)} aria-label={FIELDS[field.name][0]} maxLength={20} className="field min-w-0 flex-1"
          placeholder={field.name === "credit_score" ? "300 to 900, or: no history" : "In rupees"} />
        <button className="btn-primary !px-5">Save</button>
      </div>
      <ErrorNote>{error}</ErrorNote>
    </form>
  );
}

function Problem({ field, all }: { field: Field; all: Field[] }) {
  const label = FIELDS[field.name][0];
  if (field.name === "existing_emi") {
    const value = (name: string) => { const found = all.find((other) => other.name === name)?.value; return found ? rupees(found) : "nothing"; };
    return <><b>The slip shows an EMI of {value("loan_emi")}, but the credit report shows {value("report_emi")}.</b> Find out why, then enter the total of all EMIs.</>;
  }
  return field.value === null ? <><b>{label} was not found.</b> Please type it in.</> : <><b>{label} was hard to read.</b> Compare it with the document, then save it.</>;
}

export default function ValuesStep({ application, onChange }: StepProps) {
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const seconds = useSeconds(busy);
  const [error, setError] = useState("");
  const waiting = application.fields.filter((field) => field.needs_check);
  const decided = application.decision !== null;

  const review = async () => {
    setBusy(true);
    setError("");
    try {
      onChange(await api<Application>("POST", `/applications/${application.id}/review`));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (problem) {
      setError(messageOf(problem));
    }
    setBusy(false);
  };

  return (
    <section>
      <h2 className="mb-5 font-serif text-3xl font-bold">Values from the documents</h2>
      <div className="space-y-4">
        {waiting.map((field) => (
          <motion.div key={field.id} layout initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}
            className="grid items-center gap-4 rounded-3xl border border-amber-300/60 bg-amber-950/80 p-5 md:grid-cols-2 md:p-6">
            <p className="flex gap-3 text-amber-50"><TriangleAlert className="shrink-0 text-amber-300" /> <span><Problem field={field} all={application.fields} /></span></p>
            <ValueForm field={field} onChange={onChange} />
          </motion.div>
        ))}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {application.fields.filter((field) => !field.needs_check).map((field) => {
            const [label, source] = FIELDS[field.name];
            return (
              <motion.div key={field.id} layout className="glass group p-5">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm text-slate-300">{label}</p>
                  {!decided && (
                    <button onClick={() => setEditing(editing === field.id ? null : field.id)} aria-label={`Change ${label}`} title="Change"
                      className="-m-1 rounded-full p-2 text-slate-300 hover:bg-white/10 hover:text-white"><Pencil size={15} /></button>
                  )}
                </div>
                {editing === field.id ? <div className="mt-3"><ValueForm field={field} onChange={onChange} onDone={() => setEditing(null)} /></div>
                  : <p className="mt-1 text-2xl font-semibold tabular-nums first-letter:uppercase">{show(field)}</p>}
                <p className="mt-2 text-xs text-slate-400">
                  {field.corrected_by ? `Saved by ${field.corrected_by}${field.original_value ? `, read as ${field.original_value}` : ""}` : source}
                </p>
              </motion.div>
            );
          })}
        </div>
      </div>

      {application.report_loans.length > 0 && (
        <div className="glass mt-6 overflow-x-auto p-6">
          <h3 className="mb-3 text-lg font-semibold">Loans in the credit report</h3>
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="text-slate-300"><tr>{["Lender", "Type", "Status", "EMI", "Overdue"].map((name) => <th key={name} className="py-2 pr-4 font-medium">{name}</th>)}</tr></thead>
            <tbody>
              {application.report_loans.map((loan, index) => (
                <tr key={index} className="border-t border-white/10">
                  <td className="py-3 pr-4 font-medium">{loan.lender}</td><td className="pr-4">{loan.kind}</td><td className="pr-4">{loan.active ? "Active" : "Closed"}</td>
                  <td className="pr-4 tabular-nums">{rupees(loan.emi)}</td>
                  <td className={`tabular-nums ${Number(loan.overdue) ? "font-semibold text-rose-300" : ""}`}>{rupees(loan.overdue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {application.status === "extracted" && (
        <div className="mt-8 flex flex-col items-center gap-4 text-center">
          <ErrorNote>{error}</ErrorNote>
          <button onClick={review} disabled={busy || waiting.length > 0} className="btn-primary px-10 py-4 text-lg">
            {busy ? `Reviewing, ${seconds} s` : "Run review"}
          </button>
          <p className="text-sm text-slate-100 drop-shadow">
            {waiting.length ? "Save the highlighted values first." : busy ? "The AI notes can take a minute on this computer." : "Do the values match the papers? Then run the review."}
          </p>
        </div>
      )}
    </section>
  );
}
