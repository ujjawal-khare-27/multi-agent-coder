"""Message types for agent communication."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
import uuid


class MessageRole(Enum):
    """Role of the message sender."""

    SYSTEM = "system"
    AGENT = "agent"
    HUMAN = "human"
    ORCHESTRATOR = "orchestrator"


class MessageType(Enum):
    """Type of message content."""

    PROPOSAL = "proposal"
    CRITIQUE = "critique"
    REFINEMENT = "refinement"
    QUESTION = "question"
    ANSWER = "answer"
    DECISION = "decision"
    APPROVAL = "approval"
    REJECTION = "rejection"


@dataclass
class Message:
    """A single message in the conversation."""

    role: MessageRole
    message_type: MessageType
    content: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    parent_id: str | None = None


@dataclass
class Conversation:
    """Collection of messages forming a conversation."""

    messages: list[Message] = field(default_factory=list)

    def add(self, message: Message) -> None:
        """Add a message to the conversation."""
        self.messages.append(message)

    def get_context_window(self, max_messages: int = 20) -> list[Message]:
        """Get recent messages for context."""
        return self.messages[-max_messages:]

    def get_by_type(self, msg_type: MessageType) -> list[Message]:
        """Get all messages of a specific type."""
        return [m for m in self.messages if m.message_type == msg_type]

    def get_by_role(self, role: MessageRole) -> list[Message]:
        """Get all messages from a specific role."""
        return [m for m in self.messages if m.role == role]

    def get_latest(self, msg_type: MessageType | None = None) -> Message | None:
        """Get the most recent message, optionally filtered by type."""
        for msg in reversed(self.messages):
            if msg_type is None or msg.message_type == msg_type:
                return msg
        return None
