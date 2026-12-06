import { NavLink, useNavigate } from "react-router-dom";
import { BarChart2, FileText, LayoutDashboard, LogOut, MessageSquare, Sliders, Upload, User } from "lucide-react";

const NAV = [
  { section: "Overview", items: [
    { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
    { label: "Applications", path: "/applications", icon: FileText },
  ] },
  { section: "Analysis", items: [
    { label: "Analytics", path: "/analytics", icon: BarChart2 },
    { label: "Simulator", path: "/simulation", icon: Sliders },
    { label: "Advisor", path: "/assistant", icon: MessageSquare },
  ] },
  { section: "Tools", items: [
    { label: "Batch scoring", path: "/batch", icon: Upload },
    { label: "Profile", path: "/profile", icon: User },
  ] },
];

export function Sidebar({ open = false }) {
  const navigate = useNavigate();
  let user = {};
  try {
    user = JSON.parse(localStorage.getItem("user") || "{}");
  } catch {
    user = {};
  }
  const email = user.email || localStorage.getItem("user_email") || "";

  const signOut = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    localStorage.removeItem("user_email");
    navigate("/login");
  };

  return (
    <aside id="app-sidebar" className="app-sidebar" data-open={open} aria-label="Main">
      <div className="app-brand">
        <span className="app-brand-name">Credit<span>IQ</span></span>
        <p>Credit risk intelligence</p>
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
