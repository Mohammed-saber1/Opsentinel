"""
Anthropic Provider — Claude API support (OPTIONAL).

This is optional! Install with: pip install opsto[anthropic]

Supports:
    - Claude 3.5 Sonnet
    - Claude 3 Opus / Haiku
"""

from __future__ import annotations

import uuid
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_anthropic import ChatAnthropic

from core.state import ProposedToolCall, TokenUsage
from providers.base import LLMProvider, LLMResponse


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider.

    Usage:
        provider = AnthropicProvider(
            model="claude-sonnet-4-20250514",
            api_key="sk-ant-...",
        )
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-20250514",
        api_key: str = "",
    ) -> None:
        self._client = ChatAnthropic(
            model=model,
            api_key=api_key,
            temperature=0,
            max_tokens=8192,
        )

    async def generate(
        self,
        messages: list[BaseMessage],
        tools: list[dict[str, Any]] | None = None,
        system_prompt: str = "",
    ) -> LLMResponse:
        """Call Claude API with messages and tools."""
        model = self._client
        if tools:
            model = model.bind_tools(tools)

        response: AIMessage = await model.ainvoke(messages)

        # Extract text
        text = ""
        if isinstance(response.content, str):
            text = response.content
        elif isinstance(response.content, list):
            for block in response.content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text += block.get("text", "")

        # Extract tool calls
        tool_calls: list[ProposedToolCall] = []
        if response.tool_calls:
            for tc in response.tool_calls:
                tool_calls.append(
                    ProposedToolCall(
                        id=tc.get("id") or str(uuid.uuid4()),
                        name=tc.get("name", ""),
                        arguments=tc.get("args", {}),
                    )
                )

        # Extract usage
        usage = TokenUsage()
        usage_meta = response.response_metadata.get("usage", {})
        if usage_meta:
            usage.input_tokens = usage_meta.get("input_tokens", 0)
            usage.output_tokens = usage_meta.get("output_tokens", 0)

        return LLMResponse(text=text, tool_calls=tool_calls, usage=usage)
