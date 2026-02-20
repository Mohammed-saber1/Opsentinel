"""
Agent — LangGraph-based agent with approval-gated tool execution.

WHY THIS EXISTS:
    This is the core engine. It orchestrates everything using a
    LangGraph StateGraph for the inference and tool execution cycle.

ARCHITECTURE:
    The outer loop handles:
    - Context reduction (trimming messages to fit token budget)
    - Turn counting and max-turn enforcement

    The LangGraph StateGraph handles:
    - LLM inference (calling the provider)
    - Routing (text-only → done, tool calls → execute)
    - Tool approval and execution
    - Looping back for multi-tool turns

    Graph:
        START → inference → (route)
        route → END             (text-only or error)
        route → execute_tools   (tool calls present)
        execute_tools → (route_after_tools)
        route_after_tools → inference   (loop back)
        route_after_tools → END         (cancelled / max turns)

USAGE:
    agent = create_agent(config, tools)
    result = await agent.run("List all Python files")
    print(result.messages[-1].content)  # AI's response
"""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.graph import END, START, StateGraph

from core.approval import ApprovalStateMachine
from core.context import reduce_context
from core.state import (
    AgentConfig,
    AgentLoopResult,
    GraphState,
    ProposedToolCall,
    StopReason,
    TokenUsage,
    ToolApprovalAction,
)
from providers import create_provider
from providers.base import LLMProvider, LLMResponse
from security.secrets import SecretManager
from tools.base import ToolRegistry


