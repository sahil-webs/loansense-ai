import { useEffect, useRef, useState, type FormEvent } from "react";
import { Maximize2, Minimize2, RotateCcw, Send, SquarePen, X } from "lucide-react";
import { motion } from "motion/react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, messageOf, type ChatReply, type Clause, type EmiResult } from "../lib/api";
import { rupees } from "../lib/format";
import { useSession } from "../lib/session";
import { useSeconds } from "../lib/useSeconds";
import Dial from "./Dial";
import SikkaFace from "./SikkaFace";

/** Send this event on window to open the chat from any page. */
export const OPEN_CHAT = "open-chat";
export const openChat = () => window.dispatchEvent(new Event(OPEN_CHAT));

interface Message {
  role: "user" | "assistant"; content: string; reply?: ChatReply;
  /** Shown, but not sent back as part of the conversation. */
  local?: boolean;
}

const QUESTIONS = [
  "Can his wife sign as guarantor?",
  "Salary 40,000 and EMI 12,000. Can they borrow 1 lakh for 24 months?",
  "What happens if someone has no credit history?",
  "How much can we lend against gold?",
  "What is the processing fee?",
  "When does a loan need a guarantor?",
];
const WELCOME: Message = {
  role: "assistant", local: true,
  content: "Namaste, I'm Sikka! Ask me about the loan policy, or give me a salary and a loan and I'll check whether it fits.",
};

function Sources({ clauses, open }: { clauses: Clause[]; open: boolean }) {
  return (
    <details open={open} className="mt-3 border-t border-slate-200 pt-2">
      <summary className="text-xs font-semibold text-emerald-800">
        {open ? "Closest clauses" : `From clause ${clauses.map((clause) => clause.number).join(", ")}`}
      </summary>
      <ul className="mt-2 space-y-2">
        {clauses.map((clause) => (
          <li key={clause.number} className="rounded-lg bg-slate-100 p-2 text-xs text-slate-700">
            <b>{clause.number} {clause.section}</b><br />{clause.text}
          </li>
        ))}
      </ul>
    </details>
  );
}

function EmiCard({ emi }: { emi: EmiResult }) {
  return (
    <div className="mt-3 rounded-xl bg-slate-900 p-4 text-white">
      <Dial share={Number(emi.share)} limit={Number(emi.limit)} />
      <dl className="mt-3 grid grid-cols-2 gap-1 text-xs">
        <dt className="text-slate-300">New EMI</dt><dd className="text-right font-semibold">{rupees(emi.new_emi)}</dd>
        <dt className="text-slate-300">Largest loan that fits</dt><dd className="text-right font-semibold">{rupees(emi.largest_loan)}</dd>
      </dl>
    </div>
  );
}

