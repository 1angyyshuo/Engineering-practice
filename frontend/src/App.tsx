import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./store/auth";
import AppLayout from "./layout/AppLayout";
import Login from "./pages/Login";
import Datasources from "./pages/Datasources";
import Workbench from "./pages/Workbench";
import Chat from "./pages/Chat";
import Semantic from "./pages/Semantic";
import Eval from "./pages/Eval";
import Settings from "./pages/Settings";

function RequireAuth({ children }: { children: JSX.Element }) {
  const loc = useLocation();
  const tok = localStorage.getItem("lq_token");
  if (!tok) return <Navigate to="/login" state={{ from: loc }} replace />;
  return children;
}

export default function App() {
  const loadMe = useAuth((s) => s.loadMe);
  useEffect(() => {
    if (localStorage.getItem("lq_token")) loadMe();
  }, [loadMe]);

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/chat" replace />} />
        <Route path="datasources" element={<Datasources />} />
        <Route path="workbench" element={<Workbench />} />
        <Route path="chat" element={<Chat />} />
        <Route path="semantic" element={<Semantic />} />
        <Route path="eval" element={<Eval />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
