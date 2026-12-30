import { useEffect, useState } from "react";
import { ArrowRight, TrendingDown, TrendingUp } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { ErrorNote, rise } from "../components/ui";
import { api, messageOf, type Person } from "../lib/api";

const outcome = (missed: boolean) => missed ? "Missed the payment" : "Paid";

export default function RiskDemoPage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [error, setError] = useState("");
  const [at, setAt] = useState(0);
  const [guess, setGuess] = useState<boolean | null>(null);
  const [score, setScore] = useState({ you: 0, model: 0, played: 0 });
  useEffect(() => { api<Person[]>("GET", "/risk-demo").then(setPeople, (problem) => setError(messageOf(problem))); }, []);
  const person = people[at];

  const answer = (missed: boolean) => {
    setGuess(missed);
    setScore(({ you, model, played }) => ({
      you: you + Number(missed === person.defaulted), model: model + Number(person.flagged === person.defaulted), played: played + 1,
    }));
  };
  const next = () => {
    if (at === people.length - 1) setScore({ you: 0, model: 0, played: 0 });
    setAt((at + 1) % people.length);
    setGuess(null);
  };

  return (
    <div className="page">
      <motion.div {...rise}>
        <h1 className="title">Guess against the model</h1>
        <p className="mt-3 max-w-3xl text-lg text-slate-100 drop-shadow">
          These are credit card customers of a bank in Taiwan in 2005. They are not patpedhi members, and no loan decision uses this model.
        </p>
      </motion.div>
      <div className="mt-6"><ErrorNote>{error}</ErrorNote></div>
      {person && (
        <>
          <p className="my-6 text-lg font-semibold" aria-live="polite">
            {score.played ? `After ${score.played} of ${people.length}: you ${score.you}, model ${score.model}` : `${people.length} people. Can you beat the model?`}
          </p>
          <AnimatePresence mode="wait">
            <motion.div key={at} initial={{ opacity: 0, x: 60 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -60 }} transition={{ duration: 0.25 }}
              className="glass grid gap-8 p-6 md:grid-cols-2 md:p-10">
              <div>
                <h2 className="font-serif text-3xl font-bold">Person {person.number}</h2>
                <p className="mt-1 text-sm text-slate-300">The four things that moved the model most</p>
                <ul className="mt-5 space-y-3">
                  {person.reasons.map((reason) => (
                    <li key={reason.text} className="flex items-center gap-3 rounded-xl bg-white/8 p-3">
                      {guess === null ? <span className="size-2 shrink-0 rounded-full bg-slate-300" /> : reason.raises_risk
                        ? <TrendingUp size={20} className="shrink-0 text-rose-300" aria-label="Raises the risk" />
                        : <TrendingDown size={20} className="shrink-0 text-emerald-300" aria-label="Lowers the risk" />}
                      {reason.text}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="flex flex-col justify-center gap-4" aria-live="polite">
                {guess === null ? (
                  <>
                    <p className="font-serif text-3xl font-bold">Did this person pay the next bill?</p>
                    <button onClick={() => answer(false)} className="btn-glass py-4">They paid</button>
                    <button onClick={() => answer(true)} className="btn-glass py-4">They missed it</button>
                  </>
                ) : (
                  <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
                    <div>
                      <p className="text-sm text-slate-300">What really happened</p>
                      <p className={`text-3xl font-bold ${person.defaulted ? "text-rose-300" : "text-emerald-300"}`}>{outcome(person.defaulted)}</p>
                      <p className="mt-1 font-medium">{guess === person.defaulted ? "You were right." : "You were wrong."}{" "}
                        {person.flagged === person.defaulted ? "The model was right." : "The model was wrong."}</p>
                    </div>
                    <div>
                      <p className="text-sm text-slate-300">The model's risk of a missed payment: <b className="text-white">{Math.round(person.risk * 100)}%</b></p>
                      <div className="relative mt-2 h-3 rounded-full bg-white/15">
                        <motion.div initial={{ width: 0 }} animate={{ width: `${person.risk * 100}%` }} className={`h-full rounded-full ${person.flagged ? "bg-rose-400" : "bg-emerald-400"}`} />
                        <span className="absolute -inset-y-1 w-0.5 bg-white" style={{ left: `${person.threshold * 100}%` }} />
                      </div>
                      <p className="mt-2 text-xs text-slate-300">It flags everyone at {Math.round(person.threshold * 100)}% or more, the white line.</p>
                    </div>
                    <button onClick={next} className="btn-primary">{at === people.length - 1 ? "Play again" : "Next person"} <ArrowRight size={18} /></button>
                  </motion.div>
                )}
              </div>
            </motion.div>
          </AnimatePresence>
        </>
      )}
    </div>
  );
}
