import { useState } from "react";
import { Search } from "lucide-react";
import { motion } from "motion/react";
import { openChat } from "../components/Chatbot";
import SikkaFace from "../components/SikkaFace";
import { ErrorNote, rise } from "../components/ui";
import { usePolicy } from "../lib/policy";

export default function PolicyPage() {
  const { clauses, error } = usePolicy();
  const [search, setSearch] = useState("");
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const found = clauses.filter(({ number, section, text }) => words.every((word) => `${number} ${section} ${text}`.toLowerCase().includes(word)));
  const sections = [...new Set(found.map((clause) => clause.section))];

  return (
    <div className="page">
      <motion.div {...rise} className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="title">The loan policy</h1>
          <p className="mt-2 text-lg text-slate-100 drop-shadow">A made-up policy for a made-up patpedhi.</p>
        </div>
        <button onClick={openChat} className="btn-primary"><SikkaFace className="size-6" /> Ask Sikka instead</button>
      </motion.div>
      <div className="relative mt-8">
        <Search size={18} className="pointer-events-none absolute left-4 top-3.5 z-10 text-slate-300" />
        <input value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Find a word in the policy" placeholder="Find a word, such as guarantor" className="field !bg-slate-950/70 pl-11" />
      </div>
      <div className="mt-6"><ErrorNote>{error}</ErrorNote></div>
      <div className="mt-6 columns-1 gap-6 md:columns-2">
        {sections.map((section) => (
          <div key={section} className="glass mb-6 break-inside-avoid p-6">
            <h2 className="font-serif text-2xl font-bold text-emerald-300">{section}</h2>
            <dl className="mt-3 space-y-3 text-sm leading-relaxed">
              {found.filter((clause) => clause.section === section).map((clause) => (
                <div key={clause.number} className="flex gap-4"><dt className="w-8 shrink-0 font-semibold text-slate-300">{clause.number}</dt><dd>{clause.text}</dd></div>
              ))}
            </dl>
          </div>
        ))}
      </div>
      {clauses.length > 0 && !found.length && <p className="glass p-8 text-center">No clause has these words. Sikka searches by meaning, so try asking.</p>}
    </div>
  );
}
