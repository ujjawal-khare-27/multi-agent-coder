"""Session persistence management."""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import aiofiles

from ..core.context import (
    SessionContext,
    ProblemStatement,
    RepoContext,
    Phase,
    ApproachStatus,
    CodeStatus,
)
from ..core.message import Conversation, Message, MessageRole, MessageType
from ..core.exceptions import SessionNotFoundError, SessionCorruptedError
from ..config import SessionSettings
from .models import SessionData


class SessionManager:
    """Manages session persistence."""

    def __init__(self, settings: SessionSettings):
        self.storage_path = Path(settings.storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def _session_path(self, session_id: str) -> Path:
        """Get path for session file."""
        return self.storage_path / f"{session_id}.json"

    async def save(
        self,
        context: SessionContext,
        conversation: Conversation,
    ) -> None:
        """Save session to disk."""
        session_data = SessionData(
            context=self._serialize_context(context),
            messages=[self._serialize_message(m) for m in conversation.messages],
            saved_at=datetime.utcnow().isoformat(),
        )

        path = self._session_path(context.session_id)
        async with aiofiles.open(path, "w") as f:
            await f.write(json.dumps(asdict(session_data), indent=2))

    async def load(
        self,
        session_id: str,
    ) -> tuple[SessionContext, Conversation]:
        """Load session from disk."""
        path = self._session_path(session_id)

        if not path.exists():
            raise SessionNotFoundError(f"Session not found: {session_id}")

        try:
            async with aiofiles.open(path, "r") as f:
                data = json.loads(await f.read())

            context = self._deserialize_context(data["context"])
            conversation = Conversation(
                messages=[self._deserialize_message(m) for m in data["messages"]]
            )

            return context, conversation
        except (json.JSONDecodeError, KeyError) as e:
            raise SessionCorruptedError(f"Session corrupted: {session_id}") from e

    def list_sessions(self) -> list[dict[str, Any]]:
        """List all available sessions."""
        sessions: list[dict[str, Any]] = []

        for path in self.storage_path.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                sessions.append(
                    {
                        "id": path.stem,
                        "problem": data["context"]["problem"]["title"],
                        "phase": data["context"]["phase"],
                        "iterations": data["context"]["iteration_count"],
                        "updated": data.get("saved_at", "Unknown"),
                    }
                )
            except (json.JSONDecodeError, KeyError):
                continue

        return sorted(sessions, key=lambda x: x["updated"], reverse=True)

    async def delete(self, session_id: str) -> bool:
        """Delete a session."""
        path = self._session_path(session_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def _serialize_context(self, context: SessionContext) -> dict[str, Any]:
        """Serialize context to dict."""
        return {
            "session_id": context.session_id,
            "problem": {
                "title": context.problem.title,
                "description": context.problem.description,
                "constraints": context.problem.constraints,
                "acceptance_criteria": context.problem.acceptance_criteria,
                "additional_context": context.problem.additional_context,
            },
            "repo": (
                {
                    "root_path": str(context.repo.root_path),
                    "structure_summary": context.repo.structure_summary,
                }
                if context.repo
                else None
            ),
            "phase": context.phase.value,
            "approach_status": context.approach_status.value,
            "code_status": context.code_status.value,
            "iteration_count": context.iteration_count,
            "max_iterations": context.max_iterations,
            "current_approach": context.current_approach,
            "current_code": context.current_code,
            "human_constraints": context.human_constraints,
            "metadata": context.metadata,
        }

    def _deserialize_context(self, data: dict[str, Any]) -> SessionContext:
        """Deserialize context from dict."""
        repo = None
        if data.get("repo"):
            repo = RepoContext(
                root_path=Path(data["repo"]["root_path"]),
                structure_summary=data["repo"].get("structure_summary", ""),
            )

        return SessionContext(
            session_id=data["session_id"],
            problem=ProblemStatement(
                title=data["problem"]["title"],
                description=data["problem"]["description"],
                constraints=data["problem"].get("constraints", []),
                acceptance_criteria=data["problem"].get("acceptance_criteria", []),
                additional_context=data["problem"].get("additional_context", ""),
            ),
            repo=repo,
            phase=Phase(data["phase"]),
            approach_status=ApproachStatus(data["approach_status"]),
            code_status=CodeStatus(data["code_status"]),
            iteration_count=data["iteration_count"],
            max_iterations=data["max_iterations"],
            current_approach=data.get("current_approach"),
            current_code=data.get("current_code"),
            human_constraints=data.get("human_constraints", []),
            metadata=data.get("metadata", {}),
        )

    def _serialize_message(self, message: Message) -> dict[str, Any]:
        """Serialize message to dict."""
        return {
            "id": message.id,
            "role": message.role.value,
            "message_type": message.message_type.value,
            "content": message.content,
            "agent_name": message.agent_name,
            "metadata": message.metadata,
            "timestamp": message.timestamp.isoformat(),
            "parent_id": message.parent_id,
        }

    def _deserialize_message(self, data: dict[str, Any]) -> Message:
        """Deserialize message from dict."""
        return Message(
            id=data["id"],
            role=MessageRole(data["role"]),
            message_type=MessageType(data["message_type"]),
            content=data["content"],
            agent_name=data.get("agent_name"),
            metadata=data.get("metadata", {}),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            parent_id=data.get("parent_id"),
        )
