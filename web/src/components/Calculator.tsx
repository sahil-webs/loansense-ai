import { useEffect, useId, useState } from "react";
import { api, messageOf, type EmiResult, type Loan } from "../lib/api";
import { rupees } from "../lib/format";
import Meter from "./Meter";
import { ErrorNote } from "./ui";

interface SliderProps {
  label: string; value: number; min: number; max: number; step: number; unit?: string; onChange: (value: number) => void;
}

function Slider({ label, value, min, max, step, unit, onChange }: SliderProps) {
  const id = useId();
  // A real case can be outside the usual range.
  const low = Math.min(min, value);
  const high = Math.max(max, value);
  const shown = unit ? `${value}${unit}` : rupees(value);
  return (
    <div>
      <div className="flex justify-between gap-4">
        <label htmlFor={id} className="text-sm font-medium">{label}</label>
        <output htmlFor={id} className="font-medium tabular-nums">{shown}</output>
      </div>
      <input id={id} type="range" min={low} max={high} step={step} value={value} aria-valuetext={shown}
        onChange={(event) => onChange(event.target.valueAsNumber)} className="mt-1 w-full" />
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

  return (
    <div className="panel grid gap-8 p-6 md:grid-cols-2 md:gap-12">
      <div className="space-y-5">
        <Slider label="Monthly salary" value={loan.salary} min={10000} max={150000} step={1000} onChange={set("salary")} />
        <Slider label="EMIs paid now" value={loan.existing_emi} min={0} max={60000} step={500} onChange={set("existing_emi")} />
        <Slider label="New loan" value={loan.amount} min={10000} max={500000} step={5000} onChange={set("amount")} />
        <Slider label="Time to repay" value={loan.months} min={6} max={60} step={1} unit=" months" onChange={set("months")} />
        <Slider label="Interest a year" value={loan.annual_rate} min={6} max={24} step={0.25} unit="%" onChange={set("annual_rate")} />
      </div>
      <div className="space-y-6" aria-live="polite">
        <ErrorNote>{error}</ErrorNote>
        {result && !error && (
          <>
            <Meter share={Number(result.share)} limit={Number(result.limit)} />
            <dl className="divide-y divide-line border-y border-line">
              {[["EMI for this loan", result.new_emi], ["Largest loan that fits", result.largest_loan]].map(([name, amount]) => (
                <div key={name} className="flex justify-between py-3"><dt>{name}</dt><dd className="font-medium tabular-nums">{rupees(amount)}</dd></div>
              ))}
            </dl>
          </>
        )}
      </div>
    </div>
  );
}
