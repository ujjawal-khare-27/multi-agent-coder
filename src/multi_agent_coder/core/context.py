"""Session context and state."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .types import Phase, ApproachStatus, CodeStatus


@dataclass
class ProblemStatement:
    """The problem to be solved."""

    title: str
    description: str
    constraints: list[str] = field(default_factory=list)
    acceptance_criteria: list[str] = field(default_factory=list)
    additional_context: str = ""


@dataclass
class RepoContext:
    """Context from the repository."""

    root_path: Path
    relevant_files: list[Path] = field(default_factory=list)
    file_contents: dict[str, str] = field(default_factory=dict)
    structure_summary: str = ""


@dataclass
class SessionContext:
    """Full context for a session."""

    session_id: str
    problem: ProblemStatement
    repo: RepoContext | None = None
    phase: Phase = Phase.APPROACH
    approach_status: ApproachStatus = ApproachStatus.DRAFTING
    code_status: CodeStatus = CodeStatus.DRAFTING
    iteration_count: int = 0
    max_iterations: int = 10
    current_approach: str | None = None
    current_code: str | None = None
    human_constraints: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def increment_iteration(self) -> None:
        """Increment the iteration counter."""
        self.iteration_count += 1

    def is_max_iterations_reached(self) -> bool:
        """Check if max iterations have been reached."""
        return self.iteration_count >= self.max_iterations

    def add_constraint(self, constraint: str) -> None:
        """Add a human constraint."""
        self.human_constraints.append(constraint)
