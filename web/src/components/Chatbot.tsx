import { useEffect, useRef, useState, type FormEvent } from "react";
import { MessageSquare, X } from "lucide-react";
import { api, messageOf, type ChatReply, type Clause, type EmiResult } from "../lib/api";
import { rupees } from "../lib/format";
import { useSeconds } from "../lib/useSeconds";
import Meter from "./Meter";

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
  content: "Ask about the loan policy, or give a salary and a loan to check whether it fits. I cannot see any application.",
};

function Sources({ clauses, open }: { clauses: Clause[]; open: boolean }) {
  return (
    <details open={open} className="mt-2 border-t border-line pt-2">
      <summary className="font-medium text-brand">{open ? "Closest clauses" : `From clause ${clauses.map((clause) => clause.number).join(", ")}`}</summary>
      {clauses.map((clause) => <p key={clause.number} className="mt-2"><b className="font-medium">{clause.number} {clause.section}.</b> {clause.text}</p>)}
    </details>
  );
}

function EmiCard({ emi }: { emi: EmiResult }) {
  return (
    <div className="mt-3 border-t border-line pt-3">
      <Meter share={Number(emi.share)} limit={Number(emi.limit)} />
      <p className="mt-2 flex justify-between"><span>EMI for this loan</span><b className="font-medium">{rupees(emi.new_emi)}</b></p>
      <p className="flex justify-between"><span>Largest loan that fits</span><b className="font-medium">{rupees(emi.largest_loan)}</b></p>
    </div>
  );
}

export default function Chatbot() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([WELCOME]);
  const [input, setInput] = useState("");
  const [failed, setFailed] = useState("");
  const [busy, setBusy] = useState(false);
  const seconds = useSeconds(busy);
  const lastQuestion = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => { if (open) field.current?.focus(); }, [open]);
  // Put the newest question at the top, so that a long answer is read from its start.
  useEffect(() => { lastQuestion.current?.scrollIntoView({ block: "start" }); }, [messages]);

  const ask = async (text: string) => {
    const content = text.trim();
    if (!content || busy) return;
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

  if (!open) return (
    <button onClick={() => setOpen(true)} className="btn-main fixed bottom-5 right-5 z-10 flex items-center gap-2 shadow-md">
      <MessageSquare size={18} /> Ask the assistant
    </button>
  );

  return (
    <div role="dialog" aria-label="Policy assistant" onKeyDown={(event) => { if (event.key === "Escape") setOpen(false); }}
      className="panel fixed bottom-4 right-4 z-10 flex h-[min(620px,calc(100dvh-2rem))] w-[25rem] max-w-[calc(100vw-2rem)] flex-col text-sm shadow-lg">
      <div className="flex items-center gap-4 border-b border-line px-4 py-3">
        <h2 className="mr-auto text-base">Policy assistant</h2>
        <button onClick={() => { setMessages([WELCOME]); setFailed(""); }} disabled={busy || messages.length === 1} className="btn-text">New chat</button>
        <button onClick={() => setOpen(false)} aria-label="Close chat" className="p-1 text-muted hover:text-ink"><X size={18} /></button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto overscroll-contain p-4" aria-live="polite">
        {messages.map((message, index) => message.role === "user" ? (
          <p key={index} ref={index === lastIndex ? lastQuestion : undefined} className="ml-12 scroll-mt-4 break-words rounded bg-brand px-3 py-2 text-white">{message.content}</p>
        ) : (
          <div key={index} className="mr-6 break-words rounded bg-page px-3 py-2">
            {/* Plain text on purpose: an answer cannot add links, pictures or code to the page. */}
            <p>{message.content}</p>
            {message.reply?.emi && <EmiCard emi={message.reply.emi} />}
            {message.reply && message.reply.clauses.length > 0 && <Sources clauses={message.reply.clauses} open={!message.reply.by_ai} />}
            {message.reply?.by_ai && <p className="mt-2 text-muted">Written by AI. Check it against the clause.</p>}
          </div>
        ))}
        {busy ? <p className="text-muted">{seconds < 8 ? "Reading the policy..." : `Still writing, ${seconds} seconds. The AI runs on this computer.`}</p>
          : failed ? <button onClick={() => ask(failed)} className="btn-text">Try again</button>
          : ideas.map((question) => <button key={question} onClick={() => ask(question)} className="btn-text block text-left">{question}</button>)}
      </div>

      <form onSubmit={(event: FormEvent) => { event.preventDefault(); ask(input); }} className="flex gap-2 border-t border-line p-3">
        <input ref={field} value={input} onChange={(event) => setInput(event.target.value)} maxLength={300} aria-label="Your question" placeholder="Type a question" className="field min-w-0 flex-1" />
        <button disabled={busy || !input.trim()} className="btn-main">Send</button>
      </form>
    </div>
  );
}
