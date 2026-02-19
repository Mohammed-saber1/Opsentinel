"""
Agent — The multi-turn agent loop (the brain of Opsta).

WHY THIS EXISTS:
    This is the core engine. It orchestrates everything:
    LLM inference → tool approval → tool execution → loop back.

HOW IT WORKS (each turn):
    1. REDUCE CONTEXT  — Clean & trim messages to fit token budget
    2. INFERENCE        — Send messages + tool definitions to the LLM
    3. ROUTE            — If LLM returned text only → done; if tools → continue
    4. APPROVE          — Check each tool against the approval policy
    5. EXECUTE          — Run approved tools, collect results
    6. LOOP             — Add results to history, go back to step 1

USAGE:
    agent = create_agent(config, tools)
    result = await agent.run("List all Python files")
    print(result.messages[-1].content)  # AI's response
"""

from __future__ import annotations

import asyncio
from typing import Any

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from core.approval import ApprovalStateMachine
from core.context import reduce_context
from core.state import (
    AgentConfig,
    AgentLoopResult,
    AgentState,
    ProposedToolCall,
    StopReason,
    ToolApprovalAction,
)
from providers import create_provider
from providers.base import LLMProvider, LLMResponse
from security.secrets import SecretManager
from tools.base import ToolRegistry


class AgentRuntime:
    """The main agent runtime — runs the full multi-turn loop.

    Components wired together:
    - provider:  LLM API connection (Gemini, OpenAI, etc.)
    - tools:     Registry of available tools (read_file, run_command, etc.)
    - secrets:   Redacts credentials before sending to LLM
    - approval:  Decides which tools need user permission

    Usage:
        runtime = AgentRuntime(config, provider, tools)
        result = await runtime.run("Deploy the app")
    """

    def __init__(
        self,
        config: AgentConfig,
        provider: LLMProvider,
        tool_registry: ToolRegistry,
        secret_manager: SecretManager | None = None,
        approval_callback: Any = None,
    ) -> None:
        self.config = config
        self.provider = provider
        self.tools = tool_registry
        self.secrets = secret_manager or SecretManager()
        self.approval = ApprovalStateMachine(config.approval_policy)
        self._approval_callback = approval_callback

    # ── Main Entry Point ───────────────────────────────────────

    async def run(
        self,
        user_message: str,
        history: list[BaseMessage] | None = None,
    ) -> AgentLoopResult:
        """Run the agent for a user message.

        Args:
            user_message: What the user typed.
            history:      Previous messages (for multi-turn conversations).

        Returns:
            AgentLoopResult with all messages, usage, and stop reason.
        """
        # Build initial conversation
        messages: list[BaseMessage] = list(history or [])

        # Add system prompt at the start (if not already there)
        if self.config.system_prompt and not any(
            isinstance(m, SystemMessage) for m in messages
        ):
            messages.insert(0, SystemMessage(content=self.config.system_prompt))

        # Add the user's message
        messages.append(HumanMessage(content=user_message))

        state = AgentState(messages=messages, config=self.config)

        try:
            final = await self._loop(state)
            return AgentLoopResult(
                messages=final.messages,
                stop_reason=final.stop_reason or StopReason.COMPLETED,
                total_usage=final.usage,
                turns_completed=final.turn,
                error=final.error,
            )
        except Exception as e:
            return AgentLoopResult(
                messages=state.messages,
                stop_reason=StopReason.ERROR,
                total_usage=state.usage,
                turns_completed=state.turn,
                error=str(e),
            )

    # ── The Agent Loop ─────────────────────────────────────────

    async def _loop(self, state: AgentState) -> AgentState:
        """The multi-turn agent loop.

        Each iteration = one turn:
            reduce_context → inference → route → approve → execute
        """
        while state.turn < self.config.max_turns:
            state.turn += 1

            # Step 1: Clean up messages, trim to budget
            state.messages = reduce_context(
                messages=state.messages,
                max_tokens=self.config.context_window,
                budget_threshold=self.config.budget_threshold,
            )

            # Step 2: Call the LLM
            state = await self._infer(state)
            if state.stop_reason == StopReason.ERROR:
                break

            # Step 3: Route — text only means we're done
            if not state.pending_tools:
                state.stop_reason = StopReason.COMPLETED
                break

            # Step 4+5: Approve & execute each tool
            state = await self._execute_tools(state)
            if state.stop_reason == StopReason.CANCELLED:
                break

            # Loop back for next turn

        if state.stop_reason is None:
            state.stop_reason = StopReason.MAX_TURNS

        return state

    # ── Step 2: LLM Inference ──────────────────────────────────

    async def _infer(self, state: AgentState) -> AgentState:
        """Call the LLM with current messages and available tools.

        Includes:
        - Secret redaction (LLM never sees real credentials)
        - Retry with exponential backoff on failure
        """
        tool_defs = self.tools.get_definitions()
        safe_messages = self._redact_messages(state.messages)

        last_error = ""
        for attempt in range(self.config.max_retries):
            try:
                response: LLMResponse = await self.provider.generate(
                    messages=safe_messages,
                    tools=tool_defs if tool_defs else None,
                    system_prompt="",
                )

                # Track token usage
                state.usage.add(response.usage)

                # Build AI message
                if response.text or response.tool_calls:
                    ai_msg = AIMessage(content=response.text or "")
                    if response.tool_calls:
                        ai_msg.tool_calls = [
                            {"id": tc.id, "name": tc.name, "args": tc.arguments}
                            for tc in response.tool_calls
                        ]
                    state.messages.append(ai_msg)

                state.pending_tools = response.tool_calls
                return state

            except Exception as e:
                last_error = str(e)
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(2**attempt)  # 1s, 2s, 4s...
                continue

        state.stop_reason = StopReason.ERROR
        state.error = f"LLM failed after {self.config.max_retries} retries: {last_error}"
        return state

    # ── Step 4+5: Approve & Execute Tools ──────────────────────

    async def _execute_tools(self, state: AgentState) -> AgentState:
        """Approve and execute each pending tool call.

        For each tool:
        1. Check approval policy
        2. If ASK → prompt user (via callback)
        3. If APPROVED → execute the tool
        4. If DENIED → send rejection message to LLM
        """
        for tool_call in state.pending_tools:
            action = self.approval.get_action(tool_call)

            # Ask user if needed
            if action == ToolApprovalAction.ASK:
                if self._approval_callback:
                    action = await self._approval_callback(tool_call)
                else:
                    action = ToolApprovalAction.APPROVE

            # Denied → tell the LLM
            if action == ToolApprovalAction.DENY:
                state.messages.append(
                    ToolMessage(
                        content=f"Tool '{tool_call.name}' was denied.",
                        tool_call_id=tool_call.id,
                    )
                )
                continue

            # Approved → run it
            result = await self.tools.execute(tool_call)
            content = self.secrets.restore(result.content)

            state.messages.append(
                ToolMessage(content=content, tool_call_id=tool_call.id)
            )
            state.completed_tool_ids.add(tool_call.id)

        state.pending_tools = []
        return state

    # ── Helpers ─────────────────────────────────────────────────

    def _redact_messages(self, messages: list[BaseMessage]) -> list[BaseMessage]:
        """Replace real secrets with {{PLACEHOLDER}} tokens."""
        redacted: list[BaseMessage] = []
        for msg in messages:
            if isinstance(msg.content, str):
                safe = self.secrets.redact(msg.content)
            else:
                safe = msg.content

            if isinstance(msg, SystemMessage):
                redacted.append(SystemMessage(content=safe))
            elif isinstance(msg, HumanMessage):
                redacted.append(HumanMessage(content=safe))
            elif isinstance(msg, AIMessage):
                redacted.append(msg)
            elif isinstance(msg, ToolMessage):
                redacted.append(
                    ToolMessage(
                        content=safe if isinstance(safe, str) else msg.content,
                        tool_call_id=msg.tool_call_id,
                    )
                )
            else:
                redacted.append(msg)
        return redacted


# ── Factory ────────────────────────────────────────────────────


def create_agent(
    config: AgentConfig,
    tool_registry: ToolRegistry,
    secret_manager: SecretManager | None = None,
    approval_callback: Any = None,
) -> AgentRuntime:
    """Create an agent from configuration.

    Wires together: provider + tools + secrets + approval.

    Example:
        config = AgentConfig(provider="gemini", api_key="...")
        tools = create_default_registry()
        agent = create_agent(config, tools)
        result = await agent.run("What files are here?")
    """
    provider = create_provider(
        provider_type=config.provider,
        model=config.model,
        api_key=config.api_key,
        api_endpoint=config.api_endpoint,
    )

    return AgentRuntime(
        config=config,
        provider=provider,
        tool_registry=tool_registry,
        secret_manager=secret_manager,
        approval_callback=approval_callback,
    )
