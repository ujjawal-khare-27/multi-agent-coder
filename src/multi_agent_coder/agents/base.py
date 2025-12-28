"""Abstract base class for agents."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator

from ..core.message import Message, Conversation
from ..core.context import SessionContext


@dataclass
class AgentConfig:
    """Configuration for an agent."""

    name: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 4096
    system_prompt: str | None = None


class BaseAgent(ABC):
    """Abstract base class for all agents."""

    def __init__(self, config: AgentConfig):
        self.config = config
        self._client: Any = None

    @property
    def name(self) -> str:
        """Get the agent name."""
        return self.config.name

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the agent's API client."""
        pass

    @abstractmethod
    async def generate(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> Message:
        """Generate a response based on conversation and context."""
        pass

    @abstractmethod
    async def stream(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> AsyncIterator[str]:
        """Stream response tokens for real-time display."""
        pass

    async def cleanup(self) -> None:
        """Cleanup resources when agent is done."""
        pass


class AgentError(Exception):
    """Base exception for agent errors."""

    pass


class AgentAPIError(AgentError):
    """Error communicating with agent API."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable
