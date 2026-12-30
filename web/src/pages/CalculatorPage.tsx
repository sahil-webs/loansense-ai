import Calculator from "../components/Calculator";

export default function CalculatorPage() {
  return (
    <div className="page">
      <h1>EMI calculator</h1>
      <p className="mb-6 mt-1 text-muted">Check whether a loan fits a salary. Nothing here is saved.</p>
      <Calculator />
    </div>
  );
}
