"""Custom exception hierarchy."""


class MultiAgentCoderError(Exception):
    """Base exception for all multi-agent-coder errors."""

    pass


class ConfigurationError(MultiAgentCoderError):
    """Configuration-related errors."""

    pass


class AgentError(MultiAgentCoderError):
    """Agent-related errors."""

    pass


class APIError(AgentError):
    """API communication errors."""

    def __init__(
        self, message: str, status_code: int | None = None, retryable: bool = False
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class RateLimitError(APIError):
    """Rate limit exceeded."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message, status_code=429, retryable=True)
        self.retry_after = retry_after


class OrchestrationError(MultiAgentCoderError):
    """Orchestration-related errors."""

    pass


class InvalidStateError(OrchestrationError):
    """Invalid state transition."""

    pass


class SessionError(MultiAgentCoderError):
    """Session persistence errors."""

    pass


class SessionNotFoundError(SessionError):
    """Session not found."""

    pass


class SessionCorruptedError(SessionError):
    """Session data is corrupted."""

    pass
