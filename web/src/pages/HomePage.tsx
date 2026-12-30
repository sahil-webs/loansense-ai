import type { ReactNode } from "react";
import { ArrowRight, ChartSpline, FolderOpen } from "lucide-react";
import { motion } from "motion/react";
import { Link } from "react-router-dom";
import Calculator from "../components/Calculator";
import { openChat } from "../components/Chatbot";
import CompareDemo from "../components/CompareDemo";
import SikkaFace from "../components/SikkaFace";
import { rise, riseInView } from "../components/ui";
import { useSession } from "../lib/session";

function Section({ id, title, text, children }: { id?: string; title: string; text: string; children: ReactNode }) {
  return (
    <motion.section id={id} {...riseInView} className="mx-auto max-w-6xl scroll-mt-24 px-4 pb-28 sm:px-6">
      <h2 className="title text-center">{title}</h2>
      <p className="mx-auto mb-10 mt-3 max-w-xl text-center text-lg text-slate-100 drop-shadow">{text}</p>
      {children}
    </motion.section>
  );
}

const card = "glass block p-6 text-left transition duration-300 hover:-translate-y-2 hover:border-emerald-300 md:p-8";

export default function HomePage() {
  const { user } = useSession();
  const [workLabel, workLink] = user ? (user.role === "admin" ? ["Manage users", "/users"] : ["Open applications", "/applications"])
    : ["Sign in", "/sign-in"];
  return (
    <>
      <section className="flex min-h-[88vh] flex-col items-center justify-center px-6 pb-20 pt-28 text-center">
        <motion.div {...rise}>
          <h1 className="font-serif text-5xl font-bold leading-[1.05] tracking-tight drop-shadow-lg md:text-7xl">
            Read every paper.<br /><span className="text-emerald-300">Then say yes or no.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg leading-relaxed text-white/95 drop-shadow md:text-xl">
            LoanSense helps a patpedhi review a loan. It reads the salary slip and the credit report, checks them
            against the policy, and leaves the decision to the officer.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Link to={workLink} className="btn-primary group px-8 py-4">
              {workLabel} <ArrowRight size={18} className="transition-transform group-hover:translate-x-1" />
            </Link>
            <button onClick={() => document.getElementById("calculator")?.scrollIntoView()} className="btn-glass px-8 py-4">Try a loan</button>
          </div>
        </motion.div>
      </section>

      <Section id="calculator" title="Does the loan fit the salary?" text="Move the sliders. All EMIs together may take at most 40% of the salary.">
        <Calculator />
      </Section>

      <Section title="Find the loan nobody mentioned" text="Two papers, one person, two different stories.">
        <CompareDemo />
      </Section>

      {user?.role !== "admin" && (
        <Section title="What you can do" text="Everything runs on this computer. No paper leaves it.">
          <div className="grid gap-6 md:grid-cols-3">
            <Link to="/applications" className={card}>
              <FolderOpen size={40} className="text-emerald-300" />
              <h3 className="mt-5 text-xl font-semibold">Review a loan</h3>
              <p className="mt-2 text-slate-300">Drop in the two papers, fix what was misread, and get each rule checked with its clause.</p>
            </Link>
            <button onClick={openChat} className={card}>
              <SikkaFace className="size-10" />
              <h3 className="mt-5 text-xl font-semibold">Ask Sikka</h3>
              <p className="mt-2 text-slate-300">A coin who knows the loan policy, shows the clause behind each answer, and checks EMIs.</p>
            </button>
            <Link to="/risk-demo" className={card}>
              <ChartSpline size={40} className="text-emerald-300" />
              <h3 className="mt-5 text-xl font-semibold">Guess against the model</h3>
              <p className="mt-2 text-slate-300">Would this person miss a payment? Make your guess, then see the model's guess and the truth.</p>
            </Link>
          </div>
        </Section>
      )}
    </>
  );
}
