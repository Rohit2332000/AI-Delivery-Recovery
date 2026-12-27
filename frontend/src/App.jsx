import { Routes, Route, Navigate } from "react-router-dom";
import MainLayout from "./components/layout/MainLayout";

import Dashboard from "./pages/Dashboard";
import Conversations from "./pages/Conversations";
import Shipments from "./pages/Shipments";
import Analytics from "./pages/Analytics";
import Settings from "./pages/Settings";
import CustomerChat from "./pages/CustomerChat";

export default function App() {
  return (
    <Routes>
      <Route path="/chat" element={<CustomerChat />} />

      <Route element={<MainLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/conversations" element={<Conversations />} />
        <Route path="/shipments" element={<Shipments />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}