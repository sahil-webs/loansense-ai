import { useState } from "react";
import { ErrorNote } from "../components/ui";
import { usePolicy } from "../lib/policy";

export default function PolicyPage() {
  const { clauses, error } = usePolicy();
  const [search, setSearch] = useState("");
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const found = clauses.filter(({ number, section, text }) => words.every((word) => `${number} ${section} ${text}`.toLowerCase().includes(word)));
  const sections = [...new Set(found.map((clause) => clause.section))];

  return (
    <div className="page">
      <h1>Loan policy</h1>
      <p className="mb-6 mt-1 text-muted">A made-up policy for practice.</p>
      <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Find a word in the policy" placeholder="Find a word, such as guarantor" className="field sm:!w-80" />
      <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>
      {found.length > 0 && (
        <div className="panel mt-4 divide-y divide-line px-5">
          {sections.map((section) => (
            <section key={section} className="py-5">
              <h2 className="text-base">{section}</h2>
              <dl className="mt-2 space-y-2">
                {found.filter((clause) => clause.section === section).map((clause) => (
                  <div key={clause.number} className="flex gap-4"><dt className="w-8 shrink-0 text-muted">{clause.number}</dt><dd className="max-w-3xl">{clause.text}</dd></div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      )}
      {clauses.length > 0 && !found.length && <p className="panel mt-4 p-8 text-center text-muted">No clause has these words. The assistant searches by meaning, so try asking it.</p>}
    </div>
  );
}
