import { Outlet, useLocation } from "react-router-dom";
import Sidebar from "./Sidebar";
import Header from "./Header";

const pageTitles = {
  "/": "Dashboard",
  "/conversations": "Conversations",
  "/shipments": "Shipments",
  "/analytics": "Analytics",
  "/settings": "Settings",
};

export default function MainLayout() {
  const location = useLocation();
  const title = pageTitles[location.pathname] || "Dellivery";

  return (
    <div className="app-layout">
      <Sidebar />

      <main className="main-content">
        <Header title={title} />
        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
