import { useEffect, type ReactNode } from "react";
import { HashRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Chatbot from "./components/Chatbot";
import Navbar from "./components/Navbar";
import type { User } from "./lib/api";
import { SessionProvider, useSession } from "./lib/session";
import ApplicationPage from "./pages/ApplicationPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import CalculatorPage from "./pages/CalculatorPage";
import PolicyPage from "./pages/PolicyPage";
import RiskDemoPage from "./pages/RiskDemoPage";
import SignInPage from "./pages/SignInPage";
import UsersPage from "./pages/UsersPage";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

/** This only picks the screen. The server checks the role again on every request. */
function Only({ role, children }: { role: User["role"]; children: ReactNode }) {
  const { user } = useSession();
  const { pathname } = useLocation();
  if (!user) return <Navigate to="/" state={{ from: pathname }} replace />;
  return user.role === role ? children : <Navigate to="/" replace />;
}

function Site() {
  const { user } = useSession();
  return (
    <>
      <Navbar />
      <main>
        <Routes>
          <Route path="/" element={<SignInPage />} />
          <Route path="/calculator" element={<CalculatorPage />} />
          <Route path="/applications" element={<Only role="officer"><ApplicationsPage /></Only>} />
          <Route path="/applications/:id" element={<Only role="officer"><ApplicationPage /></Only>} />
          <Route path="/policy" element={<Only role="officer"><PolicyPage /></Only>} />
          <Route path="/risk-demo" element={<Only role="officer"><RiskDemoPage /></Only>} />
          <Route path="/users" element={<Only role="admin"><UsersPage /></Only>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      {/* The key gives every person a new, empty chat. */}
      {user?.role === "officer" && <Chatbot key={user.token} />}
    </>
  );
}

export default function App() {
  return (
    <SessionProvider>
      <HashRouter>
        <ScrollToTop />
        <Site />
      </HashRouter>
    </SessionProvider>
  );
}
