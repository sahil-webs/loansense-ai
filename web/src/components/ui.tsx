/** Small pieces that many pages use. */
import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import type { Status } from "../lib/api";

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return <p role="alert" className="rounded border border-bad/40 bg-bad/5 px-3 py-2 text-sm text-bad">{children}</p>;
}

const STATUS: Record<Status, [name: string, colour: string]> = {
  new: ["Needs documents", "text-muted"],
  extracted: ["Ready to check", "text-warn"],
  reviewed: ["Needs a decision", "text-brand"],
  approved: ["Approved", "text-good"],
  rejected: ["Rejected", "text-bad"],
};
export const statusName = (status: Status) => STATUS[status][0];
export function StatusTag({ status }: { status: Status }) {
  const [name, colour] = STATUS[status];
  return <span className={`whitespace-nowrap text-sm font-medium ${colour}`}>{name}</span>;
}

/** The browser's own dialog keeps the keyboard inside it and closes on Escape. */
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} onClose={onClose} aria-label={title}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded border border-line bg-white p-6 text-ink backdrop:bg-black/40">
      <div className="mb-5 flex items-center justify-between">
        <h2>{title}</h2>
        <button onClick={onClose} aria-label="Close" className="p-1 text-muted hover:text-ink"><X size={20} /></button>
      </div>
      {children}
    </dialog>
  );
}
