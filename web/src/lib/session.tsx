import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, savedUser, saveUser, SESSION_ENDED, type User } from "./api";

interface Session { user: User | null; signIn: (user: User) => void; signOut: () => void }
const SessionContext = createContext<Session>(null!);
export const useSession = () => useContext(SessionContext);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState(savedUser);
  const change = (next: User | null) => { saveUser(next); setUser(next); };

  useEffect(() => {
    const ended = () => change(null);
    window.addEventListener(SESSION_ENDED, ended);
    return () => window.removeEventListener(SESSION_ENDED, ended);
  }, []);

  const signOut = () => {
    api("POST", "/auth/logout").catch(() => {});  // the token is read before the next line removes it
    change(null);
  };
  return <SessionContext value={{ user, signIn: change, signOut }}>{children}</SessionContext>;
}
