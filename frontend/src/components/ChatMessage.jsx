import React from "react";
import SourceReferences from "./SourceReferences.jsx";

function ChatMessage({ message }) {
  const isUser = message.role === "user";

  return (
    <div className={`message-row ${isUser ? "message-user" : "message-assistant"}`}>
      <div className="message-bubble">
        <div className="message-label-row">
          <span className="message-sender">
            {isUser ? "You" : "FinBase Assistant"}
          </span>
          {!isUser && message.grounded === false && (
            <span className="not-found-badge">Not found in knowledge base</span>
          )}
        </div>

        <p className="message-text">{message.content}</p>

        {!isUser && <SourceReferences sources={message.sources} />}
      </div>
    </div>
  );
}

export default ChatMessage;
