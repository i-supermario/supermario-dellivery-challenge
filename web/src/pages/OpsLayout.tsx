import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../api";

export default function OpsLayout() {
  const [user, setUser] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    api<{ user: string }>("/api/auth/me").then((r) => setUser(r.user)).catch(() => {});
  }, []);

  async function logout() {
    await api("/api/auth/logout", { method: "POST" });
    navigate("/login");
  }

  if (!user) return <div className="center-page muted">Loading…</div>;
  return (
    <div className="ops">
      <header className="topbar">
        <strong>NDR Rescue</strong>
        <nav>
          <NavLink to="/ops" end>Conversations</NavLink>
          <NavLink to="/ops/metrics">Metrics</NavLink>
          <NavLink to="/ops/brands">Brands</NavLink>
        </nav>
        <span className="spacer" />
        <span className="muted small">{user}</span>
        <button className="link" onClick={logout}>Log out</button>
      </header>
      <main><Outlet /></main>
    </div>
  );
}
