/** Sikka, the chatbot: a gold coin. Sikka means coin. */
export default function SikkaFace({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <circle cx="32" cy="32" r="29" fill="#b45309" />
      <circle cx="32" cy="32" r="27" fill="none" stroke="#fde68a" strokeWidth="3" strokeDasharray="2 3.3" />
      <circle cx="32" cy="32" r="24" fill="#fbbf24" />
      <path d="M14 24a20 20 0 0 1 17-12" fill="none" stroke="#fef3c7" strokeWidth="3" strokeLinecap="round" />
      <g className="animate-blink" style={{ transformOrigin: "32px 29px" }}>
        <circle cx="24" cy="29" r="3.8" fill="#0f172a" />
        <circle cx="40" cy="29" r="3.8" fill="#0f172a" />
        <circle cx="25.3" cy="27.7" r="1.2" fill="#fff" />
        <circle cx="41.3" cy="27.7" r="1.2" fill="#fff" />
      </g>
      <circle cx="18.5" cy="36" r="2.8" fill="#fb923c" />
      <circle cx="45.5" cy="36" r="2.8" fill="#fb923c" />
      <path d="M25 38q7 8 14 0z" fill="#7c2d12" />
    </svg>
  );
}
