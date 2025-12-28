"""Workflow state machine."""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable

from ..core.exceptions import InvalidStateError


class WorkflowState(Enum):
    """States in the workflow."""

    # Initial
    INITIAL = auto()

    # Approach Phase States
    AWAITING_PROBLEM_PROPOSAL = auto()
    AWAITING_HUMAN_REVIEW = auto()
    AWAITING_REFINEMENT = auto()
    APPROACH_FINALIZED = auto()

    # Code Phase States
    AWAITING_CODE_PROPOSAL = auto()
    AWAITING_CODE_REVIEW = auto()
    AWAITING_CODE_REFINEMENT = auto()
    CODE_FINALIZED = auto()

    # Terminal States
    COMPLETED = auto()
    ABORTED = auto()


class WorkflowEvent(Enum):
    """Events that trigger state transitions."""

    START = auto()
    PROPOSAL_READY = auto()
    HUMAN_APPROVED = auto()
    HUMAN_REJECTED = auto()
    HUMAN_REQUESTED_REFINEMENT = auto()
    REFINEMENT_READY = auto()
    APPROACH_ACCEPTED = auto()
    SWITCH_TO_CODE = auto()
    CODE_ACCEPTED = auto()
    MAX_ITERATIONS_REACHED = auto()
    USER_ABORT = auto()


@dataclass
class Transition:
    """A state transition definition."""

    from_state: WorkflowState
    event: WorkflowEvent
    to_state: WorkflowState
    guard: Callable[[], bool] | None = None
    action: Callable[[], None] | None = None


class WorkflowStateMachine:
    """Finite State Machine for workflow control."""

    TRANSITIONS: list[Transition] = [
        # Initial
        Transition(
            WorkflowState.INITIAL,
            WorkflowEvent.START,
            WorkflowState.AWAITING_PROBLEM_PROPOSAL,
        ),
        # Approach Phase
        Transition(
            WorkflowState.AWAITING_PROBLEM_PROPOSAL,
            WorkflowEvent.PROPOSAL_READY,
            WorkflowState.AWAITING_HUMAN_REVIEW,
        ),
        Transition(
            WorkflowState.AWAITING_HUMAN_REVIEW,
            WorkflowEvent.HUMAN_APPROVED,
            WorkflowState.APPROACH_FINALIZED,
        ),
        Transition(
            WorkflowState.AWAITING_HUMAN_REVIEW,
            WorkflowEvent.HUMAN_REQUESTED_REFINEMENT,
            WorkflowState.AWAITING_REFINEMENT,
        ),
        Transition(
            WorkflowState.AWAITING_REFINEMENT,
            WorkflowEvent.REFINEMENT_READY,
            WorkflowState.AWAITING_HUMAN_REVIEW,
        ),
        Transition(
            WorkflowState.APPROACH_FINALIZED,
            WorkflowEvent.SWITCH_TO_CODE,
            WorkflowState.AWAITING_CODE_PROPOSAL,
        ),
        # Code Phase
        Transition(
            WorkflowState.AWAITING_CODE_PROPOSAL,
            WorkflowEvent.PROPOSAL_READY,
            WorkflowState.AWAITING_CODE_REVIEW,
        ),
        Transition(
            WorkflowState.AWAITING_CODE_REVIEW,
            WorkflowEvent.HUMAN_APPROVED,
            WorkflowState.CODE_FINALIZED,
        ),
        Transition(
            WorkflowState.AWAITING_CODE_REVIEW,
            WorkflowEvent.HUMAN_REQUESTED_REFINEMENT,
            WorkflowState.AWAITING_CODE_REFINEMENT,
        ),
        Transition(
            WorkflowState.AWAITING_CODE_REFINEMENT,
            WorkflowEvent.REFINEMENT_READY,
            WorkflowState.AWAITING_CODE_REVIEW,
        ),
        Transition(
            WorkflowState.CODE_FINALIZED,
            WorkflowEvent.CODE_ACCEPTED,
            WorkflowState.COMPLETED,
        ),
    ]

    def __init__(self) -> None:
        self.state = WorkflowState.INITIAL
        self._history: list[tuple[WorkflowState, WorkflowEvent, WorkflowState]] = []

    @property
    def history(self) -> list[tuple[WorkflowState, WorkflowEvent, WorkflowState]]:
        """Get transition history."""
        return list(self._history)

    def transition(self, event: WorkflowEvent) -> WorkflowState:
        """Attempt state transition based on event."""
        # Handle abort from any state
        if event == WorkflowEvent.USER_ABORT:
            self._history.append((self.state, event, WorkflowState.ABORTED))
            self.state = WorkflowState.ABORTED
            return self.state

        # Handle max iterations from review states
        if event == WorkflowEvent.MAX_ITERATIONS_REACHED:
            if self.state in (
                WorkflowState.AWAITING_HUMAN_REVIEW,
                WorkflowState.AWAITING_CODE_REVIEW,
            ):
                self._history.append((self.state, event, WorkflowState.ABORTED))
                self.state = WorkflowState.ABORTED
                return self.state

        # Find matching transition
        for t in self.TRANSITIONS:
            if t.from_state == self.state and t.event == event:
                if t.guard is None or t.guard():
                    if t.action:
                        t.action()
                    self._history.append((self.state, event, t.to_state))
                    self.state = t.to_state
                    return self.state

        raise InvalidStateError(
            f"No valid transition from {self.state.name} with event {event.name}"
        )

    def can_transition(self, event: WorkflowEvent) -> bool:
        """Check if a transition is valid without performing it."""
        if event == WorkflowEvent.USER_ABORT:
            return True

        return any(
            t.from_state == self.state and t.event == event for t in self.TRANSITIONS
        )

    def is_terminal(self) -> bool:
        """Check if current state is terminal."""
        return self.state in (WorkflowState.COMPLETED, WorkflowState.ABORTED)

    def is_in_approach_phase(self) -> bool:
        """Check if currently in approach phase."""
        return self.state in (
            WorkflowState.AWAITING_PROBLEM_PROPOSAL,
            WorkflowState.AWAITING_HUMAN_REVIEW,
            WorkflowState.AWAITING_REFINEMENT,
            WorkflowState.APPROACH_FINALIZED,
        )

    def is_in_code_phase(self) -> bool:
        """Check if currently in code phase."""
        return self.state in (
            WorkflowState.AWAITING_CODE_PROPOSAL,
            WorkflowState.AWAITING_CODE_REVIEW,
            WorkflowState.AWAITING_CODE_REFINEMENT,
            WorkflowState.CODE_FINALIZED,
        )
