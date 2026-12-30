import { motion } from "motion/react";

const MAX = 80;  // % of salary at the right end
const LENGTH = Math.PI * 100;  // of the arc
const point = (share: number, radius: number) => {
  const angle = Math.PI * (1 - Math.min(share, MAX) / MAX);
  return [120 + radius * Math.cos(angle), 120 - radius * Math.sin(angle)];
};

/** How much of the salary goes to EMIs, with a mark at the limit. */
export default function Dial({ share, limit }: { share: number; limit: number }) {
  const over = share > limit;
  const [x1, y1] = point(limit, 84);
  const [x2, y2] = point(limit, 116);
  const [tx, ty] = point(limit, 128);
  return (
    <div className="relative mx-auto w-full max-w-72">
      <svg viewBox="-6 -24 252 150" role="img" aria-label={`${share}% of salary goes to EMIs. The limit is ${limit}%.`}>
        <path d="M20 120 A100 100 0 0 1 220 120" fill="none" stroke="rgb(255 255 255 / 0.15)" strokeWidth="18" strokeLinecap="round" />
        <motion.path d="M20 120 A100 100 0 0 1 220 120" fill="none" strokeWidth="18" strokeLinecap="round" initial={{ strokeDasharray: `0 ${LENGTH * 2}` }}
          animate={{ strokeDasharray: `${Math.min(share / MAX, 1) * LENGTH} ${LENGTH * 2}`, stroke: over ? "#fb7185" : "#34d399" }}
          transition={{ type: "spring", stiffness: 90, damping: 18 }} />
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#fff" strokeWidth="3" />
        <text x={tx} y={ty} fill="#fff" fontSize="11" textAnchor="middle">Limit {limit}%</text>
      </svg>
      <div className="absolute inset-x-0 bottom-0 text-center">
        <p className={`text-4xl font-bold tabular-nums ${over ? "text-rose-300" : "text-emerald-300"}`}>{share}%</p>
        <p className="text-sm text-slate-300">of salary goes to EMIs</p>
      </div>
    </div>
  );
}
