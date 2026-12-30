import { useState, type FormEvent } from "react";
import { BookOpen, CircleCheck, CircleHelp, Download, ThumbsDown, ThumbsUp, TriangleAlert } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { api, messageOf, type Application, type RuleResult } from "../lib/api";
import { usePolicy } from "../lib/policy";
import Calculator from "./Calculator";
import type { StepProps } from "./DocumentsStep";
import { ErrorNote } from "./ui";

function look(passed: boolean | null) {
  if (passed) return { Icon: CircleCheck, text: "OK", colour: "text-emerald-300", border: "!border-emerald-300/40" };
  if (passed === null) return { Icon: CircleHelp, text: "You decide", colour: "text-sky-300", border: "!border-sky-300/50" };
  return { Icon: TriangleAlert, text: "Look closer", colour: "text-rose-300", border: "!border-rose-300/60" };
}

function RuleCard({ result, clause, order }: { result: RuleResult; clause?: string; order: number }) {
  const [open, setOpen] = useState(false);
  const { Icon, text, colour, border } = look(result.passed);
  return (
    <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: order * 0.15 }} className={`glass p-6 ${border}`}>
      <p className={`flex items-center gap-2 font-semibold ${colour}`}><Icon size={22} /> {text}</p>
      <p className="mt-4 text-3xl font-bold tabular-nums first-letter:uppercase">{result.input_value}</p>
      <p className="mt-1 text-slate-200">{result.rule}</p>
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-slate-300 hover:text-white">
        <BookOpen size={15} /> Policy clause {result.clause}
      </button>
      <AnimatePresence>
        {open && clause && (
          <motion.p initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden text-sm text-slate-200">
            <span className="block pt-3">{clause}</span>
          </motion.p>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

function Decision({ application, onChange }: StepProps) {
  const [choice, setChoice] = useState<"approved" | "rejected" | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (application.decision) {
    const { decision, officer, reason } = application.decision;
    const yes = decision === "approved";
    return (
      <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} className="glass flex flex-wrap items-center gap-8 p-8">
        <motion.p initial={{ scale: 2.2, opacity: 0, rotate: 0 }} animate={{ scale: 1, opacity: 1, rotate: -8 }} transition={{ type: "spring", stiffness: 260, damping: 16, delay: 0.2 }}
          className={`rounded-lg border-4 px-5 py-2 font-serif text-4xl font-bold uppercase ${yes ? "border-emerald-300 text-emerald-300" : "border-rose-300 text-rose-300"}`}>{decision}</motion.p>
        <div className="min-w-0 flex-1 basis-60">
          <p className="font-semibold">Decided by {officer}</p>
          <p className="mt-1 break-words text-slate-200">{reason}</p>
        </div>
      </motion.div>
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
  const option = (value: "approved" | "rejected", on: string) => `flex items-center justify-center gap-3 rounded-2xl border-2 p-5 text-lg font-semibold transition active:scale-95 ${
    choice === value ? on : "border-white/20 bg-white/5 hover:border-white/50"}`;
  return (
    <form onSubmit={submit} className="glass space-y-5 p-6 md:p-8">
      <div className="grid gap-4 sm:grid-cols-2" role="group" aria-label="Your decision">
        <button type="button" aria-pressed={choice === "approved"} onClick={() => setChoice("approved")} className={option("approved", "border-emerald-300 bg-emerald-400/20 text-emerald-200")}><ThumbsUp /> Approve</button>
        <button type="button" aria-pressed={choice === "rejected"} onClick={() => setChoice("rejected")} className={option("rejected", "border-rose-300 bg-rose-400/20 text-rose-200")}><ThumbsDown /> Reject</button>
      </div>
      <div>
        <label htmlFor="reason" className="field-label">Reason (at least 10 letters)</label>
        <textarea id="reason" value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} rows={3} placeholder="Write what you based the decision on." className="field h-auto py-3" />
      </div>
      <ErrorNote>{error}</ErrorNote>
      <button disabled={busy} className="btn-primary">Record decision</button>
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
        <h2 className="mb-5 font-serif text-3xl font-bold">
          {flagged ? `${flagged} of ${results.length} checks ${flagged === 1 ? "needs" : "need"} your attention` : `All ${results.length} checks are OK`}
        </h2>
        <div className="grid items-start gap-5 md:grid-cols-3">
          {results.map((result, index) => (
            <RuleCard key={result.rule} result={result} order={index} clause={clauses.find((clause) => clause.number === result.clause)?.text} />
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-2 font-serif text-3xl font-bold">What would fit?</h2>
        <p className="mb-5 text-slate-100 drop-shadow">Try a smaller loan or more months with this person's numbers. Nothing here is saved.</p>
        <Calculator start={{ salary: value("gross_salary"), existing_emi: value("existing_emi"), amount: Number(application.amount),
          annual_rate: Number(application.annual_rate), months: application.months }} />
      </section>

      <section>
        <div className="mb-5 flex items-center justify-between gap-4">
          <h2 className="font-serif text-3xl font-bold">Draft memo</h2>
          <a href={`data:text/plain;charset=utf-8,${encodeURIComponent(memo)}`} download={`memo-${application.id}.txt`} className="btn-glass !px-4 !py-2 text-sm"><Download size={16} /> Download</a>
        </div>
        <p className="whitespace-pre-wrap break-words rounded-lg bg-amber-50 p-6 text-sm leading-relaxed text-slate-900 shadow-2xl md:p-10">{memo}</p>
      </section>

      <section>
        <h2 className="mb-5 font-serif text-3xl font-bold">Decision</h2>
        <Decision {...props} />
      </section>
    </>
  );
}
