/** 100000 becomes ₹1,00,000. Paise are only shown if there are any. */
export function rupees(amount: string | number): string {
  const value = Number(amount);
  return `₹${value.toLocaleString("en-IN", { minimumFractionDigits: value % 1 ? 2 : 0, maximumFractionDigits: 2 })}`;
}
