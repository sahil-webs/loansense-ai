/** Small pieces that many pages use. */
import { useEffect, useRef, type ReactNode } from "react";
import { CircleAlert, X } from "lucide-react";
import { motion } from "motion/react";
import type { Status } from "../lib/api";

export const rise = { initial: { opacity: 0, y: 24 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.5 } };
export const riseInView = {
  initial: { opacity: 0, y: 40 }, whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: "-60px" }, transition: { duration: 0.6 },
};

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <motion.p initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} role="alert"
      className="flex items-start gap-2 rounded-xl border border-red-400/50 bg-red-950/70 p-3 text-sm font-medium text-red-100">
      <CircleAlert size={18} className="mt-px shrink-0" /> <span>{children}</span>
    </motion.p>
  );
}

const STATUS: Record<Status, [string, string]> = {
  new: ["Needs documents", "border-sky-300/50 bg-sky-400/15 text-sky-200"],
  extracted: ["Ready to check", "border-amber-300/50 bg-amber-400/15 text-amber-200"],
  reviewed: ["Needs a decision", "border-violet-300/50 bg-violet-400/15 text-violet-200"],
  approved: ["Approved", "border-emerald-300/50 bg-emerald-400/15 text-emerald-200"],
  rejected: ["Rejected", "border-red-300/50 bg-red-400/15 text-red-200"],
};
export const statusName = (status: Status) => STATUS[status][0];
export function StatusTag({ status }: { status: Status }) {
  const [name, colours] = STATUS[status];
  return <span className={`inline-block whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold ${colours}`}>{name}</span>;
}

/** The browser's own dialog keeps the keyboard inside it and closes on Escape. */
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} onClose={onClose} onMouseDown={(event) => event.target === dialog.current && onClose()} aria-label={title}
      className="glass m-auto w-[min(32rem,calc(100vw-2rem))] !bg-slate-900 p-0 text-white backdrop:bg-slate-950/70">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="p-6 sm:p-8">
        <div className="mb-6 flex items-center justify-between">
          <h2 className="font-serif text-3xl font-bold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded-full p-2 hover:bg-white/10"><X size={20} /></button>
        </div>
        {children}
      </motion.div>
    </dialog>
  );
}
