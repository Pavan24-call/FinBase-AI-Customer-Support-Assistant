import React from "react";

function Header({ status, onNewChat, hasMessages }) {
  return (
    <header className="app-header">
      <div className="header-brand">
        <div className="brand-badge">FB</div>
        <div>
          <h1 className="brand-title">FinBase Support</h1>
          <p className="brand-subtitle">AI-powered financial assistance</p>
        </div>
      </div>

      <div className="header-actions">
        <span className={`status-pill status-${status}`}>
          <span className="status-dot" />
          {status === "online" ? "Online" : status === "empty" ? "No Index" : "Offline"}
        </span>
        {hasMessages && (
          <button
            type="button"
            className="reset-btn"
            onClick={onNewChat}
            title="Start a new conversation"
          >
            New Chat
          </button>
        )}
      </div>
    </header>
  );
}

export default Header;
