import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import Shell from "./layouts/Shell";
import Agents from "./pages/Agents";
const Analytics = lazy(() => import("./pages/Analytics")); // charts are loaded only when needed
import Audit from "./pages/Audit";
import Create from "./pages/Create";
import Login from "./pages/Login";
import { WorkflowDetail, WorkflowList } from "./pages/Monitor";
import Overview from "./pages/Overview";
import Reports from "./pages/Reports";
import Studio from "./pages/Studio";
import Team from "./pages/Team";
import "./styles.css";

function App() {
  const { user, ready, can } = useAuth();
  if (!ready) return <p className="muted">Loading…</p>;
  if (!user) return <Login />;
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<Overview />} />
        <Route path="/new" element={<Create />} />
        <Route path="/workflows" element={<WorkflowList />} />
        <Route path="/workflows/:id" element={<WorkflowDetail />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/studio" element={can("prompt:manage") ? <Studio /> : <Navigate to="/" replace />} />
        <Route path="/analytics" element={<Suspense fallback={<p>Loading…</p>}><Analytics /></Suspense>} />
        <Route path="/reports/:id?" element={<Reports />} />
        <Route path="/audit" element={can("audit:read") ? <Audit /> : <Navigate to="/" replace />} />
        <Route path="/team" element={can("user:manage") ? <Team /> : <Navigate to="/" replace />} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Route>
    </Routes>
  );
}

const client = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <AuthProvider>
        <BrowserRouter><App /></BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);
