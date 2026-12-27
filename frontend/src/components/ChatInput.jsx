import React, { useState } from "react";

function ChatInput({ onSend, disabled }) {
  const [text, setText] = useState("");

  const handleSubmit = (event) => {
    event.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || disabled) {
      return;
    }
    onSend(trimmed);
    setText("");
  };

  return (
    <form className="chat-input-form" onSubmit={handleSubmit}>
      <input
        type="text"
        className="chat-input"
        placeholder="Ask your question about Fixed Deposits, UPI, Cards, Loans, or KYC..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={disabled}
        maxLength={500}
      />
      <button
        type="submit"
        className="send-btn"
        disabled={disabled || !text.trim()}
      >
        Send
      </button>
    </form>
  );
}

export default ChatInput;