class AgentRuntime:
    """The main agent runtime — wraps a compiled LangGraph.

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

        # Build and compile the LangGraph
        self._graph = self._build_graph()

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
        # Build initial messages
        messages: list[BaseMessage] = list(history or [])

        # Add system prompt at the start (if not already there)
        if self.config.system_prompt and not any(
            isinstance(m, SystemMessage) for m in messages
        ):
            messages.insert(0, SystemMessage(content=self.config.system_prompt))

        # Add the user's message
        messages.append(HumanMessage(content=user_message))

        # Run context reduction before invoking the graph
        messages = reduce_context(
            messages=messages,
            max_tokens=self.config.context_window,
            budget_threshold=self.config.budget_threshold,
        )

        # Initial graph state
        initial_state: GraphState = {
            "messages": messages,
            "pending_tools": [],
            "completed_tool_ids": set(),
            "turn": 0,
            "usage": TokenUsage(),
            "stop_reason": None,
            "error": None,
        }

        try:
            final_state = await self._graph.ainvoke(initial_state)
            return AgentLoopResult(
                messages=final_state["messages"],
                stop_reason=(
                    final_state["stop_reason"] or StopReason.COMPLETED
                ),
                total_usage=final_state["usage"],
                turns_completed=final_state["turn"],
                error=final_state["error"],
            )
        except Exception as e:
            return AgentLoopResult(
                messages=messages,
                stop_reason=StopReason.ERROR,
                total_usage=TokenUsage(),
                turns_completed=0,
                error=str(e),
            )

    # ── Graph Construction ─────────────────────────────────────

    def _build_graph(self) -> Any:
        """Build the LangGraph StateGraph.

        Graph:
            START → inference
            inference → END              (no tool calls or error)
            inference → execute_tools    (has tool calls)
            execute_tools → END          (cancelled)
            execute_tools → inference    (loop back for next turn)
        """
        graph = StateGraph(GraphState)

        # Register nodes
        graph.add_node("inference", self._node_inference)
        graph.add_node("execute_tools", self._node_execute_tools)

        # Edges
        graph.add_edge(START, "inference")
        graph.add_conditional_edges(
            "inference",
            self._route_after_inference,
            {"execute_tools": "execute_tools", END: END},
        )
        graph.add_conditional_edges(
            "execute_tools",
            self._route_after_tools,
            {"inference": "inference", END: END},
        )

        return graph.compile()

    # ── Graph Nodes ────────────────────────────────────────────

    async def _node_inference(self, state: GraphState) -> dict:
        """Node: Call the LLM with current messages and tools.

        Includes:
        - Secret redaction (LLM never sees real credentials)
        - Retry with exponential backoff on failure
        """
        tool_defs = self.tools.get_definitions()
        safe_messages = self._redact_messages(state["messages"])
        usage = state["usage"]
        turn = state["turn"] + 1

        last_error = ""
        for attempt in range(self.config.max_retries):
            try:
                response: LLMResponse = await self.provider.generate(
                    messages=safe_messages,
                    tools=tool_defs if tool_defs else None,
                    system_prompt="",
                )

                # Track token usage
                usage.add(response.usage)

                # Build AI message
                new_messages: list[BaseMessage] = []
                if response.text or response.tool_calls:
                    ai_msg = AIMessage(content=response.text or "")
                    if response.tool_calls:
                        ai_msg.tool_calls = [
                            {
                                "id": tc.id,
                                "name": tc.name,
                                "args": tc.arguments,
                            }
                            for tc in response.tool_calls
                        ]
                    new_messages.append(ai_msg)

                return {
                    "messages": new_messages,
                    "pending_tools": response.tool_calls,
                    "usage": usage,
                    "turn": turn,
                }

            except Exception as e:
                last_error = str(e)
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(2**attempt)
                continue

        return {
            "stop_reason": StopReason.ERROR,
            "error": (
                f"LLM failed after {self.config.max_retries} "
                f"retries: {last_error}"
            ),
            "turn": turn,
        }

    async def _node_execute_tools(self, state: GraphState) -> dict:
        """Node: Approve and execute each pending tool call.

        For each tool:
        1. Check approval policy
        2. If ASK → prompt user (via callback)
        3. If APPROVED → execute the tool
        4. If DENIED → send rejection message to LLM
        """
        new_messages: list[BaseMessage] = []
        completed = set(state["completed_tool_ids"])

        for tool_call in state["pending_tools"]:
            action = self.approval.get_action(tool_call)

            # Ask user if needed
            if action == ToolApprovalAction.ASK:
                if self._approval_callback:
                    action = await self._approval_callback(tool_call)
                else:
                    action = ToolApprovalAction.APPROVE

            # Denied → tell the LLM
            if action == ToolApprovalAction.DENY:
                new_messages.append(
                    ToolMessage(
                        content=f"Tool '{tool_call.name}' was denied.",
                        tool_call_id=tool_call.id,
                    )
                )
                return {
                    "messages": new_messages,
                    "pending_tools": [],
                    "completed_tool_ids": completed,
                    "stop_reason": StopReason.CANCELLED,
                }

            # Approved → run it
            result = await self.tools.execute(tool_call)
            content = self.secrets.restore(result.content)

            new_messages.append(
                ToolMessage(content=content, tool_call_id=tool_call.id)
            )
            completed.add(tool_call.id)

        return {
            "messages": new_messages,
            "pending_tools": [],
            "completed_tool_ids": completed,
        }

    # ── Routing Functions ──────────────────────────────────────

    def _route_after_inference(
        self, state: GraphState
    ) -> Literal["execute_tools"] | str:
        """Route after inference: tools → execute_tools, text → END."""
        if state.get("stop_reason") == StopReason.ERROR:
            return END
        if state["pending_tools"]:
            return "execute_tools"
        return END

    def _route_after_tools(
        self, state: GraphState
    ) -> Literal["inference"] | str:
        """Route after tool execution: cancelled → END, else loop."""
        if state.get("stop_reason") in (
            StopReason.CANCELLED,
            StopReason.ERROR,
        ):
            return END
        if state["turn"] >= self.config.max_turns:
            return END
        return "inference"

    # ── Helpers ─────────────────────────────────────────────────

    def _redact_messages(
        self, messages: list[BaseMessage]
    ) -> list[BaseMessage]:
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
                        content=(
                            safe if isinstance(safe, str) else msg.content
                        ),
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
