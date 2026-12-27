import React, { useEffect, useState } from "react";
import Header from "../components/Header.jsx";
import ChatWindow from "../components/ChatWindow.jsx";
import ChatInput from "../components/ChatInput.jsx";
import ErrorMessage from "../components/ErrorMessage.jsx";
import {
  checkBackendHealth,
  resetChatSession,
  sendChatMessage,
} from "../services/api.js";

function makeSessionId() {
  return `session_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function SupportPage() {
  const [conversationId, setConversationId] = useState(makeSessionId);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [backendStatus, setBackendStatus] = useState("offline");

  useEffect(() => {
    let active = true;
    checkBackendHealth()
      .then((health) => {
        if (!active) return;
        setBackendStatus(health.indexed_chunks > 0 ? "online" : "empty");
      })
      .catch(() => {
        if (!active) return;
        setBackendStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSend = async (question) => {
    setError("");
    const userMessage = {
      id: `user_${Date.now()}`,
      role: "user",
      content: question,
    };
    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      const data = await sendChatMessage(question, conversationId);
      const assistantMessage = {
        id: `bot_${Date.now()}`,
        role: "assistant",
        content: data.answer,
        sources: data.sources || [],
        grounded: data.grounded,
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setBackendStatus("online");
    } catch (err) {
      setError(err.message || "Unable to reach the FinBase support server.");
    } finally {
      setLoading(false);
    }
  };

  const handleNewChat = async () => {
    setError("");
    try {
      await resetChatSession(conversationId);
    } catch {
      // Ignore reset error when starting a fresh local session ID anyway
    }
    setConversationId(makeSessionId());
    setMessages([]);
  };

  return (
    <div className="page-shell">
      <div className="chat-shell">
        <Header
          status={backendStatus}
          onNewChat={handleNewChat}
          hasMessages={messages.length > 0}
        />

        <ChatWindow
          messages={messages}
          loading={loading}
          onSelectSuggestion={handleSend}
        />

        <div className="composer-area">
          <ErrorMessage message={error} onDismiss={() => setError("")} />
          <ChatInput onSend={handleSend} disabled={loading} />
          <p className="disclaimer">
            Responses are generated strictly from FinBase policy PDFs. Always verify
            critical financial decisions with official customer support.
          </p>
        </div>
      </div>
    </div>
  );
}

export default SupportPage;
