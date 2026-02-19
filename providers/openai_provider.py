"""
OpenAI Provider — Works with OpenAI API and any compatible endpoint.

Supports:
    - OpenAI (GPT-4o, GPT-4-turbo, GPT-3.5-turbo)
    - Ollama (local models via OpenAI-compatible API)
    - LM Studio (local models)
    - Any OpenAI-compatible server

HOW IT WORKS:
    Uses langchain-openai's ChatOpenAI to make API calls.
    Parses the response into our standard LLMResponse format.
"""

from __future__ import annotations

import uuid
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_openai import ChatOpenAI

from core.state import ProposedToolCall, TokenUsage
from providers.base import LLMProvider, LLMResponse


class OpenAIProvider(LLMProvider):
    """OpenAI and compatible API provider.

    Usage:
        # OpenAI
        provider = OpenAIProvider(model="gpt-4o", api_key="sk-...")

        # Ollama (local)
        provider = OpenAIProvider(
            model="llama3",
            api_key="not-needed",
            api_endpoint="http://localhost:11434/v1"
        )
    """

    def __init__(
        self,
        model: str = "gpt-4o",
        api_key: str = "",
        api_endpoint: str = "https://api.openai.com/v1",
    ) -> None:
        self._client = ChatOpenAI(
            model=model,
            api_key=api_key or "not-needed",
            base_url=api_endpoint,
            temperature=0,
        )

    async def generate(
        self,
        messages: list[BaseMessage],
        tools: list[dict[str, Any]] | None = None,
        system_prompt: str = "",
    ) -> LLMResponse:
        """Send messages to the OpenAI-compatible API.

        Steps:
        1. Bind tool definitions (if any) to the model
        2. Call the API with message history
        3. Parse response into LLMResponse format
        """
        model = self._client
        if tools:
            model = model.bind_tools(tools)

        response: AIMessage = await model.ainvoke(messages)

        # Extract text
        text = ""
        if isinstance(response.content, str):
            text = response.content
        elif isinstance(response.content, list):
            text = " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in response.content
            )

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

        # Extract token usage
        usage = TokenUsage()
        usage_meta = response.response_metadata.get("token_usage", {})
        if usage_meta:
            usage.input_tokens = usage_meta.get("prompt_tokens", 0)
            usage.output_tokens = usage_meta.get("completion_tokens", 0)

        return LLMResponse(text=text, tool_calls=tool_calls, usage=usage)
