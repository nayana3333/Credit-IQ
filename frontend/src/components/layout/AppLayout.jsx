import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Menu, X } from "lucide-react";

import { getToken } from "../../session";
import { Sidebar } from "./Sidebar";

export function AppLayout({ children }) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!getToken()) navigate("/login", { replace: true });
  }, [navigate]);

  // The drawer is a phone and small tablet pattern: close it when the page changes or Escape is pressed.
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">Skip to content</a>

      <header className="app-topbar">
        <button
          type="button"
          className="app-topbar-button"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="app-sidebar"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>
        <span className="app-topbar-title">Credit<span>IQ</span></span>
      </header>

      <Sidebar open={open} />
      {open && <div className="app-scrim" onClick={() => setOpen(false)} aria-hidden="true" />}

      <main id="main" tabIndex={-1} className="app-main">{children}</main>
    </div>
  );
}

export default AppLayout;
