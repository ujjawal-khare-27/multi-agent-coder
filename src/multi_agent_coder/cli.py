"""CLI interface using Typer."""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional
import uuid

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from .config import load_settings
from .core.context import SessionContext, ProblemStatement
from .agents.registry import create_agents
from .orchestrator.orchestrator import Orchestrator
from .human.reviewer import HumanReviewer
from .persistence.session import SessionManager
from .utils.repo import load_repo_context

app = typer.Typer(
    name="mac",
    help="Multi-Agent Coder - AI-powered iterative code development with human-in-the-loop",
    add_completion=True,
)
console = Console()


def _load_problem(problem: str) -> str:
    """Load problem from string or file."""
    path = Path(problem)
    if path.exists() and path.is_file():
        return path.read_text()
    return problem


def _extract_title(text: str) -> str:
    """Extract title from problem text."""
    lines = text.strip().split("\n")
    first_line = lines[0] if lines else "Untitled Problem"
    # Remove markdown headers
    if first_line.startswith("#"):
        first_line = first_line.lstrip("#").strip()
    return first_line[:100]


def _generate_session_id() -> str:
    """Generate a unique session ID."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_uuid = str(uuid.uuid4())[:8]
    return f"session_{timestamp}_{short_uuid}"


@app.command()
def new(
    problem: str = typer.Argument(
        ...,
        help="Problem statement or path to file containing the problem",
    ),
    repo: Optional[Path] = typer.Option(
        None,
        "--repo",
        "-r",
        help="Path to repository for context",
    ),
    max_iterations: int = typer.Option(
        10,
        "--max-iterations",
        "-m",
        help="Maximum iteration count",
    ),
    session_name: Optional[str] = typer.Option(
        None,
        "--name",
        "-n",
        help="Session name (auto-generated if not provided)",
    ),
) -> None:
    """Start a new multi-agent coding session."""
    try:
        settings = load_settings()

        # Validate API keys
        if not settings.anthropic.api_key:
            console.print("[red]Error: ANTHROPIC_API_KEY not set[/red]")
            console.print("Please set it in your .env file or environment")
            raise typer.Exit(1)

        if not settings.openai.api_key:
            console.print("[red]Error: OPENAI_API_KEY not set[/red]")
            console.print("Please set it in your .env file or environment")
            raise typer.Exit(1)

        # Parse problem
        problem_text = _load_problem(problem)

        # Load repo context if provided
        repo_context = None
        if repo:
            try:
                console.print(f"[dim]Loading repository context from {repo}...[/dim]")
                repo_context = load_repo_context(repo)
                console.print(
                    f"[dim]Loaded {len(repo_context.relevant_files)} files[/dim]"
                )
            except Exception as e:
                console.print(f"[yellow]Warning: Could not load repo: {e}[/yellow]")

        # Create context
        context = SessionContext(
            session_id=session_name or _generate_session_id(),
            problem=ProblemStatement(
                title=_extract_title(problem_text),
                description=problem_text,
            ),
            repo=repo_context,
            max_iterations=max_iterations,
        )

        # Create agents
        problem_agent, refinement_agent = create_agents(settings)

        # Create session manager
        session_manager = SessionManager(settings.session)

        # Create orchestrator
        orchestrator = Orchestrator(
            context=context,
            problem_agent=problem_agent,
            refinement_agent=refinement_agent,
            human_reviewer=HumanReviewer(console),
            session_manager=session_manager,
            console=console,
        )

        # Display welcome
        console.print(
            Panel(
                f"[bold]New Session: {context.session_id}[/bold]\n\n"
                f"[cyan]Problem:[/cyan] {context.problem.title}\n"
                f"[cyan]Max Iterations:[/cyan] {max_iterations}\n"
                f"[cyan]Repository:[/cyan] {repo or 'None'}",
                title="Multi-Agent Coder",
                border_style="green",
            )
        )

        # Run orchestrator
        asyncio.run(orchestrator.run())

    except KeyboardInterrupt:
        console.print("\n[yellow]Session interrupted. Progress saved.[/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def resume(
    session_id: str = typer.Argument(..., help="Session ID to resume"),
    sessions_dir: Optional[Path] = typer.Option(
        None,
        "--dir",
        "-d",
        help="Sessions directory (uses default if not specified)",
    ),
) -> None:
    """Resume an existing session."""
    try:
        settings = load_settings()

        if sessions_dir:
            settings.session.storage_path = sessions_dir

        session_manager = SessionManager(settings.session)

        # Load session
        console.print(f"[dim]Loading session {session_id}...[/dim]")
        context, conversation = asyncio.run(session_manager.load(session_id))

        # Recreate agents
        problem_agent, refinement_agent = create_agents(settings)

        # Create orchestrator with loaded state
        orchestrator = Orchestrator(
            context=context,
            problem_agent=problem_agent,
            refinement_agent=refinement_agent,
            human_reviewer=HumanReviewer(console),
            session_manager=session_manager,
            console=console,
        )
        orchestrator.conversation = conversation

        console.print(
            Panel(
                f"[bold]Resumed Session: {context.session_id}[/bold]\n\n"
                f"[cyan]Problem:[/cyan] {context.problem.title}\n"
                f"[cyan]Phase:[/cyan] {context.phase.value}\n"
                f"[cyan]Iteration:[/cyan] {context.iteration_count}/{context.max_iterations}",
                title="Multi-Agent Coder",
                border_style="yellow",
            )
        )

        asyncio.run(orchestrator.run())

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command("list")
def list_sessions(
    sessions_dir: Optional[Path] = typer.Option(
        None,
        "--dir",
        "-d",
        help="Sessions directory",
    ),
) -> None:
    """List available sessions."""
    settings = load_settings()

    if sessions_dir:
        settings.session.storage_path = sessions_dir

    manager = SessionManager(settings.session)
    sessions = manager.list_sessions()

    if not sessions:
        console.print("[yellow]No sessions found.[/yellow]")
        console.print(f"[dim]Sessions directory: {settings.session.storage_path}[/dim]")
        return

    table = Table(title="Available Sessions")
    table.add_column("Session ID", style="cyan")
    table.add_column("Problem", style="green", max_width=40)
    table.add_column("Phase", style="yellow")
    table.add_column("Iterations", style="magenta")
    table.add_column("Last Updated", style="dim")

    for session in sessions:
        problem_title = session["problem"]
        if len(problem_title) > 37:
            problem_title = problem_title[:37] + "..."

        table.add_row(
            session["id"],
            problem_title,
            session["phase"],
            str(session["iterations"]),
            session["updated"][:19] if session["updated"] != "Unknown" else "Unknown",
        )

    console.print(table)


@app.command()
def config() -> None:
    """Show current configuration."""
    settings = load_settings()

    tree = Tree("[bold]Configuration[/bold]")

    anthropic = tree.add("[cyan]Anthropic (Problem Agent)[/cyan]")
    anthropic.add(f"Model: {settings.anthropic.model}")
    anthropic.add(f"Temperature: {settings.anthropic.temperature}")
    api_key_display = (
        "***" + settings.anthropic.api_key[-4:]
        if settings.anthropic.api_key
        else "[red]Not set[/red]"
    )
    anthropic.add(f"API Key: {api_key_display}")

    openai = tree.add("[magenta]OpenAI (Refinement Agent)[/magenta]")
    openai.add(f"Model: {settings.openai.model}")
    openai.add(f"Temperature: {settings.openai.temperature}")
    api_key_display = (
        "***" + settings.openai.api_key[-4:]
        if settings.openai.api_key
        else "[red]Not set[/red]"
    )
    openai.add(f"API Key: {api_key_display}")

    session = tree.add("[green]Session[/green]")
    session.add(f"Storage Path: {settings.session.storage_path}")
    session.add(f"Auto Save: {settings.session.auto_save}")

    general = tree.add("[blue]General[/blue]")
    general.add(f"Max Iterations: {settings.max_iterations}")
    general.add(f"Log Level: {settings.log_level}")

    console.print(tree)


@app.command()
def delete(
    session_id: str = typer.Argument(..., help="Session ID to delete"),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Delete without confirmation",
    ),
) -> None:
    """Delete a session."""
    settings = load_settings()
    manager = SessionManager(settings.session)

    if not force:
        confirm = typer.confirm(f"Delete session '{session_id}'?")
        if not confirm:
            console.print("[yellow]Cancelled[/yellow]")
            return

    deleted = asyncio.run(manager.delete(session_id))

    if deleted:
        console.print(f"[green]Session '{session_id}' deleted[/green]")
    else:
        console.print(f"[red]Session '{session_id}' not found[/red]")


if __name__ == "__main__":
    app()
