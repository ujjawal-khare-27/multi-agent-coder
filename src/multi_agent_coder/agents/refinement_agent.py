"""Refinement Agent implementation using OpenAI GPT-4."""

from typing import AsyncIterator

from openai import AsyncOpenAI

from .base import BaseAgent, AgentConfig, AgentAPIError
from ..core.message import Message, Conversation, MessageRole, MessageType
from ..core.context import SessionContext
from ..utils.retry import with_retry, RetryConfig


class RefinementAgent(BaseAgent):
    """OpenAI-based agent for refining and challenging proposals."""

    def __init__(self, config: AgentConfig, api_key: str):
        super().__init__(config)
        self.api_key = api_key

    async def initialize(self) -> None:
        """Initialize the OpenAI client."""
        self._client = AsyncOpenAI(api_key=self.api_key)

    @with_retry(RetryConfig(max_attempts=3))
    async def generate(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> Message:
        """Generate a refinement response using GPT-4."""
        if not self._client:
            await self.initialize()

        messages = self._build_messages(conversation, context, instruction)

        try:
            response = await self._client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
            )

            content = response.choices[0].message.content or ""

            return Message(
                role=MessageRole.AGENT,
                message_type=MessageType.REFINEMENT,
                content=content,
                agent_name=self.name,
                metadata={
                    "model": self.config.model,
                    "usage": {
                        "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                        "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    },
                },
            )
        except Exception as e:
            raise AgentAPIError(f"OpenAI API error: {e}", retryable=True) from e

    async def stream(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> AsyncIterator[str]:
        """Stream response tokens."""
        if not self._client:
            await self.initialize()

        messages = self._build_messages(conversation, context, instruction)

        stream = await self._client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            stream=True,
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def _build_messages(
        self,
        conversation: Conversation,
        context: SessionContext,
        instruction: str,
    ) -> list[dict[str, str]]:
        """Build message list for API call."""
        system_prompt = f"""You are a senior software engineer and code reviewer.
Your role is to critically analyze proposals and improve them.

Focus on:
- Identifying potential issues and edge cases
- Suggesting improvements and alternatives
- Challenging assumptions constructively
- Ensuring robustness and maintainability

Current Phase: {context.phase.value}
Iteration: {context.iteration_count}/{context.max_iterations}

Be constructive but thorough. Point out both strengths and areas for improvement.
"""

        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]

        # Add conversation history
        for msg in conversation.get_context_window():
            role = "assistant" if msg.role == MessageRole.AGENT else "user"
            messages.append({"role": role, "content": msg.content})

        # Add current instruction
        messages.append({"role": "user", "content": instruction})

        return messages
