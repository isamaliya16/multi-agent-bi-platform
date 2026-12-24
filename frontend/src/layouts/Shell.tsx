import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";

export default function Shell() {
  const { user, signOut, can } = useAuth();
  const go = useNavigate();
  const links: [string, string, boolean][] = [
    ["/", "Overview", true],
    ["/new", "Create workflow", true],
    ["/workflows", "Workflow monitor", true],
    ["/agents", "Agents", true],
    ["/studio", "Prompt studio", can("prompt:manage")],
    ["/analytics", "Analytics", true],
    ["/reports", "Reports", true],
    ["/audit", "Audit", can("audit:read")],
    ["/team", "Team", can("user:manage")],
  ];
  return (
    <div className="shell">
      <nav aria-label="Main">
        <b>Business Intelligence</b>
        {links.filter((l) => l[2]).map(([to, text]) => (
          <NavLink key={to} to={to} end={to === "/"}>{text}</NavLink>
        ))}
        <div className="who">
          <span>{user?.email}</span>
          <span className="muted">{user?.roles.join(", ")}</span>
          <button onClick={() => signOut().then(() => go("/"))}>Sign out</button>
        </div>
      </nav>
      <main><Outlet /></main>
    </div>
  );
}
