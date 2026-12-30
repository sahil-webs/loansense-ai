import { useState } from "react";
import { ScanSearch, RotateCcw } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

const PAPERS = [
  { title: "Salary slip", from: "Example Textiles, November", tilt: -4,
    rows: [["Name", "Asha Example"], ["Gross salary", "₹40,000"], ["Loan EMI", "₹12,000"]], key: 2 },
  { title: "Credit report", from: "Made-up bureau", tilt: 3,
    rows: [["Name", "Asha Example"], ["Score", "742"], ["Active EMIs", "₹15,500"]], key: 2 },
];

/** Two papers that do not agree. Pressing the button shows how the app finds the hidden loan. */
export default function CompareDemo() {
  const [compared, setCompared] = useState(false);
  return (
    <div className="glass grid items-center gap-10 p-6 md:grid-cols-[1fr_20rem] md:p-10">
      <div className="grid gap-5 sm:grid-cols-2">
        {PAPERS.map((paper) => (
          <motion.div key={paper.title} animate={{ rotate: compared ? 0 : paper.tilt }} whileHover={{ y: -6 }}
            className="relative overflow-hidden rounded-lg bg-amber-50 p-6 text-slate-900 shadow-2xl">
            <p className="font-serif text-2xl font-bold">{paper.title}</p>
            <p className="text-xs text-slate-500">{paper.from}</p>
            <dl className="mt-5 space-y-1 text-sm">
              {paper.rows.map(([name, value], i) => (
                <div key={name} className={`flex justify-between rounded px-2 py-2 transition-colors duration-500 ${compared && i === paper.key ? "bg-rose-200 font-bold" : ""}`}>
                  <dt>{name}</dt><dd className="tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
            {compared && (
              <motion.span initial={{ top: "0%" }} animate={{ top: "105%" }} transition={{ duration: 0.9 }}
                className="absolute inset-x-0 h-1 bg-emerald-400 shadow-[0_0_20px_4px] shadow-emerald-400/70" />
            )}
          </motion.div>
        ))}
      </div>
      <div className="min-h-44">
        <AnimatePresence mode="wait">
          {compared ? (
            <motion.div key="found" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0, transition: { delay: 0.6 } }}>
              <p className="font-serif text-3xl font-bold text-rose-300">₹3,500 is missing from the slip</p>
              <p className="mt-3 text-slate-200">
                There may be another loan. The app does not guess. It stops and asks the officer to find out.
              </p>
              <button onClick={() => setCompared(false)} className="btn-glass mt-5"><RotateCcw size={16} /> Again</button>
            </motion.div>
          ) : (
            <motion.div key="ask" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <p className="font-serif text-3xl font-bold">Do these two papers agree?</p>
              <p className="mt-3 text-slate-200">A salary slip only shows loans that are cut from the salary.</p>
              <button onClick={() => setCompared(true)} className="btn-primary mt-5"><ScanSearch size={18} /> Compare them</button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
