"""Action types and decision logic."""

from dataclasses import dataclass, field
from enum import Enum

from .state_machine import WorkflowState
from ..core.message import Conversation
from ..core.context import SessionContext


class ActionType(Enum):
    """Types of actions the orchestrator can take."""

    INVOKE_PROBLEM_AGENT = "invoke_problem_agent"
    INVOKE_REFINEMENT_AGENT = "invoke_refinement_agent"
    REQUEST_HUMAN_REVIEW = "request_human_review"
    SWITCH_TO_CODE_PHASE = "switch_to_code_phase"
    FINALIZE_APPROACH = "finalize_approach"
    FINALIZE_CODE = "finalize_code"
    SAVE_SESSION = "save_session"
    ABORT = "abort"


@dataclass
class SuggestedAction:
    """A suggested action with metadata."""

    action_type: ActionType
    reason: str
    confidence: float  # 0.0 - 1.0
    requires_confirmation: bool = True
    parameters: dict = field(default_factory=dict)


class ActionDecider:
    """Decides next action based on current state and conversation."""

    def suggest_next_action(
        self,
        state: WorkflowState,
        context: SessionContext,
        conversation: Conversation,
    ) -> SuggestedAction:
        """Suggest the next action based on current state."""
        # Map states to actions
        action_map: dict[WorkflowState, SuggestedAction] = {
            WorkflowState.AWAITING_PROBLEM_PROPOSAL: SuggestedAction(
                action_type=ActionType.INVOKE_PROBLEM_AGENT,
                reason="Need initial approach proposal from Problem Agent",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.AWAITING_HUMAN_REVIEW: SuggestedAction(
                action_type=ActionType.REQUEST_HUMAN_REVIEW,
                reason="Proposal ready for human review",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.AWAITING_REFINEMENT: SuggestedAction(
                action_type=ActionType.INVOKE_REFINEMENT_AGENT,
                reason="Human requested refinement - invoking Refinement Agent",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.APPROACH_FINALIZED: SuggestedAction(
                action_type=ActionType.SWITCH_TO_CODE_PHASE,
                reason="Approach finalized - ready to switch to code phase",
                confidence=0.9,
                requires_confirmation=True,
            ),
            WorkflowState.AWAITING_CODE_PROPOSAL: SuggestedAction(
                action_type=ActionType.INVOKE_PROBLEM_AGENT,
                reason="Need code implementation from Problem Agent",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.AWAITING_CODE_REVIEW: SuggestedAction(
                action_type=ActionType.REQUEST_HUMAN_REVIEW,
                reason="Code ready for human review",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.AWAITING_CODE_REFINEMENT: SuggestedAction(
                action_type=ActionType.INVOKE_REFINEMENT_AGENT,
                reason="Human requested code refinement",
                confidence=1.0,
                requires_confirmation=False,
            ),
            WorkflowState.CODE_FINALIZED: SuggestedAction(
                action_type=ActionType.FINALIZE_CODE,
                reason="Code approved - finalizing session",
                confidence=1.0,
                requires_confirmation=True,
            ),
        }

        # Check for max iterations
        if context.is_max_iterations_reached():
            return SuggestedAction(
                action_type=ActionType.ABORT,
                reason=f"Maximum iterations ({context.max_iterations}) reached",
                confidence=1.0,
                requires_confirmation=True,
            )

        return action_map.get(
            state,
            SuggestedAction(
                action_type=ActionType.ABORT,
                reason=f"Unknown or terminal state: {state.name}",
                confidence=0.5,
                requires_confirmation=True,
            ),
        )
