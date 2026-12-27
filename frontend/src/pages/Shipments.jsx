import { useEffect, useState } from "react";
import { Search, RefreshCw, Package } from "lucide-react";
import shipmentService from "../services/shipmentService";

export default function Shipments() {
  const [shipments, setShipments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [selectedAwb, setSelectedAwb] = useState("");
const [timeline, setTimeline] = useState(null);
const [timelineLoading, setTimelineLoading] = useState(false);
const [timelineError, setTimelineError] = useState("");

  const pageSize = 50;

  const loadShipments = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await shipmentService.getShipments(page, pageSize, {
        ...(status ? { status } : {}),
      });

      setShipments(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to load shipments.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadShipments();
  }, [page, status]);

  const handleSearch = async (event) => {
    event.preventDefault();

    if (!search.trim()) {
      loadShipments();
      return;
    }

    try {
      setLoading(true);
      setError("");
      const shipment = await shipmentService.getShipmentByAwb(search.trim());
      setShipments(shipment ? [shipment] : []);
      setTotal(shipment ? 1 : 0);
    } catch (err) {
      setShipments([]);
      setTotal(0);
      setError(
        err.response?.status === 404
          ? "No shipment found for this AWB."
          : err.response?.data?.detail || "Shipment search failed."
      );
    } finally {
      setLoading(false);
    }
  };

const openTimeline = async (awb) => {
  setSelectedAwb(awb);
  setTimeline(null);
  setTimelineError("");
  setTimelineLoading(true);

  try {
    const data = await shipmentService.getShipmentTimeline(awb);
    setTimeline(data);
  } catch {
    setTimelineError("Unable to load the shipment timeline.");
  } finally {
    setTimelineLoading(false);
  }
};

  const formatCurrency = (value) =>
    `₹${Number(value || 0).toLocaleString("en-IN")}`;

  return (
    <div className="shipments-page">
      <div className="page-heading">
        <div>
          <h2>Shipment Management</h2>
          <p>Search and monitor shipments and their delivery status.</p>
        </div>
        <button className="refresh-button" onClick={loadShipments}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className="shipment-toolbar">
        <form className="shipment-search" onSubmit={handleSearch}>
          <Search size={18} />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search by AWB number..."
          />
          <button type="submit">Search</button>
        </form>

        <select
          value={status}
          onChange={(event) => {
            setStatus(event.target.value);
            setPage(1);
            setSearch("");
          }}
        >
          <option value="">All statuses</option>
          <option value="in_transit">In transit</option>
          <option value="delivered">Delivered</option>
          <option value="out_for_delivery">Out for delivery</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {error && <div className="inline-error">{error}</div>}

      <div className="dashboard-panel table-panel">
        <div className="table-heading">
          <h3>Shipments</h3>
          <span>{total.toLocaleString("en-IN")} records</span>
        </div>

        
      {selectedAwb && (
        <div className="dashboard-panel timeline-panel">
          <div className="table-heading">
            <div>
              <h3>Shipment Timeline</h3>
              <span>{selectedAwb}</span>
            </div>
            <button
              type="button"
              className="refresh-button"
              onClick={() => openTimeline(selectedAwb)}
              disabled={timelineLoading}
            >
              <RefreshCw size={16} /> Refresh
            </button>
          </div>

          {timelineLoading ? (
            <div className="page-loading">Loading timeline...</div>
          ) : timelineError ? (
            <div className="inline-error">{timelineError}</div>
          ) : timeline?.events?.length ? (
            <div className="shipment-timeline">
              {timeline.events.map((event) => (
                <div className="timeline-event" key={event.id}>
                  <div
  className={`timeline-marker ${
    event.event_type === "customer_message"
      ? "marker-customer"
      : event.event_type === "assistant_message"
      ? "marker-ai"
      : event.event_type.startsWith("recovery_")
      ? "marker-recovery"
      : "marker-system"
  }`}
/>
                  <div className="timeline-event-content">
                    <div className="timeline-event-heading">
                      <h4>{event.title}</h4>
                      <span>
                        {new Date(event.created_at).toLocaleString("en-IN")}
                      </span>
                    </div>
                    <p>{event.description || "No additional details."}</p>
                    <small>
                      {event.source?.replaceAll("_", " ") || "system"}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <Package size={28} />
              <p>No timeline events recorded for this shipment yet.</p>
            </div>
          )}
        </div>
      )}

        {loading ? (
          <div className="page-loading">Loading shipments...</div>
        ) : shipments.length === 0 ? (
          <div className="empty-state">
            <Package size={32} />
            <p>No shipments found.</p>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>AWB Number</th>
                  <th>Order ID</th>
                  <th>Status</th>
                  <th>Payment</th>
                  <th>Amount</th>
                  <th>Delivery Address</th>
                </tr>
              </thead>
              <tbody>
                {shipments.map((shipment) => (
                  <tr key={shipment.id}>
                    <td className="awb-cell">
  <button
    type="button"
    className="awb-link"
    onClick={() => openTimeline(shipment.tms_awb)}
  >
    {shipment.tms_awb}
  </button>
</td>
                    <td>{shipment.order_id || "—"}</td>
                    <td>
                      <span className="status-pill">
                        {shipment.status?.replaceAll("_", " ") || "Unknown"}
                      </span>
                    </td>
                    <td>{shipment.payment_mode || "—"}</td>
                    <td>{formatCurrency(shipment.total_amount)}</td>
                    <td className="address-cell">
                      {shipment.delivery_address || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!search.trim() && total > pageSize && (
          <div className="pagination">
            <button
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => current - 1)}
            >
              Previous
            </button>
            <span>
              Page {page} of {Math.ceil(total / pageSize)}
            </span>
            <button
              disabled={page >= Math.ceil(total / pageSize) || loading}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  );
}