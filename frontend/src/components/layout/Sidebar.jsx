import { NavLink, useNavigate } from "react-router-dom";
import { BarChart2, FileText, LayoutDashboard, LogOut, MessageSquare, Sliders, Upload } from "lucide-react";

import { clearSession, getUser } from "../../session";

const NAV = [
  { section: "Overview", items: [
    { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
    { label: "Applications", path: "/applications", icon: FileText },
    { label: "Batch scoring", path: "/batch", icon: Upload },
  ] },
  { section: "Analysis", items: [
    { label: "Analytics", path: "/analytics", icon: BarChart2 },
    { label: "Simulator", path: "/simulation", icon: Sliders },
    { label: "Advisor", path: "/assistant", icon: MessageSquare },
  ] },
];

export function Sidebar({ open = false }) {
  const navigate = useNavigate();
  const email = getUser().email || "";

  const signOut = () => {
    clearSession();
    navigate("/login");
  };

  return (
    <aside id="app-sidebar" className="app-sidebar" data-open={open} aria-label="Main">
      <div className="app-brand">
        <span className="app-brand-name">Credit<span>IQ</span></span>
        <p>Explainable credit decisions</p>
      </div>

      <nav className="app-nav" aria-label="Pages">
        {NAV.map(({ section, items }) => (
          <div key={section}>
            <p className="app-nav-section">{section}</p>
            {items.map(({ label, path, icon: Icon }) => (
              <NavLink key={path} to={path} className="app-nav-link">
                <Icon size={16} strokeWidth={1.8} aria-hidden="true" />
                {label}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      <div className="app-account">
        <p title={email}>{email || "Signed in"}</p>
        <button type="button" onClick={signOut}>
          <LogOut size={13} strokeWidth={1.8} aria-hidden="true" />
          Sign out
        </button>
      </div>
    </aside>
  );
}

export default Sidebar;
