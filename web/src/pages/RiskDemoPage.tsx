import { useEffect, useState } from "react";
import { ErrorNote } from "../components/ui";
import { api, messageOf, type Person } from "../lib/api";

export default function RiskDemoPage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [error, setError] = useState("");
  const [at, setAt] = useState(0);
  useEffect(() => { api<Person[]>("GET", "/risk-demo").then(setPeople, (problem) => setError(messageOf(problem))); }, []);
  const person = people[at];

  return (
    <div className="page">
      <h1>Risk model demo</h1>
      <p className="mb-6 mt-1 max-w-3xl text-muted">
        These are credit card customers of a bank in Taiwan in 2005. They are not members, and no loan decision uses this model.
      </p>
      <ErrorNote>{error}</ErrorNote>
      {person && (
        <>
          <label htmlFor="person" className="field-label">Person</label>
          <select id="person" value={at} onChange={(event) => setAt(Number(event.target.value))} className="field sm:!w-52">
            {people.map((other, index) => <option key={other.number} value={index}>Person {other.number}</option>)}
          </select>
          <dl className="panel mt-6 grid gap-4 p-4 sm:grid-cols-3">
            {[["Risk of a missed payment", `${Math.round(person.risk * 100)}%`],
              [`Model's flag (at ${Math.round(person.threshold * 100)}% or more)`, person.flagged ? "Flagged" : "Not flagged"],
              ["What really happened", person.defaulted ? "Missed the payment" : "Paid"]].map(([name, value]) => (
              <div key={name}><dt className="text-sm text-muted">{name}</dt><dd className="font-medium">{value}</dd></div>
            ))}
          </dl>
          {person.flagged !== person.defaulted && <p className="mt-3 font-medium text-warn">The model was wrong about this person.</p>}
          <h2 className="mb-3 mt-8">What moved the estimate most</h2>
          <div className="panel">
            <table className="w-full">
              <thead><tr><th>Fact</th><th>Effect on the risk</th></tr></thead>
              <tbody>{person.reasons.map((reason) => <tr key={reason.text}><td>{reason.text}</td><td>{reason.raises_risk ? "Raises" : "Lowers"}</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
