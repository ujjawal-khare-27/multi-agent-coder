"""Problem Agent implementation using Claude (Anthropic)."""

from typing import AsyncIterator

import anthropic

from .base import BaseAgent, AgentConfig, AgentAPIError
from ..core.message import Message, Conversation, MessageRole, MessageType
from ..core.context import SessionContext, Phase
from ..utils.retry import with_retry, RetryConfig


class ProblemAgent(BaseAgent):
    """Claude-based agent for problem analysis and initial proposals."""

    def __init__(self, config: AgentConfig, api_key: str):
        super().__init__(config)
        self.api_key = api_key

    async def initialize(self) -> None:
        """Initialize the Anthropic client."""
        self._client = anthropic.AsyncAnthropic(api_key=self.api_key)

    @with_retry(
        RetryConfig(
            max_attempts=3,
            retryable_exceptions=(anthropic.APIStatusError,),
        )
    )
    async def generate(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> Message:
        """Generate a response using Claude."""
        if not self._client:
            await self.initialize()

        messages = self._build_messages(conversation, instruction)

        try:
            response = await self._client.messages.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                system=self._build_system_prompt(context),
                messages=messages,
            )

            content = response.content[0].text

            return Message(
                role=MessageRole.AGENT,
                message_type=(
                    MessageType.PROPOSAL
                    if context.phase == Phase.APPROACH
                    else MessageType.PROPOSAL
                ),
                content=content,
                agent_name=self.name,
                metadata={
                    "model": self.config.model,
                    "usage": {
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens,
                    },
                },
            )
        except anthropic.APIStatusError as e:
            raise AgentAPIError(
                f"Anthropic API error: {e.message}",
                retryable=e.status_code in (429, 500, 502, 503, 504),
            ) from e

    async def stream(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> AsyncIterator[str]:
        """Stream response tokens."""
        if not self._client:
            await self.initialize()

        messages = self._build_messages(conversation, instruction)

        async with self._client.messages.stream(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            system=self._build_system_prompt(context),
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield text

    def _build_system_prompt(self, context: SessionContext) -> str:
        """Build system prompt with context."""
        repo_context = ""
        if context.repo:
            repo_context = f"""
Repository Structure:
{context.repo.structure_summary}
"""

        constraints = ""
        if context.problem.constraints:
            constraints = "\nProblem Constraints:\n" + "\n".join(
                f"- {c}" for c in context.problem.constraints
            )

        human_constraints = ""
        if context.human_constraints:
            human_constraints = "\nHuman-Added Constraints:\n" + "\n".join(
                f"- {c}" for c in context.human_constraints
            )

        phase_instruction = ""
        if context.phase == Phase.APPROACH:
            phase_instruction = """
You are analyzing a problem and proposing an approach.
Provide:
1. Clear problem analysis
2. Proposed approach with rationale
3. Key design decisions
4. Potential challenges and mitigations
5. Success criteria
"""
        else:
            phase_instruction = """
You are implementing code based on an approved approach.
Provide:
1. Complete, production-ready code
2. Clear code structure
3. Error handling
4. Documentation comments
5. Test suggestions (if applicable)
"""

        return f"""You are an expert software architect and developer.
{phase_instruction}
{repo_context}
{constraints}
{human_constraints}

Guidelines:
- Be thorough but concise
- Consider edge cases
- Explain trade-offs
- Focus on maintainability and clarity
"""

    def _build_messages(
        self,
        conversation: Conversation,
        instruction: str,
    ) -> list[dict[str, str]]:
        """Build message list for API call."""
        messages: list[dict[str, str]] = []

        # Add conversation history
        for msg in conversation.get_context_window():
            role = "assistant" if msg.role == MessageRole.AGENT else "user"
            messages.append({"role": role, "content": msg.content})

        # Add current instruction
        messages.append({"role": "user", "content": instruction})

        return messages
