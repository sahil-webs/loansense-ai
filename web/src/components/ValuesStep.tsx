import { useState, type FormEvent } from "react";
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
    <form onSubmit={save} className="space-y-2">
      <div className="flex gap-2">
        <input value={value} onChange={(event) => setValue(event.target.value)} aria-label={FIELDS[field.name][0]} maxLength={20} className="field min-w-0 flex-1"
          placeholder={field.name === "credit_score" ? "300 to 900, or: no history" : "In rupees"} />
        <button className="btn-main">Save</button>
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
      <h2 className="mb-3">Values from the documents</h2>
      {waiting.map((field) => (
        <div key={field.id} className="mb-4 grid items-center gap-4 rounded border border-warn/50 bg-[#fff8e8] p-4 md:grid-cols-2">
          <p><Problem field={field} all={application.fields} /></p>
          <ValueForm field={field} onChange={onChange} />
        </div>
      ))}
      <div className="panel overflow-x-auto">
        <table className="w-full">
          <thead><tr><th>Field</th><th>Value</th><th className="hidden sm:table-cell">Source</th><th /></tr></thead>
          <tbody>
            {application.fields.filter((field) => !field.needs_check).map((field) => {
              const [label, source] = FIELDS[field.name];
              const open = editing === field.id;
              return (
                <tr key={field.id}>
                  <td>{label}</td>
                  <td className="font-medium tabular-nums">
                    {open ? <ValueForm field={field} onChange={onChange} onDone={() => setEditing(null)} /> : <span className="inline-block first-letter:uppercase">{show(field)}</span>}
                  </td>
                  <td className="hidden text-sm text-muted sm:table-cell">
                    {field.corrected_by ? `Saved by ${field.corrected_by}${field.original_value ? `, read as ${field.original_value}` : ""}` : source}
                  </td>
                  <td className="text-right">
                    {!decided && <button onClick={() => setEditing(open ? null : field.id)} aria-label={`Change ${label}`} className="btn-text text-sm">{open ? "Cancel" : "Change"}</button>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {application.report_loans.length > 0 && (
        <>
          <h2 className="mb-3 mt-8">Loans in the credit report</h2>
          <div className="panel overflow-x-auto">
            <table className="w-full min-w-[34rem]">
              <thead><tr><th>Lender</th><th>Type</th><th>Status</th><th className="!text-right">EMI</th><th className="!text-right">Overdue</th></tr></thead>
              <tbody>
                {application.report_loans.map((loan, index) => (
                  <tr key={index}>
                    <td>{loan.lender}</td><td>{loan.kind}</td><td>{loan.active ? "Active" : "Closed"}</td>
                    <td className="text-right tabular-nums">{rupees(loan.emi)}</td>
                    <td className={`text-right tabular-nums ${Number(loan.overdue) ? "font-medium text-bad" : ""}`}>{rupees(loan.overdue)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {application.status === "extracted" && (
        <div className="mt-6 space-y-3">
          <ErrorNote>{error}</ErrorNote>
          <div className="flex flex-wrap items-center gap-4">
            <button onClick={review} disabled={busy || waiting.length > 0} className="btn-main">{busy ? `Reviewing, ${seconds} s` : "Run review"}</button>
            <p className="text-sm text-muted">
              {waiting.length ? "Save the highlighted values first." : busy ? "The AI notes can take a minute on this computer." : "Check that the values match the papers first."}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}
