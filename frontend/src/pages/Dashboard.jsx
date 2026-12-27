import { useEffect, useState } from "react";
import {
  Package,
  AlertCircle,
  CheckCircle2,
  Clock,
  IndianRupee,
  RefreshCw,
} from "lucide-react";
import analyticsService from "../services/analyticsService";

const statCards = [
  {
    key: "total_shipments",
    label: "Total Shipments",
    icon: Package,
    color: "blue",
  },
  {
    key: "open_ndrs",
    label: "Open NDRs",
    icon: AlertCircle,
    color: "orange",
  },
  {
    key: "successful_recoveries",
    label: "Successful Recoveries",
    icon: CheckCircle2,
    color: "green",
  },
  {
    key: "pending_recoveries",
    label: "Pending Recoveries",
    icon: Clock,
    color: "purple",
  },
];

export default function Dashboard() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAnalytics = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await analyticsService.getDashboardAnalytics();
      setAnalytics(data);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load dashboard analytics."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (loading) {
    return <div className="page-loading">Loading dashboard...</div>;
  }

  if (error) {
    return (
      <div className="error-state">
        <p>{error}</p>
        <button onClick={loadAnalytics}>
          <RefreshCw size={16} /> Retry
        </button>
      </div>
    );
  }

  const summary = analytics?.summary || {};

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <h2>Operations Overview</h2>
          <p>Monitor shipment recovery performance and delivery operations.</p>
        </div>

        <button className="refresh-button" onClick={loadAnalytics}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="stats-grid">
        {statCards.map(({ key, label, icon: Icon, color }) => (
          <div className="stat-card" key={key}>
            <div className={`stat-icon ${color}`}>
              <Icon size={21} />
            </div>
            <div className="stat-info">
              <span>{label}</span>
              <strong>{summary[key] ?? 0}</strong>
            </div>
          </div>
        ))}
      </div>

      <div className="dashboard-bottom-grid">
        <div className="dashboard-panel">
          <h3>Recovery Performance</h3>

          <div className="performance-row">
            <span>Recovery Rate</span>
            <strong>{summary.recovery_rate ?? 0}%</strong>
          </div>

          <div className="progress-track">
            <div
              className="progress-fill"
              style={{
                width: `${Math.min(summary.recovery_rate ?? 0, 100)}%`,
              }}
            />
          </div>

          <div className="performance-details">
            <div>
              <span>Successful</span>
              <strong>{summary.successful_recoveries ?? 0}</strong>
            </div>
            <div>
              <span>Failed</span>
              <strong>{summary.failed_recoveries ?? 0}</strong>
            </div>
            <div>
              <span>Resolved NDRs</span>
              <strong>{summary.resolved_ndrs ?? 0}</strong>
            </div>
          </div>
        </div>

        <div className="dashboard-panel recovery-value-panel">
          <div className="stat-icon green">
            <IndianRupee size={21} />
          </div>
          <h3>Total Recovery Value</h3>
          <strong className="recovery-value">
            ₹{Number(analytics?.total_recovery_value ?? 0).toLocaleString("en-IN")}
          </strong>
          <p>Value associated with successful recovery actions in the selected period.</p>
        </div>
      </div>
    </div>
  );
}