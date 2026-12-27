import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  MessageSquare,
  Package,
  ChartNoAxesCombined,
  Settings,
  Truck,
} from "lucide-react";

const navigation = [
  { name: "Dashboard", path: "/", icon: LayoutDashboard },
  { name: "Conversations", path: "/conversations", icon: MessageSquare },
  { name: "Shipments", path: "/shipments", icon: Package },
  { name: "Analytics", path: "/analytics", icon: ChartNoAxesCombined },
  { name: "Settings", path: "/settings", icon: Settings },
];

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">
          <Truck size={22} />
        </div>
        <div>
          <h2>Dellivery</h2>
          <span>AI RECOVERY PLATFORM</span>
        </div>
      </div>

      <div className="sidebar-section-label">WORKSPACE</div>

      <nav className="sidebar-nav">
        {navigation.map(({ name, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `sidebar-link ${isActive ? "active" : ""}`
            }
          >
            <Icon size={19} />
            <span>{name}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <span className="status-dot" />
        All systems operational
      </div>
    </aside>
  );
}
