import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import DocumentsStep from "../components/DocumentsStep";
import ReviewStep from "../components/ReviewStep";
import { ErrorNote, StatusTag } from "../components/ui";
import ValuesStep from "../components/ValuesStep";
import { api, messageOf, type Application, type Status } from "../lib/api";
import { rupees } from "../lib/format";

const STEPS = ["Documents", "Check values", "Review", "Decision"];
const DONE: Record<Status, number> = { new: 0, extracted: 1, reviewed: 3, approved: 4, rejected: 4 };

function Steps({ status }: { status: Status }) {
  return (
    <ol className="my-8 grid grid-cols-4 gap-2 text-xs sm:text-sm">
      {STEPS.map((name, index) => (
        <li key={name} aria-current={index === DONE[status] ? "step" : undefined}
          className={`border-t-2 pt-2 ${index < DONE[status] ? "border-brand text-muted" : index === DONE[status] ? "border-brand font-semibold text-brand" : "border-line text-muted"}`}>
          {index + 1}. {name}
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
      <Link to="/applications" className="btn-text text-sm">All applications</Link>
      <div className="mt-3"><ErrorNote>{error}</ErrorNote></div>
      {application && (
        <>
          <div className="mb-4 flex flex-wrap items-baseline gap-x-4">
            <h1 className="min-w-0 break-words">{application.applicant_name}</h1>
            <span className="text-sm text-muted">Application {application.id}</span>
            <StatusTag status={application.status} />
          </div>
          <dl className="panel grid grid-cols-2 gap-4 p-4 sm:grid-cols-4">
            {[["Loan", rupees(application.amount)], ["Interest a year", `${Number(application.annual_rate)}%`],
              ["Time to repay", `${application.months} months`], ["EMI for this loan", rupees(application.new_emi)]].map(([name, value]) => (
              <div key={name}><dt className="text-sm text-muted">{name}</dt><dd className="font-medium tabular-nums">{value}</dd></div>
            ))}
          </dl>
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
