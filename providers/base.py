"""
Base Provider — Abstract interface all LLM providers must implement.

WHY:
    The agent loop calls `provider.generate(messages, tools)` without
    knowing if it's talking to Gemini, OpenAI, or a local Ollama model.
    This interface makes providers swappable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from langchain_core.messages import BaseMessage

from core.state import ProposedToolCall, TokenUsage


@dataclass
class LLMResponse:
    """What we get back from any LLM API call.

    Fields:
        text:       The model's text response (may be empty if only tool calls)
        tool_calls: Tools the model wants to execute
        usage:      Token counts for this call
    """

    text: str = ""
    tool_calls: list[ProposedToolCall] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)


class LLMProvider(ABC):
    """Abstract LLM provider — implement this to add a new LLM.

    Concrete implementations:
    - GeminiProvider  → Google Gemini (free tier)
    - OpenAIProvider  → OpenAI + compatible APIs
    - AnthropicProvider → Claude (optional)
    """

    @abstractmethod
    async def generate(
        self,
        messages: list[BaseMessage],
        tools: list[dict[str, Any]] | None = None,
        system_prompt: str = "",
    ) -> LLMResponse:
        """Generate a response from the LLM.

        Args:
            messages:      Conversation history
            tools:         Available tool definitions (JSON schema format)
            system_prompt: System instruction

        Returns:
            LLMResponse with text, tool calls, and usage.
        """
        ...
