import { Bell, Search, UserCircle } from "lucide-react";

export default function Header({ title }) {
  return (
    <header className="topbar">
      <div className="topbar-title">
        <h1>{title}</h1>
        <p>Manage your delivery recovery operations</p>
      </div>

      <div className="topbar-actions">
        <div className="header-search">
          <Search size={17} />
          <input type="text" placeholder="Search anything..." />
        </div>

        <button className="icon-button" aria-label="Notifications">
          <Bell size={19} />
        </button>

        <div className="header-profile">
          <UserCircle size={30} />
          <div>
            <strong>Operations Admin</strong>
            <span>Administrator</span>
          </div>
        </div>
      </div>
    </header>
  );
}
