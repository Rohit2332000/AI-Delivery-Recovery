
import { useState } from "react";
import {
  MessageCircle,
  Package,
  Phone,
  ArrowRight,
  Send,
} from "lucide-react";
import api from "../services/api";

export default function CustomerChat() {
  const [awb, setAwb] = useState("");
  const [phone, setPhone] = useState("");

  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);

  const [error, setError] = useState("");
  const [historyError, setHistoryError] = useState("");

  const [customer, setCustomer] = useState(null);
  const [accessToken, setAccessToken] = useState("");

  const [messages, setMessages] = useState([]);
  const [message, setMessage] = useState("");

  const loadMessages = async (conversationId, token) => {
  const response = await api.get(
    `/conversations/customer-chat/${conversationId}/messages`,
    {
      params: {
        page: 1,
        page_size: 100,
      },
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  const data = response.data;

  const messageList = Array.isArray(data)
    ? data
    : data.items || data.messages || data.results || [];

  console.log("Customer chat history:", data);
  console.log("Loaded messages:", messageList);

  setMessages(messageList);
};

  const handleVerify = async (event) => {
    event.preventDefault();

    if (!awb.trim() || !/^\d{10}$/.test(phone)) {
      setError("Enter a valid AWB and 10-digit registered mobile number.");
      return;
    }

    setLoading(true);
    setError("");
    setHistoryError("");

    try {
      const response = await api.post("/conversations/customer/access", {
        awb: awb.trim().toUpperCase(),
        phone,
      });

      const customerData = response.data;
      const token = customerData.access_token;

      setCustomer(customerData);
      setAccessToken(token);

      try {
        await loadMessages(customerData.conversation_id, token);
      } catch {
        setHistoryError("Unable to load previous messages.");
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to verify shipment details."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async (event) => {
    event.preventDefault();

    const content = message.trim();

    if (!content || sending || !customer || !accessToken) {
      return;
    }

    setSending(true);
    setHistoryError("");

    try {
      await api.post(
        `/conversations/customer-chat/${customer.conversation_id}/messages`,
        {
          message: content,
        },
        {
          headers: {
            Authorization: `Bearer ${accessToken}`,
          },
        }
      );

      setMessage("");

      await loadMessages(customer.conversation_id, accessToken);
    } catch (err) {
      setHistoryError(
        err.response?.data?.detail ||
          "Unable to send your message. Please try again."
      );
    } finally {
      setSending(false);
    }
  };

  const getSenderName = (sender) => {
    if (sender === "customer") return "You";
    if (sender === "operator") return "Support Operator";
    if (sender === "assistant") return "Dellivery Assistant";
    return "Support";
  };

  return (
    <div className="customer-chat-page">
      <header className="customer-chat-header">
        <MessageCircle size={26} />

        <div>
          <h2>Dellivery Support</h2>
          <span>AI Delivery Assistant</span>
        </div>
      </header>

      <main className="customer-chat-body">
        {!customer ? (
          <div className="customer-chat-welcome">
            <Package size={38} />

            <h2>Track your delivery</h2>

            <p>
              Verify your shipment details to continue your
              conversation with Dellivery Support.
            </p>

            <form
              onSubmit={handleVerify}
              className="customer-verify-form"
            >
              <label>AWB / Tracking ID</label>

              <input
                value={awb}
                onChange={(e) => setAwb(e.target.value)}
                placeholder="Enter your tracking ID"
                required
              />

              <label>Registered mobile number</label>

              <div className="customer-phone-input">
                <Phone size={18} />

                <input
                  type="tel"
                  value={phone}
                  onChange={(e) =>
                    setPhone(
                      e.target.value.replace(/\D/g, "").slice(0, 10)
                    )
                  }
                  placeholder="10-digit mobile number"
                  maxLength={10}
                  required
                />
              </div>

              {error && (
                <p className="customer-chat-error">{error}</p>
              )}

              <button
                type="submit"
                disabled={
                  loading || !awb.trim() || phone.length !== 10
                }
              >
                {loading ? "Verifying..." : "Verify and continue"}

                {!loading && <ArrowRight size={18} />}
              </button>
            </form>
          </div>
        ) : (
          <>
            <div className="customer-chat-welcome">
              <h2>Welcome, {customer.customer_name}!</h2>

              <p>Shipment: {customer.awb}</p>

              <p>
                Conversation status: {customer.conversation_status}
              </p>

              <p>
                {customer.is_human_handover
                  ? "A support operator is handling your conversation."
                  : "Your shipment has been verified."}
              </p>

              {customer.is_opted_out && (
                <p className="customer-chat-error">
                  Messaging is disabled for this shipment.
                </p>
              )}
            </div>

            {historyError && (
              <p className="customer-chat-error">
                {historyError}
              </p>
            )}

            <div className="customer-message-list">
              {messages.map((item) => (
                <div
                  key={item.id}
                  className={`customer-message-row ${item.sender_type}`}
                >
                  <div className="customer-message-bubble">
                    <span className="customer-message-sender">
                      {getSenderName(item.sender_type)}
                    </span>

                    <p>{item.content}</p>
                  </div>
                </div>
              ))}

              {messages.length === 0 && !historyError && (
                <p>No previous messages yet. Start a conversation!</p>
              )}
            </div>

            <form
              className="customer-chat-composer"
              onSubmit={handleSend}
            >
              <input
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={
                  customer.is_opted_out
                    ? "Messaging is disabled"
                    : "Type your message..."
                }
                disabled={sending || customer.is_opted_out}
              />

              <button
                type="submit"
                disabled={
                  sending ||
                  !message.trim() ||
                  customer.is_opted_out
                }
              >
                <Send size={18} />
              </button>
            </form>
          </>
        )}
      </main>
    </div>
  );
}
