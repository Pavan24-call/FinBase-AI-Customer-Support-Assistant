"""Simple in-memory conversation history for handling follow-up questions."""

from typing import Dict, List

# In-memory store: {conversation_id: [{"role": "user"|"assistant", "content": "..."}]}
_conversations: Dict[str, List[Dict[str, str]]] = {}

# Keep only the most recent messages so prompts stay small and focused
MAX_HISTORY_MESSAGES = 8

FOLLOW_UP_STARTERS = (
    "what about",
    "how about",
    "and for",
    "what if",
    "and what",
    "is it",
    "does it",
    "can i",
    "tell me more",
    "that one",
    "those",
)


def get_history(conversation_id: str) -> List[Dict[str, str]]:
    """Return recent messages for a conversation session."""
    if not conversation_id:
        return []
    return list(_conversations.get(conversation_id, []))


def add_turn(conversation_id: str, question: str, answer: str) -> None:
    """Save a user question and assistant answer for a session."""
    if not conversation_id:
        return

    history = _conversations.setdefault(conversation_id, [])
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})

    if len(history) > MAX_HISTORY_MESSAGES:
        _conversations[conversation_id] = history[-MAX_HISTORY_MESSAGES:]


def clear_history(conversation_id: str) -> bool:
    """Delete stored messages for a session. Returns True if it existed."""
    return _conversations.pop(conversation_id, None) is not None


def rewrite_follow_up_query(question: str, history: List[Dict[str, str]]) -> str:
    """Expand short follow-up questions using the previous user question for better retrieval."""
    if not history:
        return question

    lowered = question.strip().lower()
    word_count = len(lowered.split())
    looks_like_follow_up = word_count <= 7 or lowered.startswith(FOLLOW_UP_STARTERS)

    if not looks_like_follow_up:
        return question

    last_user_question = ""
    for message in reversed(history):
        if message["role"] == "user":
            last_user_question = message["content"]
            break

    if not last_user_question:
        return question

    # Keep it simple: combine the previous question topic with the follow-up text
    return f"{last_user_question} {question}"
