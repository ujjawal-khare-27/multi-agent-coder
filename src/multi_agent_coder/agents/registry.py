"""Agent factory and registry."""

from typing import Tuple

from .base import BaseAgent, AgentConfig
from .problem_agent import ProblemAgent
from .refinement_agent import RefinementAgent
from ..config import Settings


def create_agents(settings: Settings) -> Tuple[BaseAgent, BaseAgent]:
    """Create and return configured agents."""
    problem_agent = ProblemAgent(
        config=AgentConfig(
            name="Problem Agent (Claude)",
            model=settings.anthropic.model,
            temperature=settings.anthropic.temperature,
            max_tokens=settings.anthropic.max_tokens,
        ),
        api_key=settings.anthropic.api_key,
    )

    refinement_agent = RefinementAgent(
        config=AgentConfig(
            name="Refinement Agent (GPT-4)",
            model=settings.openai.model,
            temperature=settings.openai.temperature,
            max_tokens=settings.openai.max_tokens,
        ),
        api_key=settings.openai.api_key,
    )

    return problem_agent, refinement_agent
