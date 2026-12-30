const MAX = 80;  // % of salary at the right end

/** How much of the salary goes to EMIs, with a mark at the limit. */
export default function Meter({ share, limit }: { share: number; limit: number }) {
  const over = share > limit;
  return (
    <div>
      <p className="text-sm text-muted">Salary that goes to EMIs</p>
      <p className={`text-3xl font-semibold tabular-nums ${over ? "text-bad" : "text-good"}`}>{share}%</p>
      <div className="relative mt-3 h-2 bg-line">
        <div className={`h-full ${over ? "bg-bad" : "bg-good"}`} style={{ width: `${Math.min(share / MAX, 1) * 100}%` }} />
        <span className="absolute -inset-y-1 w-0.5 bg-ink" style={{ left: `${(limit / MAX) * 100}%` }} />
      </div>
      <p className="mt-2 text-sm">{over ? "Over" : "Within"} the {limit}% limit in the policy</p>
    </div>
  );
}
