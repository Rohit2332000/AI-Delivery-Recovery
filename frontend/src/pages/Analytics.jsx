import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import analyticsService from "../services/analyticsService";

export default function Analytics() {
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
        err.response?.data?.detail || "Unable to load analytics."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (loading) return <div className="page-loading">Loading analytics...</div>;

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

  const dailyMetrics = analytics?.daily_metrics || [];
  const breakdown = analytics?.recovery_breakdown || [];

  return (
    <div className="analytics-page">
      <div className="page-heading">
        <div>
          <h2>Recovery Analytics</h2>
          <p>Track daily recovery activity and action performance.</p>
        </div>
        <button className="refresh-button" onClick={loadAnalytics}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className="analytics-summary-grid">
        <div className="dashboard-panel">
          <span>Total Shipments</span>
          <strong>{analytics?.summary?.total_shipments ?? 0}</strong>
        </div>
        <div className="dashboard-panel">
          <span>Total NDRs</span>
          <strong>{analytics?.summary?.total_ndrs ?? 0}</strong>
        </div>
        <div className="dashboard-panel">
          <span>Recovery Rate</span>
          <strong>{analytics?.summary?.recovery_rate ?? 0}%</strong>
        </div>
      </div>

      <div className="dashboard-panel chart-panel">
        <h3>Daily Recovery Activity</h3>
        {dailyMetrics.length === 0 ? (
          <p>No daily recovery data available.</p>
        ) : (
          <div className="chart-container">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailyMetrics}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar
                  dataKey="successful"
                  name="Successful"
                  fill="#16a34a"
                  radius={[5, 5, 0, 0]}
                />
                <Bar
                  dataKey="failed"
                  name="Failed"
                  fill="#ef4444"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="dashboard-panel">
        <h3>Recovery Breakdown</h3>
        {breakdown.length === 0 ? (
          <p>No recovery actions recorded.</p>
        ) : (
          <div className="breakdown-list">
            {breakdown.map((item) => (
              <div className="breakdown-row" key={item.action_type}>
                <div>
                  <strong>{item.action_type.replaceAll("_", " ")}</strong>
                  <span>{item.total} total actions</span>
                </div>
                <div className="breakdown-counts">
                  <span className="success-count">
                    {item.successful} successful
                  </span>
                  <span className="failed-count">
                    {item.failed} failed
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}