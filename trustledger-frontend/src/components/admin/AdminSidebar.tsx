import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  Wallet,
  HeartHandshake,
  Receipt,
  BarChart3,
  ScrollText,
  ShieldCheck,
  Settings,
  X,
} from "lucide-react";
import { Logo } from "../common/Logo";

type NavItem = {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  end?: boolean;
};

const GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Overview",
    items: [
      { to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true },
    ],
  },
  {
    title: "Records",
    items: [
      { to: "/admin/members", label: "Members", icon: Users },
      { to: "/admin/payments", label: "Payments", icon: Wallet },
      { to: "/admin/donations", label: "Donations", icon: HeartHandshake },
      { to: "/admin/expenses", label: "Expenses", icon: Receipt },
    ],
  },
  {
    title: "Insight",
    items: [
      { to: "/admin/reports", label: "Reports", icon: BarChart3 },
      { to: "/admin/audit-logs", label: "Audit logs", icon: ScrollText },
    ],
  },
  {
    title: "Account",
    items: [
      { to: "/admin/security", label: "Security", icon: ShieldCheck },
      { to: "/admin/settings", label: "Settings", icon: Settings },
    ],
  },
];

interface Props {
  open: boolean;
  onClose: () => void;
}

export function AdminSidebar({ open, onClose }: Props) {
  return (
    <>
      <div
        className={`a-scrim ${open ? "show" : ""}`}
        onClick={onClose}
        aria-hidden
      />

      <aside
        className={`a-side ${open ? "open" : ""}`}
        aria-label="Admin navigation"
      >
        <div className="a-side-top">
          <Logo to="/admin" />

          <button
            className="a-side-close"
            onClick={onClose}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        <nav>
          {GROUPS.map((g) => (
            <div key={g.title} className="a-group">
              <span className="a-group-title">{g.title}</span>

              {g.items.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={onClose}
                  className={({ isActive }) =>
                    `a-link ${isActive ? "active" : ""}`
                  }
                >
                  <Icon size={19} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="a-side-foot">
          <NavLink to="/" className="a-link">
            <span>&larr; Public website</span>
          </NavLink>
        </div>
      </aside>
    </>
  );
}
