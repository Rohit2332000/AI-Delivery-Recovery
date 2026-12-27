
import { useCallback, useEffect, useState } from "react";
import {
  MessageSquare,
  Send,
  UserCircle,
  RefreshCw,
  Search,
  Phone,
  Package,
  Bot,
  User,
  Hand,
  Play,
} from "lucide-react";
import conversationService from "../services/conversationService";

export default function Conversations() {
  const [conversations, setConversations] = useState([]);
  const [selected, setSelected] = useState(null);
  const [messages, setMessages] = useState([]);
  const [message, setMessage] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [pagination, setPagination] = useState({});
  const [loading, setLoading] = useState(true);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState("");

  const loadConversations = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await conversationService.getConversations(
        page,
        20,
        status
      );

      setConversations(result.items || []);
      setPagination(result.pagination || {});
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load conversations."
      );
    } finally {
      setLoading(false);
    }
  }, [page, status]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const openConversation = async (conversation) => {
    setSelected(conversation);
    setMessages([]);
    setMessagesLoading(true);
    setError("");

    try {
      const result = await conversationService.getMessages(
        conversation.id,
        1,
        100
      );

      console.log("Operator message API response:", result);
console.log("Operator messages:", result.items);

setMessages(result.items || []);

    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load message history."
      );
    } finally {
      setMessagesLoading(false);
    }
  };

  const handleSend = async (event) => {
    event.preventDefault();

    if (!selected || !message.trim() || sending) return;

    const content = message.trim();
    const isHumanMode =
      selected.ai_paused || selected.is_human_handover;

    setMessage("");
    setSending(true);
    setError("");

    const optimisticMessage = {
      id: `temp-${Date.now()}`,
      sender_type: isHumanMode ? "operator" : "customer",
      content,
      created_at: new Date().toISOString(),
    };

    setMessages((current) => [...current, optimisticMessage]);

    try {
      let result;

      if (isHumanMode) {
        result = await conversationService.sendOperatorMessage(
          selected.id,
          content
        );
      } else {
        result = await conversationService.sendMessage(
          selected.id,
          content
        );
      }

      setMessages((current) =>
        current.filter((item) => item.id !== optimisticMessage.id)
      );

      if (isHumanMode && result.message) {
        setMessages((current) => [...current, result.message]);
      } else if (result.assistant_response) {
        setMessages((current) => [
          ...current,
          {
            id: `assistant-${Date.now()}`,
            sender_type: "assistant",
            content: result.assistant_response,
            language: result.language,
            created_at: new Date().toISOString(),
          },
        ]);
      }

      await loadConversations();
    } catch (err) {
      setMessages((current) =>
        current.filter((item) => item.id !== optimisticMessage.id)
      );

      setMessage(content);
      setError(
        err.response?.data?.detail || "Unable to send message."
      );
    } finally {
      setSending(false);
    }
  };

  const handleTakeover = async () => {
    if (!selected || actionLoading) return;

    setActionLoading(true);
    setError("");

    try {
      await conversationService.takeover(selected.id);
      await loadConversations();

      setSelected((current) =>
        current
          ? {
              ...current,
              is_human_handover: true,
              ai_paused: true,
              status: "handed_over",
            }
          : current
      );
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to take over conversation."
      );
    } finally {
      setActionLoading(false);
    }
  };

  const handleResume = async () => {
    if (!selected || actionLoading) return;

    setActionLoading(true);
    setError("");

    try {
      await conversationService.resume(selected.id);
      await loadConversations();

      setSelected((current) =>
        current
          ? {
              ...current,
              is_human_handover: false,
              ai_paused: false,
              status: "active",
            }
          : current
      );
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to resume AI."
      );
    } finally {
      setActionLoading(false);
    }
  };

  const filteredConversations = conversations.filter((item) => {
    const term = search.toLowerCase();

    return (
      (item.customer?.name || "").toLowerCase().includes(term) ||
      (item.shipment?.awb || "").toLowerCase().includes(term) ||
      (item.customer?.phone || "").includes(term)
    );
  });

  const formatTime = (value) => {
    if (!value) return "No activity";

    return new Date(value).toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const formatAmount = (value) =>
    new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(value || 0);

  return (
    <div className="conversations-page">
      <div className="page-heading">
        <div>
          <h2>Customer Conversations</h2>
          <p>
            Monitor customer interactions and manage AI recovery
            conversations.
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={loadConversations}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="conversation-inbox">
        <aside className="conversation-sidebar dashboard-panel">
          <div className="conversation-sidebar-header">
            <h3>Inbox</h3>
            <span>{pagination.total || 0} conversations</span>
          </div>

          <div className="conversation-search">
            <Search size={17} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search customer or AWB..."
            />
          </div>

          <select
            className="conversation-status-filter"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
              setSelected(null);
              setMessages([]);
            }}
          >
            <option value="">All conversations</option>
            <option value="active">Active</option>
            <option value="handed_over">Handed over</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>

          <div className="conversation-list">
            {loading ? (
              <div className="chat-empty">
                Loading conversations...
              </div>
            ) : filteredConversations.length === 0 ? (
              <div className="chat-empty">
                <MessageSquare size={28} />
                <p>No conversations found.</p>
              </div>
            ) : (
              filteredConversations.map((item) => (
                <button
                  key={item.id}
                  className={`conversation-list-item ${
                    selected?.id === item.id ? "selected" : ""
                  }`}
                  onClick={() => openConversation(item)}
                >
                  <div className="conversation-list-avatar">
                    <UserCircle size={25} />
                  </div>

                  <div className="conversation-list-details">
                    <div className="conversation-list-top">
                      <strong>
                        {item.customer?.name || "Unknown customer"}
                      </strong>
                      <small>
                        {formatTime(
                          item.last_message_at || item.created_at
                        )}
                      </small>
                    </div>

                    <span>{item.shipment?.awb || "No AWB"}</span>

                    <div className="conversation-list-bottom">
                      <span
                        className={`conversation-status status-${item.status}`}
                      >
                        {item.is_human_handover
                          ? "Human takeover"
                          : item.status?.replaceAll("_", " ")}
                      </span>

                      {item.ai_paused && (
                        <span className="ai-paused-label">
                          AI paused
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="conversation-pagination">
            <button
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => current - 1)}
            >
              Previous
            </button>

            <span>
              {pagination.page || page} /{" "}
              {pagination.total_pages || 1}
            </span>

            <button
              disabled={
                page >= (pagination.total_pages || 1) || loading
              }
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </button>
          </div>
        </aside>

        <section className="conversation-main dashboard-panel">
          {!selected ? (
            <div className="conversation-placeholder">
              <MessageSquare size={48} />
              <h3>Select a conversation</h3>
              <p>
                Choose a customer from the inbox to view their history.
              </p>
            </div>
          ) : (
            <>
              <div className="conversation-detail-header">
                <div className="conversation-customer">
                  <div className="chat-avatar">
                    <UserCircle size={25} />
                  </div>

                  <div>
                    <strong>
                      {selected.customer?.name || "Customer"}
                    </strong>
                    <span>
                      <Phone size={13} />
                      {selected.customer?.phone || "Phone unavailable"}
                    </span>
                  </div>
                </div>

                <div className="conversation-actions">
                  {selected.ai_paused ||
                  selected.is_human_handover ? (
                    <button
                      className="resume-button"
                      onClick={handleResume}
                      disabled={actionLoading}
                    >
                      <Play size={15} />
                      Resume AI
                    </button>
                  ) : (
                    <button
                      className="takeover-button"
                      onClick={handleTakeover}
                      disabled={actionLoading}
                    >
                      <Hand size={15} />
                      Take over
                    </button>
                  )}
                </div>
              </div>

              <div className="conversation-shipment-info">
                <div>
                  <Package size={17} />
                  <span>
                    <small>AWB</small>
                    <strong>
                      {selected.shipment?.awb || "N/A"}
                    </strong>
                  </span>
                </div>

                <div>
                  <span>
                    <small>Payment</small>
                    <strong>
                      {selected.shipment?.payment_mode || "N/A"}
                    </strong>
                  </span>
                </div>

                <div>
                  <span>
                    <small>Order amount</small>
                    <strong>
                      {formatAmount(selected.shipment?.total_amount)}
                    </strong>
                  </span>
                </div>

                <div>
                  <span>
                    <small>Intent</small>
                    <strong>
                      {selected.current_intent || "Unknown"}
                    </strong>
                  </span>
                </div>
              </div>

              <div className="conversation-message-area">
                {messagesLoading ? (
                  <div className="chat-empty">
                    Loading message history...
                  </div>
                ) : messages.length === 0 ? (
                  <div className="chat-empty">
                    <MessageSquare size={30} />
                    <p>No messages in this conversation yet.</p>
                  </div>
                ) : (
                  messages.map((item) => {
                    const isCustomer =
                      item.sender_type === "customer";
                    const isOperator =
                      item.sender_type === "operator";

                    const senderLabel = isCustomer
                      ? "Customer"
                      : isOperator
                      ? "Human Operator"
                      : "AI Assistant";

                    return (
                      <div
                        key={item.id}
                        className={`conversation-bubble-row ${
                          isCustomer
                            ? "customer-row"
                            : isOperator
                            ? "operator-row"
                            : "assistant-row"
                        }`}
                      >
                        <div
                          className={`conversation-bubble ${
                            isCustomer
                              ? "customer-bubble"
                              : isOperator
                              ? "operator-bubble"
                              : "assistant-bubble"
                          }`}
                        >
                          <span className="message-sender">
                            {isCustomer ? (
                              <User size={13} />
                            ) : isOperator ? (
                              <Hand size={13} />
                            ) : (
                              <Bot size={13} />
                            )}

                            {senderLabel}
                          </span>

                          <p>{item.content}</p>

                          <time>
                            {formatTime(item.created_at)}
                          </time>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>

              {error && (
                <div className="inline-error">{error}</div>
              )}

              <form
                className="chat-input-form"
                onSubmit={handleSend}
              >
                <input
                  value={message}
                  onChange={(event) =>
                    setMessage(event.target.value)
                  }
                  placeholder={
                    selected.ai_paused ||
                    selected.is_human_handover
                      ? "Type a message to the customer..."
                      : "Type a message for the AI agent..."
                  }
                  disabled={sending}
                />

                <button
                  type="submit"
                  disabled={sending || !message.trim()}
                >
                  <Send size={17} />
                  {sending ? "Sending..." : "Send"}
                </button>
              </form>
            </>
          )}
        </section>
      </div>

      {error && !selected && (
        <div className="inline-error">{error}</div>
      )}
    </div>
  );
}