export default function Chatbot() {
  const { user } = useSession();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [full, setFull] = useState(false);
  const [greeting, setGreeting] = useState(true);
  const [messages, setMessages] = useState([WELCOME]);
  const [input, setInput] = useState("");
  const [failed, setFailed] = useState("");
  const [busy, setBusy] = useState(false);
  const seconds = useSeconds(busy);
  const lastQuestion = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const show = () => { setOpen(true); setGreeting(false); };
    const hideGreeting = () => window.scrollY > 200 && setGreeting(false);
    window.addEventListener(OPEN_CHAT, show);
    window.addEventListener("scroll", hideGreeting, { passive: true });
    return () => {
      window.removeEventListener(OPEN_CHAT, show);
      window.removeEventListener("scroll", hideGreeting);
    };
  }, []);
  useEffect(() => { if (open) field.current?.focus(); }, [open, full]);
  // Put the newest question at the top, so that a long answer is read from its start.
  useEffect(() => { lastQuestion.current?.scrollIntoView({ block: "start", behavior: "smooth" }); }, [messages]);

  const ask = async (text: string) => {
    const content = text.trim();
    if (!content || busy) return;
    if (!user) {
      setOpen(false);
      navigate("/sign-in");
      return;
    }
    const question: Message = { role: "user", content };
    const sent = [...messages.filter((message) => !message.local), question].slice(-20);
    setMessages((now) => [...now, question]);
    setInput("");
    setFailed("");
    setBusy(true);
    try {
      const reply = await api<ChatReply>("POST", "/chat", { messages: sent.map(({ role, content }) => ({ role, content })) });
      setMessages((now) => [...now, { role: "assistant", content: reply.text, reply }]);
    } catch (error) {
      setMessages((now) => [
        ...now.map((message) => message === question ? { ...message, local: true } : message),
        { role: "assistant", content: messageOf(error), local: true },
      ]);
      setFailed(content);
    }
    setBusy(false);
    field.current?.focus();
  };

  const asked = new Set(messages.map((message) => message.content));
  const ideas = QUESTIONS.filter((question) => !asked.has(question)).slice(0, messages.length > 1 ? 2 : 4);
  const lastIndex = messages.findLastIndex((message) => message.role === "user");
  const headerButton = "rounded-lg p-2 transition-colors hover:bg-white/20 disabled:opacity-40";

  if (!open) return (
    <div className="fixed bottom-5 right-5 z-50 flex items-end gap-3">
      {greeting && pathname === "/" && (
        <motion.div initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 1.2 }}
          className="mb-5 hidden origin-bottom-right items-center gap-1 rounded-2xl rounded-br-none bg-white py-2 pl-4 pr-2 text-sm font-medium text-slate-800 shadow-xl sm:flex">
          <button onClick={openChat}>Hi, I'm Sikka! Any question about the policy?</button>
          <button onClick={() => setGreeting(false)} aria-label="Hide greeting" className="rounded-full p-1 text-slate-500 hover:bg-slate-100"><X size={14} /></button>
        </motion.div>
      )}
      <button onClick={openChat} aria-label="Open chat"
        className="group size-16 rounded-full bg-linear-to-br from-emerald-400 to-teal-700 p-2 shadow-xl ring-4 ring-white/70 transition-transform hover:scale-110 active:scale-95 sm:size-20">
        <span className="block animate-float">
          <SikkaFace className="size-full transition-transform duration-500 group-hover:rotate-[360deg]" />
        </span>
      </button>
    </div>
  );

  return (
    <motion.div role="dialog" aria-label="Chat with Sikka" initial={{ opacity: 0, y: 40, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }}
      onKeyDown={(event) => { if (event.key === "Escape") { if (full) setFull(false); else setOpen(false); } }}
      className={`fixed z-50 flex flex-col overflow-clip bg-slate-50 text-slate-800 shadow-2xl ${full ? "inset-0"
        : "bottom-4 right-4 h-[min(660px,calc(100dvh-2rem))] w-[26rem] max-w-[calc(100vw-2rem)] rounded-2xl"}`}>
      <div className="flex items-center justify-between bg-linear-to-r from-emerald-600 to-teal-700 px-4 py-3 text-white">
        <div className="flex items-center gap-3">
          <SikkaFace className="size-11" />
          <div>
            <h2 className="font-serif text-2xl font-bold leading-none">Sikka</h2>
            <p className="mt-1 text-xs text-white/90">{busy ? "Looking it up..." : "Knows the policy, sees no application"}</p>
          </div>
        </div>
        <div className="flex">
          <button onClick={() => { setMessages([WELCOME]); setFailed(""); }} disabled={busy || messages.length === 1} className={headerButton} aria-label="New chat" title="New chat"><SquarePen size={18} /></button>
          <button onClick={() => setFull(!full)} className={headerButton} aria-label={full ? "Exit full screen" : "Full screen"} title={full ? "Exit full screen" : "Full screen"}>
            {full ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
          </button>
          <button onClick={() => { setOpen(false); setFull(false); }} className={headerButton} aria-label="Close chat" title="Close"><X size={20} /></button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto overscroll-contain p-4">
        <div className={`mx-auto space-y-4 ${full ? "max-w-3xl" : ""}`} aria-live="polite">
          {messages.map((message, index) => message.role === "user" ? (
            <motion.div key={index} ref={index === lastIndex ? lastQuestion : undefined} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="flex scroll-mt-4 justify-end">
              <p className="max-w-[85%] break-words rounded-2xl rounded-br-none bg-linear-to-br from-emerald-600 to-teal-700 px-4 py-3 text-sm text-white">{message.content}</p>
            </motion.div>
          ) : (
            <motion.div key={index} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="flex items-start gap-2">
              <SikkaFace className="size-8 shrink-0" />
              <div className="min-w-0 max-w-[85%] break-words rounded-2xl rounded-tl-none border border-slate-200 bg-white px-4 py-3 text-sm leading-relaxed shadow-sm">
                {/* Plain text on purpose: an answer cannot add links, pictures or code to the page. */}
                <p>{message.content}</p>
                {message.reply?.emi && <EmiCard emi={message.reply.emi} />}
                {message.reply && message.reply.clauses.length > 0 && <Sources clauses={message.reply.clauses} open={!message.reply.by_ai} />}
                {message.reply?.by_ai && <p className="mt-2 text-xs text-slate-500">Written by AI. Check it against the clause.</p>}
              </div>
            </motion.div>
          ))}
          {busy ? (
            <div className="flex items-center gap-2">
              <SikkaFace className="size-8" />
              <p className="rounded-2xl rounded-tl-none border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
                {seconds < 8 ? "Reading the policy..." : `Still writing, ${seconds} seconds. The AI runs on this computer, so it can take a minute.`}
              </p>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2 pl-10">
              {failed && (
                <button onClick={() => ask(failed)} className="flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-200">
                  <RotateCcw size={12} /> Try again
                </button>
              )}
              {!failed && ideas.map((question) => (
                <button key={question} onClick={() => ask(question)} className="rounded-full border border-emerald-400 bg-white px-3 py-1.5 text-left text-xs font-semibold text-emerald-800 transition-colors hover:bg-emerald-50">{question}</button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="border-t border-slate-200 bg-white p-3">
        {user ? (
          <form onSubmit={(event: FormEvent) => { event.preventDefault(); ask(input); }} className={`mx-auto flex gap-2 ${full ? "max-w-3xl" : ""}`}>
            <input ref={field} value={input} onChange={(event) => setInput(event.target.value)} maxLength={300} aria-label="Your question" placeholder="Ask Sikka..."
              className="min-w-0 flex-1 rounded-lg border-2 border-slate-200 px-4 py-2 text-sm text-slate-900 outline-none focus:border-emerald-500" />
            <button disabled={busy || !input.trim()} aria-label="Send" className="rounded-lg bg-emerald-600 px-3 text-white transition active:scale-95 disabled:bg-slate-300"><Send size={18} /></button>
          </form>
        ) : (
          <Link to="/sign-in" onClick={() => setOpen(false)} className="block rounded-lg bg-emerald-700 py-2.5 text-center text-sm font-semibold text-white">Sign in to ask a question</Link>
        )}
      </div>
    </motion.div>
  );
}
