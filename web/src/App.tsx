import { useEffect, type ReactNode } from "react";
import { MotionConfig } from "motion/react";
import { HashRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Chatbot from "./components/Chatbot";
import Footer from "./components/Footer";
import Navbar from "./components/Navbar";
import Scene from "./components/Scene";
import type { User } from "./lib/api";
import { SessionProvider, useSession } from "./lib/session";
import ApplicationPage from "./pages/ApplicationPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import HomePage from "./pages/HomePage";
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
  if (!user) return <Navigate to="/sign-in" state={{ from: pathname }} replace />;
  return user.role === role ? children : <Navigate to="/" replace />;
}

function Site() {
  const { user } = useSession();
  return (
    <div className="relative isolate flex min-h-screen flex-col">
      <Scene />
      <Navbar />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/sign-in" element={<SignInPage />} />
          <Route path="/applications" element={<Only role="officer"><ApplicationsPage /></Only>} />
          <Route path="/applications/:id" element={<Only role="officer"><ApplicationPage /></Only>} />
          <Route path="/policy" element={<Only role="officer"><PolicyPage /></Only>} />
          <Route path="/risk-demo" element={<Only role="officer"><RiskDemoPage /></Only>} />
          <Route path="/users" element={<Only role="admin"><UsersPage /></Only>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
      {/* The key gives every person a new, empty chat. */}
      {user?.role !== "admin" && <Chatbot key={user?.token} />}
    </div>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <SessionProvider>
        <HashRouter>
          <ScrollToTop />
          <Site />
        </HashRouter>
      </SessionProvider>
    </MotionConfig>
  );
}
