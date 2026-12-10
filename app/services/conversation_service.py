from typing import Literal
from uuid import uuid4


ConversationChannel = Literal["chat", "voice"]


def create_conversation_session() -> str:

    return uuid4().hex


def get_conversation_id(
    customer_id: str,
    session_id: str,
    channel: ConversationChannel = "chat"
) -> str:

    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError("Customer ID is required.")

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Conversation session ID is required.")

    if channel not in {"chat", "voice"}:
        raise ValueError("Invalid conversation channel.")

    prefix = "customer" if channel == "chat" else "voice"

    return f"{prefix}:{customer_id}:{session_id}"