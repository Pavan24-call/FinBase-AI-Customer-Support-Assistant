import React from "react";

function LoadingIndicator() {
  return (
    <div className="message-row message-assistant">
      <div className="message-bubble loading-bubble">
        <span className="message-sender">FinBase Assistant</span>
        <div className="typing-dots" aria-label="Searching knowledge base">
          <span />
          <span />
          <span />
          <small>Searching FinBase policies...</small>
        </div>
      </div>
    </div>
  );
}

export default LoadingIndicator;
