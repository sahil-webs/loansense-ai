import { useState, type FormEvent } from "react";
import { api, messageOf, type Application } from "../lib/api";
import { usePolicy } from "../lib/policy";
import Calculator from "./Calculator";
import type { StepProps } from "./DocumentsStep";
import { ErrorNote } from "./ui";

function outcome(passed: boolean | null) {
  if (passed) return <span className="font-medium text-good">OK</span>;
  return passed === null ? <span className="font-medium text-warn">You decide</span> : <span className="font-medium text-bad">Look closer</span>;
}

function Decision({ application, onChange }: StepProps) {
  const [choice, setChoice] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (application.decision) {
    const { decision, officer, reason } = application.decision;
    return (
      <div className="panel p-5">
        <p className={`font-semibold ${decision === "approved" ? "text-good" : "text-bad"}`}>{decision === "approved" ? "Approved" : "Rejected"} by {officer}</p>
        <p className="mt-1 break-words">{reason}</p>
      </div>
    );
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!choice) { setError("Choose approve or reject."); return; }
    setBusy(true);
    try {
      onChange(await api<Application>("POST", `/applications/${application.id}/decision`, { decision: choice, reason }));
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="panel space-y-4 p-5">
      <fieldset className="flex gap-6">
        <legend className="field-label">Your decision</legend>
        {[["approved", "Approve"], ["rejected", "Reject"]].map(([value, label]) => (
          <label key={value} className="flex cursor-pointer items-center gap-2">
            <input type="radio" name="decision" value={value} checked={choice === value} onChange={() => setChoice(value)} className="size-4 accent-brand" /> {label}
          </label>
        ))}
      </fieldset>
      <div>
        <label htmlFor="reason" className="field-label">Reason (at least 10 letters)</label>
        <textarea id="reason" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} rows={3} className="field h-auto py-2" />
      </div>
      <ErrorNote>{error}</ErrorNote>
      <button disabled={busy} className="btn-main">Record decision</button>
    </form>
  );
}

export default function ReviewStep(props: StepProps) {
  const { application } = props;
  const { clauses } = usePolicy();
  const results = application.rule_results;
  const flagged = results.filter((result) => result.passed !== true).length;
  const value = (name: string) => Number(application.fields.find((field) => field.name === name)?.value ?? 0);
  const memo = application.memo!.text;

  return (
    <>
      <section>
        <h2 className="mb-3">{flagged ? `${flagged} of ${results.length} checks ${flagged === 1 ? "needs" : "need"} your attention` : `All ${results.length} checks are OK`}</h2>
        <div className="panel overflow-x-auto">
          <table className="w-full">
            <thead><tr><th>Rule</th><th>Found</th><th>Result</th></tr></thead>
            <tbody>
              {results.map((result) => (
                <tr key={result.rule} className="align-top">
                  <td>
                    {result.rule}
                    <details className="mt-1 text-sm text-muted">
                      <summary>Policy clause {result.clause}</summary>
                      <p className="mt-1 max-w-xl">{clauses.find((clause) => clause.number === result.clause)?.text}</p>
                    </details>
                  </td>
                  <td className="tabular-nums"><span className="inline-block first-letter:uppercase">{result.input_value}</span></td>
                  <td className="whitespace-nowrap">{outcome(result.passed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2>Draft memo</h2>
          <a href={`data:text/plain;charset=utf-8,${encodeURIComponent(memo)}`} download={`memo-${application.id}.txt`} className="btn-text text-sm">Download</a>
        </div>
        <p className="panel whitespace-pre-wrap break-words p-5 text-sm">{memo}</p>
      </section>

      <details>
        <summary className="text-lg font-semibold">Try a different amount or time</summary>
        <p className="mb-3 mt-1 text-sm text-muted">Uses this person's numbers. Nothing here is saved.</p>
        <Calculator start={{ salary: value("gross_salary"), existing_emi: value("existing_emi"), amount: Number(application.amount),
          annual_rate: Number(application.annual_rate), months: application.months }} />
      </details>

      <section>
        <h2 className="mb-3">Decision</h2>
        <Decision {...props} />
      </section>
    </>
  );
}
