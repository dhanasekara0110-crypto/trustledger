import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogOut, Menu, ChevronRight } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { ConfirmDialog } from "../common/ConfirmDialog";
import { initials } from "../../utils/format";

const LABELS: Record<string, string> = {
  admin: "Dashboard",
  members: "Members",
  payments: "Payments",
  donations: "Donations",
  expenses: "Expenses",
  reports: "Reports",
  "audit-logs": "Audit logs",
  security: "Security",
  settings: "Settings",
};

export function AdminHeader({ onMenu }: { onMenu: () => void }) {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [confirm, setConfirm] = useState(false);

  const segs = pathname.split("/").filter(Boolean);

  const crumbs = segs.map((s, i) => ({
    to: "/" + segs.slice(0, i + 1).join("/"),
    label: LABELS[s] ?? (/^\d+$/.test(s) ? `Member #${s}` : s),
  }));

  const display =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.username ||
    "Administrator";

  return (
    <header className="a-head">
      <button
        className="icon-btn a-menu"
        onClick={onMenu}
        aria-label="Open navigation"
      >
        <Menu size={20} />
      </button>

      <nav className="a-crumbs" aria-label="Breadcrumb">
        {crumbs.map((c, i) => (
          <span key={c.to} className="a-crumb">
            {i > 0 && <ChevronRight size={14} />}
            {i === crumbs.length - 1 ? (
              <strong aria-current="page">{c.label}</strong>
            ) : (
              <Link to={c.to}>{c.label}</Link>
            )}
          </span>
        ))}
      </nav>

      <div className="a-head-right">
        <div className="a-profile">
          <span className="a-avatar" aria-hidden>
            {initials(display)}
          </span>
          <span className="a-profile-text">
            <strong>{display}</strong>
            <small>
              {user?.role ??
                (user?.is_superuser
                  ? "Superuser"
                  : user?.is_staff
                    ? "Staff"
                    : "Administrator")}
            </small>
          </span>
        </div>

        <button
          className="icon-btn"
          onClick={() => setConfirm(true)}
          aria-label="Log out"
          title="Log out"
        >
          <LogOut size={18} />
        </button>
      </div>

      <ConfirmDialog
        open={confirm}
        title="Log out?"
        message="You will need to sign in again to reach the admin workspace."
        confirmLabel="Log out"
        onCancel={() => setConfirm(false)}
        onConfirm={() => {
          void logout();
          navigate("/login", { replace: true });
        }}
      />
    </header>
  );
}
