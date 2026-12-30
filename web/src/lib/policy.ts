import { useEffect, useState } from "react";
import { api, messageOf, type Clause } from "./api";

export function usePolicy() {
  const [clauses, setClauses] = useState<Clause[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { api<Clause[]>("GET", "/policy").then(setClauses, (problem) => setError(messageOf(problem))); }, []);
  return { clauses, error };
}
