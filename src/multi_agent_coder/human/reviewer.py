"""Human review interface."""

from dataclasses import dataclass, field

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from ..core.message import Conversation, Message, MessageRole, MessageType
from ..core.context import SessionContext
from ..orchestrator.actions import SuggestedAction


@dataclass
class ReviewResult:
    """Result of a human review."""

    approved: bool
    message: Message
    constraints: list[str] = field(default_factory=list)
    should_abort: bool = False


class HumanReviewer:
    """Interactive human review interface."""

    def __init__(self, console: Console):
        self.console = console

    async def review(
        self,
        conversation: Conversation,
        context: SessionContext,
    ) -> ReviewResult:
        """Conduct interactive human review."""
        # Display the latest proposal
        latest_proposal = self._get_latest_proposal(conversation)
        if latest_proposal:
            self._display_proposal(latest_proposal)

        # Show review options
        self.console.print("\n[bold]Review Options:[/bold]")
        self.console.print("  [green]a[/green] - Approve and continue")
        self.console.print("  [yellow]r[/yellow] - Request refinement with feedback")
        self.console.print("  [blue]q[/blue] - Ask clarifying question")
        self.console.print("  [cyan]c[/cyan] - Add constraint")
        self.console.print("  [red]x[/red] - Abort session")

        choice = Prompt.ask(
            "\nYour choice",
            choices=["a", "r", "q", "c", "x"],
            default="r",
        )

        if choice == "a":
            return ReviewResult(
                approved=True,
                message=Message(
                    role=MessageRole.HUMAN,
                    message_type=MessageType.APPROVAL,
                    content="Approved",
                ),
            )

        elif choice == "r":
            feedback = self._get_multiline_input("Enter your feedback and critique:")
            return ReviewResult(
                approved=False,
                message=Message(
                    role=MessageRole.HUMAN,
                    message_type=MessageType.CRITIQUE,
                    content=feedback,
                ),
            )

        elif choice == "q":
            question = Prompt.ask("Enter your question")
            return ReviewResult(
                approved=False,
                message=Message(
                    role=MessageRole.HUMAN,
                    message_type=MessageType.QUESTION,
                    content=question,
                ),
            )

        elif choice == "c":
            constraint = Prompt.ask("Enter the constraint")
            context.add_constraint(constraint)
            return ReviewResult(
                approved=False,
                message=Message(
                    role=MessageRole.HUMAN,
                    message_type=MessageType.CRITIQUE,
                    content=f"Added constraint: {constraint}",
                ),
                constraints=[constraint],
            )

        else:  # x - abort
            return ReviewResult(
                approved=False,
                message=Message(
                    role=MessageRole.HUMAN,
                    message_type=MessageType.REJECTION,
                    content="Session aborted by user",
                ),
                should_abort=True,
            )

    async def confirm_action(self, action: SuggestedAction) -> bool:
        """Confirm a suggested action with the user."""
        self.console.print(
            Panel(
                f"[bold]Suggested Action:[/bold] {action.action_type.value}\n"
                f"[dim]Reason:[/dim] {action.reason}\n"
                f"[dim]Confidence:[/dim] {action.confidence:.0%}",
                title="Orchestrator Suggestion",
                border_style="blue",
            )
        )
        return Confirm.ask("Proceed with this action?", default=True)

    async def get_alternative_action(self) -> str:
        """Get alternative action from user."""
        self.console.print("\n[bold]Alternative Actions:[/bold]")
        self.console.print("  [cyan]skip[/cyan] - Skip this action")
        self.console.print("  [yellow]modify[/yellow] - Provide different feedback")
        self.console.print("  [red]abort[/red] - Abort session")

        return Prompt.ask(
            "Choose alternative",
            choices=["skip", "modify", "abort"],
            default="skip",
        )

    def _display_proposal(self, message: Message) -> None:
        """Display a proposal with formatting."""
        self.console.print()
        self.console.print(
            Panel(
                Markdown(message.content),
                title=f"[bold]{message.agent_name or 'Agent'} Proposal[/bold]",
                border_style="green",
            )
        )

    def _get_latest_proposal(self, conversation: Conversation) -> Message | None:
        """Get the most recent proposal message."""
        for msg in reversed(conversation.messages):
            if msg.message_type in (MessageType.PROPOSAL, MessageType.REFINEMENT):
                return msg
        return None

    def _get_multiline_input(self, prompt: str) -> str:
        """Get multiline input from user."""
        self.console.print(f"\n[bold]{prompt}[/bold]")
        self.console.print("[dim](Enter empty line to finish)[/dim]")

        lines: list[str] = []
        while True:
            try:
                line = input()
                if not line:
                    break
                lines.append(line)
            except EOFError:
                break

        return "\n".join(lines)

    def display_status(
        self,
        context: SessionContext,
        state_name: str,
    ) -> None:
        """Display current status."""
        self.console.print(
            Panel(
                f"[bold]Phase:[/bold] {context.phase.value}\n"
                f"[bold]State:[/bold] {state_name}\n"
                f"[bold]Iteration:[/bold] {context.iteration_count}/{context.max_iterations}",
                title="Session Status",
                border_style="cyan",
            )
        )
