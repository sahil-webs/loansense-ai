import { useRef, useState, type DragEvent } from "react";
import { api, ApiError, messageOf, type Application } from "../lib/api";
import { ErrorNote } from "./ui";

export interface StepProps { application: Application; onChange: (application: Application) => void }

interface DropBoxProps extends StepProps {
  title: string; hint: string; kind: string; path: string;
  /** The credit report needs the applicant's consent first. */
  needsConsent?: boolean;
}

function DropBox({ application, onChange, title, hint, kind, path, needsConsent }: DropBoxProps) {
  const input = useRef<HTMLInputElement>(null);
  const [consent, setConsent] = useState(false);
  const [over, setOver] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [doubted, setDoubted] = useState(false);
  const locked = busy || (needsConsent && !consent);

  const upload = async (chosen: File, confirmed = false) => {
    setFile(chosen);
    setBusy(true);
    setError("");
    setDoubted(false);
    const form = new FormData();
    form.set("file", chosen);
    form.set("confirmed", String(confirmed));
    if (needsConsent) form.set("consent", String(consent));
    try {
      onChange(await api<Application>("POST", `/applications/${application.id}${path}`, form));
    } catch (problem) {
      setError(messageOf(problem));
      setDoubted(problem instanceof ApiError && problem.status === 409 && !confirmed);
    }
    setBusy(false);
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    if (!locked && event.dataTransfer.files[0]) upload(event.dataTransfer.files[0]);
  };

  if (application.documents.includes(kind)) return (
    <div className="panel p-5">
      <h2>{title}</h2>
      <p className="mt-2 font-medium text-good">{title} read</p>
      <p className="text-sm text-muted">You can check the values in the next step.</p>
    </div>
  );

  return (
    <div className="panel p-5">
      <h2>{title}</h2>
      <p className="mt-1 text-sm text-muted">{hint}</p>
      {needsConsent && (
        <label className="mt-3 flex cursor-pointer items-center gap-2 text-sm">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} className="size-4 accent-brand" />
          The applicant agreed to a credit check
        </label>
      )}
      <div onDragOver={(event) => { event.preventDefault(); if (!locked) setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}
        className={`mt-4 rounded border border-dashed px-4 py-8 text-center ${over ? "border-brand bg-brand/5" : "border-[#8593a3]"}`}>
        {busy && file ? <p className="break-words">Reading {file.name}...</p> : (
          <>
            <button type="button" disabled={locked} onClick={() => input.current?.click()} className="btn">Choose file</button>
            <p className="mt-3 text-sm text-muted">{needsConsent && !consent ? "Tick the box above first" : "Or drop it here. PDF, photo or text file, up to 10 MB."}</p>
          </>
        )}
      </div>
      <input ref={input} type="file" accept=".pdf,.png,.jpg,.jpeg,.txt" hidden aria-label={title}
        onChange={(event) => { const chosen = event.target.files?.[0]; event.target.value = ""; if (chosen) upload(chosen); }} />
      {error && (
        <div className="mt-4 space-y-3">
          <ErrorNote>{error}</ErrorNote>
          {doubted && file && <button onClick={() => upload(file, true)} className="btn">I checked: use this document</button>}
        </div>
      )}
    </div>
  );
}

export default function DocumentsStep(props: StepProps) {
  return (
    <div className="grid items-start gap-6 md:grid-cols-2">
      <DropBox {...props} title="Salary slip" hint="Not more than two months old." kind="salary_slip" path="/documents" />
      <DropBox {...props} title="Credit report" hint="Ask the applicant before you check it." kind="credit_report" path="/credit-report" needsConsent />
    </div>
  );
}
