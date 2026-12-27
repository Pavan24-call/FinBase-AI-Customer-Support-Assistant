const rawApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE_URL =
  rawApiBase === undefined
    ? import.meta.env.DEV
      ? "http://127.0.0.1:8000"
      : ""
    : rawApiBase.replace(/\/$/, "");

export async function sendChatMessage(question, conversationId) {
  const response = await fetch(`${API_BASE_URL}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
    }),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || `Request failed with status ${response.status}.`
    );
  }

  return data;
}

export async function resetChatSession(conversationId) {
  const response = await fetch(
    `${API_BASE_URL}/api/chat/${encodeURIComponent(conversationId)}`,
    {
      method: "DELETE",
    }
  );
  if (!response.ok) {
    throw new Error("Could not reset the conversation.");
  }
  return response.json();
}

export async function checkBackendHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`);
  if (!response.ok) {
    throw new Error("Backend is not reachable.");
  }
  return response.json();
}
