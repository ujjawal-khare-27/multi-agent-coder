"""Main orchestrator for coordinating agents and human review."""

from rich.console import Console
from rich.panel import Panel

from .state_machine import WorkflowStateMachine, WorkflowState, WorkflowEvent
from .actions import ActionDecider, ActionType, SuggestedAction
from ..agents.base import BaseAgent
from ..human.reviewer import HumanReviewer
from ..core.message import Conversation, Message, MessageRole, MessageType
from ..core.context import SessionContext, Phase
from ..persistence.session import SessionManager


class Orchestrator:
    """Semi-autonomous orchestrator that manages the workflow."""

    def __init__(
        self,
        context: SessionContext,
        problem_agent: BaseAgent,
        refinement_agent: BaseAgent,
        human_reviewer: HumanReviewer,
        session_manager: SessionManager,
        console: Console,
    ):
        self.context = context
        self.problem_agent = problem_agent
        self.refinement_agent = refinement_agent
        self.human_reviewer = human_reviewer
        self.session_manager = session_manager
        self.console = console

        self.state_machine = WorkflowStateMachine()
        self.action_decider = ActionDecider()
        self.conversation = Conversation()
        self._running = False

    async def run(self) -> None:
        """Main orchestration loop."""
        self._running = True

        # Initialize agents
        await self.problem_agent.initialize()
        await self.refinement_agent.initialize()

        # Start the state machine
        self.state_machine.transition(WorkflowEvent.START)

        while self._running and not self.state_machine.is_terminal():
            # Display current status
            self.human_reviewer.display_status(
                self.context, self.state_machine.state.name
            )

            # Get suggested action
            suggested = self.action_decider.suggest_next_action(
                self.state_machine.state,
                self.context,
                self.conversation,
            )

            # Get confirmation if required
            if suggested.requires_confirmation:
                confirmed = await self.human_reviewer.confirm_action(suggested)
                if not confirmed:
                    alternative = await self.human_reviewer.get_alternative_action()
                    if alternative == "abort":
                        self.state_machine.transition(WorkflowEvent.USER_ABORT)
                        continue
                    elif alternative == "skip":
                        continue

            # Execute the action
            await self._execute_action(suggested)

            # Auto-save after each action
            await self.session_manager.save(self.context, self.conversation)

        self._display_final_summary()

    async def _execute_action(self, action: SuggestedAction) -> None:
        """Execute a suggested action."""
        handlers = {
            ActionType.INVOKE_PROBLEM_AGENT: self._handle_problem_agent,
            ActionType.INVOKE_REFINEMENT_AGENT: self._handle_refinement_agent,
            ActionType.REQUEST_HUMAN_REVIEW: self._handle_human_review,
            ActionType.SWITCH_TO_CODE_PHASE: self._handle_switch_to_code,
            ActionType.FINALIZE_APPROACH: self._handle_finalize_approach,
            ActionType.FINALIZE_CODE: self._handle_finalize_code,
            ActionType.ABORT: self._handle_abort,
        }

        handler = handlers.get(action.action_type)
        if handler:
            await handler(action)
        else:
            self.console.print(f"[red]Unknown action: {action.action_type}[/red]")

    async def _handle_problem_agent(self, action: SuggestedAction) -> None:
        """Invoke the Problem Agent (Claude)."""
        instruction = self._build_problem_agent_instruction()

        self.console.print("\n[cyan]Problem Agent (Claude) is thinking...[/cyan]")

        message = await self.problem_agent.generate(
            self.conversation,
            self.context,
            instruction,
        )

        self.conversation.add(message)
        self.state_machine.transition(WorkflowEvent.PROPOSAL_READY)

    async def _handle_refinement_agent(self, action: SuggestedAction) -> None:
        """Invoke the Refinement Agent (GPT-4)."""
        instruction = self._build_refinement_instruction()

        self.console.print("\n[magenta]Refinement Agent (GPT-4) is analyzing...[/magenta]")

        message = await self.refinement_agent.generate(
            self.conversation,
            self.context,
            instruction,
        )

        self.conversation.add(message)
        self.state_machine.transition(WorkflowEvent.REFINEMENT_READY)

    async def _handle_human_review(self, action: SuggestedAction) -> None:
        """Request human review."""
        review_result = await self.human_reviewer.review(
            self.conversation,
            self.context,
        )

        self.conversation.add(review_result.message)

        if review_result.should_abort:
            self.state_machine.transition(WorkflowEvent.USER_ABORT)
        elif review_result.approved:
            self.state_machine.transition(WorkflowEvent.HUMAN_APPROVED)
        else:
            self.state_machine.transition(WorkflowEvent.HUMAN_REQUESTED_REFINEMENT)

        self.context.increment_iteration()

    async def _handle_switch_to_code(self, action: SuggestedAction) -> None:
        """Switch from approach phase to code phase."""
        self.context.phase = Phase.CODE
        self.context.current_approach = self._extract_final_approach()
        self.state_machine.transition(WorkflowEvent.SWITCH_TO_CODE)
        self.console.print("\n[green]Switching to Code Phase...[/green]")

    async def _handle_finalize_approach(self, action: SuggestedAction) -> None:
        """Finalize the approach."""
        self.context.current_approach = self._extract_final_approach()
        self.console.print("\n[green]Approach finalized![/green]")

    async def _handle_finalize_code(self, action: SuggestedAction) -> None:
        """Finalize the code and complete the session."""
        self.context.current_code = self._extract_final_code()
        self.state_machine.transition(WorkflowEvent.CODE_ACCEPTED)
        self.console.print("\n[green]Code finalized![/green]")

    async def _handle_abort(self, action: SuggestedAction) -> None:
        """Abort the session."""
        self.state_machine.transition(WorkflowEvent.USER_ABORT)
        self._running = False

    def _build_problem_agent_instruction(self) -> str:
        """Build instruction for the Problem Agent based on current phase."""
        if self.context.phase == Phase.APPROACH:
            return f"""
Analyze the following problem and propose a detailed approach:

**Problem:** {self.context.problem.title}

**Description:**
{self.context.problem.description}

**Constraints:**
{chr(10).join(f'- {c}' for c in self.context.problem.constraints) if self.context.problem.constraints else 'None specified'}

**Human-Added Constraints:**
{chr(10).join(f'- {c}' for c in self.context.human_constraints) if self.context.human_constraints else 'None'}

Please provide:
1. **Problem Analysis**: Understand and restate the core problem
2. **Proposed Approach**: Detailed solution approach with rationale
3. **Key Design Decisions**: Important choices and why
4. **Potential Challenges**: Risks and how to mitigate them
5. **Success Criteria**: How to verify the solution works
"""
        else:
            return f"""
Based on the approved approach, implement the solution:

**Approved Approach:**
{self.context.current_approach or 'See previous conversation'}

**Human Constraints:**
{chr(10).join(f'- {c}' for c in self.context.human_constraints) if self.context.human_constraints else 'None'}

Please provide:
1. **Complete Code**: Production-ready implementation
2. **Code Structure**: Clear organization
3. **Error Handling**: Robust error management
4. **Documentation**: Inline comments and docstrings
5. **Test Suggestions**: How to verify correctness
"""

    def _build_refinement_instruction(self) -> str:
        """Build instruction for the Refinement Agent."""
        last_proposal = self.conversation.get_latest(MessageType.PROPOSAL)
        last_refinement = self.conversation.get_latest(MessageType.REFINEMENT)
        latest = last_refinement or last_proposal

        human_feedback = None
        for msg in reversed(self.conversation.messages):
            if msg.role == MessageRole.HUMAN:
                human_feedback = msg
                break

        return f"""
Review and refine the following proposal:

**Current Proposal:**
{latest.content if latest else 'No proposal found'}

**Human Feedback:**
{human_feedback.content if human_feedback else 'No specific feedback'}

Please:
1. **Challenge Assumptions**: Question any weak points
2. **Identify Edge Cases**: What could go wrong?
3. **Suggest Improvements**: How to make it better
4. **Consider Alternatives**: Are there other approaches?
5. **Address Feedback**: Respond to human's concerns

Provide a refined proposal that incorporates improvements.
"""

    def _extract_final_approach(self) -> str:
        """Extract the final approved approach."""
        for msg in reversed(self.conversation.messages):
            if msg.message_type in (MessageType.PROPOSAL, MessageType.REFINEMENT):
                if msg.role == MessageRole.AGENT:
                    return msg.content
        return ""

    def _extract_final_code(self) -> str:
        """Extract the final approved code."""
        return self._extract_final_approach()  # Same logic for code phase

    def _display_final_summary(self) -> None:
        """Display final session summary."""
        state = self.state_machine.state

        if state == WorkflowState.COMPLETED:
            self.console.print(
                Panel(
                    f"[bold green]Session Completed Successfully![/bold green]\n\n"
                    f"Session ID: {self.context.session_id}\n"
                    f"Total Iterations: {self.context.iteration_count}\n"
                    f"Final Phase: {self.context.phase.value}",
                    title="Session Complete",
                    border_style="green",
                )
            )
        elif state == WorkflowState.ABORTED:
            self.console.print(
                Panel(
                    f"[bold yellow]Session Aborted[/bold yellow]\n\n"
                    f"Session ID: {self.context.session_id}\n"
                    f"Iterations Completed: {self.context.iteration_count}\n"
                    f"Phase: {self.context.phase.value}\n\n"
                    f"Session saved. Use 'mac resume {self.context.session_id}' to continue.",
                    title="Session Aborted",
                    border_style="yellow",
                )
            )
