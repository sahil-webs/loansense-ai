import { useEffect, useState } from "react";
import { ArrowLeft, Check } from "lucide-react";
import { motion } from "motion/react";
import { Link, useParams } from "react-router-dom";
import DocumentsStep from "../components/DocumentsStep";
import ReviewStep from "../components/ReviewStep";
import { ErrorNote, rise, StatusTag } from "../components/ui";
import ValuesStep from "../components/ValuesStep";
import { api, messageOf, type Application, type Status } from "../lib/api";
import { rupees } from "../lib/format";

const STEPS = ["Documents", "Check values", "Review", "Decision"];
const DONE: Record<Status, number> = { new: 0, extracted: 1, reviewed: 3, approved: 4, rejected: 4 };

function Steps({ status }: { status: Status }) {
  const done = DONE[status];
  return (
    <ol className="my-10 flex">
      {STEPS.map((name, index) => (
        <li key={name} aria-current={index === done ? "step" : undefined} className="relative flex-1 text-center">
          {index > 0 && (
            <span className="absolute right-1/2 top-4 h-0.5 w-full bg-white/20">
              <motion.span className="block h-full origin-left bg-emerald-400" initial={{ scaleX: 0 }} animate={{ scaleX: index <= done ? 1 : 0 }} transition={{ duration: 0.6 }} />
            </span>
          )}
          <span className={`relative z-10 mx-auto grid size-9 place-items-center rounded-full border-2 font-semibold transition-colors duration-500 ${
            index < done ? "border-emerald-400 bg-emerald-400 text-slate-950" : index === done ? "border-emerald-300 bg-slate-950 text-emerald-300" : "border-white/25 bg-slate-950 text-slate-400"}`}>
            {index < done ? <Check size={18} /> : index + 1}
          </span>
          <span className={`mt-2 block text-xs sm:text-sm ${index <= done ? "font-semibold" : "text-slate-300"}`}>{name}</span>
        </li>
      ))}
    </ol>
  );
}

export default function ApplicationPage() {
  const { id } = useParams();
  const [application, setApplication] = useState<Application | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Application>("GET", `/applications/${Number(id)}`).then(setApplication, (problem) => setError(messageOf(problem)));
  }, [id]);

  return (
    <div className="page">
      <Link to="/applications" className="inline-flex items-center gap-2 text-sm font-medium text-slate-200 hover:text-emerald-300"><ArrowLeft size={16} /> All applications</Link>
      <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>
      {application && (
        <>
          <motion.div {...rise}>
            <div className="flex flex-wrap items-center gap-4">
              <h1 className="title min-w-0 break-words">{application.applicant_name}</h1>
              <StatusTag status={application.status} />
            </div>
            <dl className="glass mt-6 grid grid-cols-2 gap-5 p-6 md:grid-cols-4">
              {[["Loan", rupees(application.amount)], ["Interest a year", `${Number(application.annual_rate)}%`],
                ["Time to repay", `${application.months} months`], ["EMI for this loan", rupees(application.new_emi)]].map(([name, value]) => (
                <div key={name}><dt className="text-sm text-slate-300">{name}</dt><dd className="mt-1 text-xl font-semibold tabular-nums">{value}</dd></div>
              ))}
            </dl>
          </motion.div>
          <Steps status={application.status} />
          {application.status === "new" ? <DocumentsStep application={application} onChange={setApplication} /> : (
            <div className="space-y-10">
              {application.memo && <ReviewStep application={application} onChange={setApplication} />}
              <ValuesStep application={application} onChange={setApplication} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
