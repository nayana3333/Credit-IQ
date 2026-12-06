import { Suspense, lazy, useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import AppLayout from "./components/layout/AppLayout";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import Register from "./pages/Register";

const Assistant = lazy(() => import("./pages/Assistant"));
const Analytics = lazy(() => import("./pages/Analytics"));
const Applications = lazy(() => import("./pages/Applications"));
const BatchPredict = lazy(() => import("./pages/BatchPredict"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const ApplicationDecision = lazy(() => import("./pages/ApplicationDecision"));
const ApplicationForm = lazy(() => import("./pages/ApplicationForm"));
const Profile = lazy(() => import("./pages/Profile"));
const Simulation = lazy(() => import("./pages/Simulation"));

const TITLES = [
  [/^\/$/, "CreditIQ: credit decisions you can explain"],
  [/^\/login$/, "Sign in"],
  [/^\/register$/, "Create account"],
  [/^\/dashboard$/, "Dashboard"],
  [/^\/applications$/, "Applications"],
  [/^\/applications\/new$/, "New application"],
  [/^\/applications\/\d+$/, "Decision report"],
  [/^\/analytics$/, "Analytics"],
  [/^\/simulation$/, "What-if simulator"],
  [/^\/assistant$/, "Advisor"],
  [/^\/batch$/, "Batch scoring"],
  [/^\/profile$/, "Profile"],
];

function PageTitle() {
  const { pathname } = useLocation();
  useEffect(() => {
    const match = TITLES.find(([pattern]) => pattern.test(pathname));
    if (!match) document.title = "Page not found | CreditIQ";
    else document.title = pathname === "/" ? match[1] : `${match[1]} | CreditIQ`;
  }, [pathname]);
  return null;
}

function RouteFallback() {
  return <div className="p-6 text-[13px] text-[#737373]">Loading...</div>;
}

function Protected({ children }) {
  if (!localStorage.getItem("token")) {
    return <Navigate to="/login" replace />;
  }

  return (
    <AppLayout>
      <Suspense fallback={<RouteFallback />}>{children}</Suspense>
    </AppLayout>
  );
}

export default function App() {
  const signedIn = Boolean(localStorage.getItem("token"));

  return (
    <>
    <PageTitle />
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/" element={signedIn ? <Navigate to="/dashboard" replace /> : <Landing />} />
      <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
      <Route path="/applications" element={<Protected><Applications /></Protected>} />
      <Route path="/applications/new" element={<Protected><ApplicationForm /></Protected>} />
      <Route path="/applications/:id" element={<Protected><ApplicationDecision /></Protected>} />
      <Route path="/analytics" element={<Protected><Analytics /></Protected>} />
      <Route path="/simulation" element={<Protected><Simulation /></Protected>} />
      <Route path="/assistant" element={<Protected><Assistant /></Protected>} />
      <Route path="/batch" element={<Protected><BatchPredict /></Protected>} />
      <Route path="/profile" element={<Protected><Profile /></Protected>} />
      <Route path="*" element={<NotFound />} />
    </Routes>
    </>
  );
}
