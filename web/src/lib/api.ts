/** Everything the website asks the Python server for. */

export interface User { token: string; username: string; role: "officer" | "admin" }
export type Status = "new" | "extracted" | "reviewed" | "approved" | "rejected";
export interface Row { id: number; applicant_name: string; status: Status; amount: string; months: number }
export interface Field {
  id: number; name: string; value: string | null; original_value: string | null;
  corrected_by: string | null; needs_check: boolean;
}
export interface RuleResult { rule: string; input_value: string; passed: boolean | null; clause: string }
export interface ReportLoan { lender: string; kind: string; active: boolean; emi: string; overdue: string }
export interface Application extends Row {
  annual_rate: string; new_emi: string; documents: string[]; fields: Field[]; report_loans: ReportLoan[];
  rule_results: RuleResult[]; memo: { text: string; version: number } | null;
  decision: { officer: string; decision: "approved" | "rejected"; reason: string } | null;
}
export interface Clause { number: string; section: string; text: string }
export interface Loan { salary: number; existing_emi: number; amount: number; annual_rate: number; months: number }
export interface EmiResult {
  salary: string; existing_emi: string; new_emi: string; share: string; limit: string; largest_loan: string;
}
export interface ChatReply { text: string; by_ai: boolean; clauses: Clause[]; emi: EmiResult | null }
export interface Person {
  number: number; risk: number; threshold: number; flagged: boolean; defaulted: boolean;
  reasons: { text: string; raises_risk: boolean }[];
}
export interface Account { id: number; username: string; role: "officer" | "admin"; active: boolean }

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

const KEY = "loansense-user";
export const SESSION_ENDED = "session-ended";

// sessionStorage: a refresh keeps you signed in, and closing the tab forgets you.
export function savedUser(): User | null {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null"); } catch { return null; }
}
export function saveUser(user: User | null) {
  if (user) sessionStorage.setItem(KEY, JSON.stringify(user));
  else sessionStorage.removeItem(KEY);
}

export async function api<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const token = savedUser()?.token;
  const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(path, { method, headers, signal, body: isForm || body === undefined ? body : JSON.stringify(body) });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("Cannot reach the server. Is it running?", 0);
  }
  if (response.ok) return (response.status === 204 ? undefined : await response.json()) as T;
  if (response.status === 401 && token) window.dispatchEvent(new Event(SESSION_ENDED));
  const detail = await response.json().then((data) => data.detail, () => null);
  const message = Array.isArray(detail)
    ? detail.map((item) => `${String(item.loc.at(-1)).replaceAll("_", " ")}: ${item.msg}`).join("; ")
    : detail ?? "Something went wrong on the server.";
  throw new ApiError(message, response.status);
}

export const messageOf = (error: unknown) => error instanceof Error ? error.message : "Something went wrong.";
