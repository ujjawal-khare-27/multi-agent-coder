"""Data models for persistence."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SessionData:
    """Data model for session persistence."""

    context: dict[str, Any]
    messages: list[dict[str, Any]]
    saved_at: str
    version: str = "1.0"
    metadata: dict[str, Any] = field(default_factory=dict)
