import { useRef, useState, type DragEvent } from "react";
import { CircleCheck, FileText, FileUp } from "lucide-react";
import { motion } from "motion/react";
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
    <motion.div initial={{ scale: 0.96 }} animate={{ scale: 1 }} className="glass flex flex-col items-center justify-center gap-3 !border-emerald-300/60 p-8 text-center">
      <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 200 }}><CircleCheck size={52} className="text-emerald-300" /></motion.span>
      <p className="text-xl font-semibold">{title} read</p>
      <p className="text-slate-300">You can check the values in the next step.</p>
    </motion.div>
  );

  return (
    <div className="glass p-6">
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-slate-300">{hint}</p>
      {needsConsent && (
        <label className="mt-4 flex cursor-pointer items-center gap-3 rounded-xl bg-white/8 p-3 text-sm font-medium">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} className="size-5 accent-emerald-400" />
          The applicant agreed to a credit check
        </label>
      )}
      <button type="button" disabled={locked} onClick={() => input.current?.click()} onDragOver={(event) => { event.preventDefault(); if (!locked) setOver(true); }}
        onDragLeave={() => setOver(false)} onDrop={drop}
        className={`relative mt-4 flex h-52 w-full flex-col items-center justify-center gap-3 overflow-hidden rounded-2xl border-2 border-dashed p-4 transition ${
          over ? "scale-[1.02] border-emerald-300 bg-emerald-400/15" : "border-white/30 enabled:hover:border-emerald-300 enabled:hover:bg-white/5"} ${locked && !busy ? "opacity-50" : ""}`}>
        {busy && file ? (
          <>
            <FileText size={44} className="text-emerald-300" />
            <span className="max-w-full truncate font-medium">Reading {file.name}...</span>
            <span className="absolute inset-x-0 h-0.5 animate-scan bg-emerald-300 shadow-[0_0_18px_4px] shadow-emerald-400/70" />
          </>
        ) : (
          <>
            <FileUp size={40} className={over ? "text-emerald-300" : "text-slate-300"} />
            <span className="font-medium">{needsConsent && !consent ? "Tick the box above first" : "Drop the file here, or click to choose"}</span>
            <span className="text-xs text-slate-300">PDF, photo or text file, up to 10 MB</span>
          </>
        )}
      </button>
      <input ref={input} type="file" accept=".pdf,.png,.jpg,.jpeg,.txt" hidden aria-label={title}
        onChange={(event) => { const chosen = event.target.files?.[0]; event.target.value = ""; if (chosen) upload(chosen); }} />
      {error && (
        <div className="mt-4 space-y-3">
          <ErrorNote>{error}</ErrorNote>
          {doubted && file && <button onClick={() => upload(file, true)} className="btn-glass w-full">I checked: use this document</button>}
        </div>
      )}
    </div>
  );
}

export default function DocumentsStep(props: StepProps) {
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <DropBox {...props} title="Salary slip" hint="Not more than two months old." kind="salary_slip" path="/documents" />
      <DropBox {...props} title="Credit report" hint="Ask the applicant before you check it." kind="credit_report" path="/credit-report" needsConsent />
    </div>
  );
}
