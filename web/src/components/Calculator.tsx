import { useEffect, useId, useState } from "react";
import { api, messageOf, type EmiResult, type Loan } from "../lib/api";
import { rupees } from "../lib/format";
import Dial from "./Dial";
import { ErrorNote } from "./ui";

interface SliderProps {
  label: string; value: number; min: number; max: number; step: number; unit?: string; onChange: (value: number) => void;
}

function Slider({ label, value, min, max, step, unit, onChange }: SliderProps) {
  const id = useId();
  // A real case can be outside the usual range.
  const low = Math.min(min, value);
  const high = Math.max(max, value);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-4">
        <label htmlFor={id} className="text-sm font-medium text-slate-200">{label}</label>
        <output htmlFor={id} className="text-lg font-semibold tabular-nums">{unit ? `${value}${unit}` : rupees(value)}</output>
      </div>
      <input id={id} type="range" min={low} max={high} step={step} value={value} aria-valuetext={unit ? `${value}${unit}` : rupees(value)}
        onChange={(event) => onChange(event.target.valueAsNumber)}
        style={{ "--filled": `${((value - low) / (high - low)) * 100}%` } as React.CSSProperties} />
    </div>
  );
}

const EXAMPLE: Loan = { salary: 40000, existing_emi: 12000, amount: 100000, annual_rate: 12, months: 24 };

/** Move a slider and see at once whether the loan fits. The server does the sums, with the same code as a real review. */
export default function Calculator({ start = EXAMPLE }: { start?: Loan }) {
  const [loan, setLoan] = useState(start);
  const [result, setResult] = useState<EmiResult | null>(null);
  const [error, setError] = useState("");
  const set = (name: keyof Loan) => (value: number) => setLoan((now) => ({ ...now, [name]: value }));

  useEffect(() => {
    // Only the newest answer counts: moving the slider again cancels the request before it.
    const request = new AbortController();
    const wait = setTimeout(() => {
      api<EmiResult>("POST", "/emi-check", loan, request.signal)
        .then((next) => { setResult(next); setError(""); })
        .catch((problem) => { if (!request.signal.aborted) setError(messageOf(problem)); });
    }, 40);
    return () => { clearTimeout(wait); request.abort(); };
  }, [loan]);

  const over = result !== null && Number(result.share) > Number(result.limit);
  return (
    <div className="glass grid gap-8 p-6 md:grid-cols-2 md:gap-14 md:p-10">
      <div className="space-y-5">
        <Slider label="Monthly salary" value={loan.salary} min={10000} max={150000} step={1000} onChange={set("salary")} />
        <Slider label="EMIs paid now" value={loan.existing_emi} min={0} max={60000} step={500} onChange={set("existing_emi")} />
        <Slider label="New loan" value={loan.amount} min={10000} max={500000} step={5000} onChange={set("amount")} />
        <Slider label="Time to repay" value={loan.months} min={6} max={60} step={1} unit=" months" onChange={set("months")} />
        <Slider label="Interest a year" value={loan.annual_rate} min={6} max={24} step={0.25} unit="%" onChange={set("annual_rate")} />
      </div>
      <div className="flex flex-col justify-center gap-6" aria-live="polite">
        <ErrorNote>{error}</ErrorNote>
        {result && !error && (
          <>
            <Dial share={Number(result.share)} limit={Number(result.limit)} />
            <div className="grid grid-cols-2 gap-3 text-center">
              <div className="rounded-2xl bg-white/8 p-4">
                <p className="text-sm text-slate-300">EMI for this loan</p>
                <p className="mt-1 text-xl font-semibold tabular-nums">{rupees(result.new_emi)}</p>
              </div>
              <div className="rounded-2xl bg-white/8 p-4">
                <p className="text-sm text-slate-300">Largest loan that fits</p>
                <p className="mt-1 text-xl font-semibold tabular-nums">{rupees(result.largest_loan)}</p>
              </div>
            </div>
            <p className={`text-center font-medium ${over ? "text-rose-200" : "text-emerald-200"}`}>
              {over ? "Over the limit in the policy. An officer must look closer." : "Within the EMI limit in the policy."}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
