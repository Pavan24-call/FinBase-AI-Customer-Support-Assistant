import React, { useEffect, useRef } from "react";
import ChatMessage from "./ChatMessage.jsx";
import LoadingIndicator from "./LoadingIndicator.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

function ChatWindow({ messages, loading, onSelectSuggestion }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  return (
    <main className="chat-window">
      {messages.length === 0 ? (
        <SuggestedQuestions onSelect={onSelectSuggestion} disabled={loading} />
      ) : (
        <div className="message-list">
          {messages.map((msg) => (
            <ChatMessage key={msg.id} message={msg} />
          ))}
          {loading && <LoadingIndicator />}
          <div ref={bottomRef} />
        </div>
      )}
    </main>
  );
}

export default ChatWindow;
