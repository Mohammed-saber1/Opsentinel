"""
State — All data types that flow through the Opsta agent loop.

This is the "vocabulary" of the agent — every other module imports from here.
Think of it as the type definitions that the entire system agrees on.

Contents:
    StopReason          — Why the agent loop stopped (completed, error, max_turns, cancelled)
    ToolApprovalAction  — What to do with a tool call (approve, ask user, deny)
    ToolApprovalPolicy  — High-level strategy (none=approve all, all=ask all, default=smart)
    ProposedToolCall    — A tool call the LLM wants to make (pending approval)
    ToolResult          — The output after executing a tool
    TokenUsage          — Tracks how many tokens were used (input + output)
    AgentConfig         — Settings for the agent (model, provider, API key, limits)
    AgentState          — The mutable state during agent execution (messages, tools, usage)
    AgentLoopResult     — The final result after the agent loop finishes
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from langchain_core.messages import BaseMessage


# ─────────────────────────────────────────────────────────────────
# Enums — Simple labels that categorize agent behavior
# ─────────────────────────────────────────────────────────────────


class StopReason(str, Enum):
    """Why the agent loop terminated.

    COMPLETED  — The LLM gave a text response with no tool calls (normal end).
    CANCELLED  — The user denied a tool call, stopping execution.
    MAX_TURNS  — Safety limit reached (prevents infinite loops).
    ERROR      — Something went wrong (API error, timeout, etc.).
    """

    COMPLETED = "completed"
    CANCELLED = "cancelled"
    MAX_TURNS = "max_turns"
    ERROR = "error"


class ToolApprovalAction(str, Enum):
    """Per-tool approval decision.

    APPROVE — Execute the tool immediately (no user prompt).
    ASK     — Show the tool call to the user and wait for y/n.
    DENY    — Reject the tool call automatically.
    """

    APPROVE = "approve"
    ASK = "ask"
    DENY = "deny"


class ToolApprovalPolicy(str, Enum):
    """High-level approval strategy (applies to all tools).

    NONE    — Auto-approve everything (fastest, least safe).
    ALL     — Ask the user for every single tool call (safest).
    DEFAULT — Smart: auto-approve read-only tools, ask for writes.
    """

    NONE = "none"
    ALL = "all"
    DEFAULT = "default"


# ─────────────────────────────────────────────────────────────────
# Tool Call Types — What the LLM wants to do, and the result
# ─────────────────────────────────────────────────────────────────


@dataclass
class ProposedToolCall:
    """A tool call proposed by the LLM, waiting for approval.

    Fields:
        id:        Unique identifier (from the LLM response)
        name:      Tool name (e.g., 'read_file', 'run_command')
        arguments: Parameters for the tool (parsed from LLM JSON)

    Example:
        ProposedToolCall(
            id="call_abc123",
            name="read_file",
            arguments={"path": "/etc/hosts"}
        )
    """

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ToolResult:
    """Result after executing a tool.

    Fields:
        tool_call_id: Links back to the ProposedToolCall.id
        content:      The tool's output text (sent back to LLM)
        is_error:     True if the tool failed (LLM sees the error message)
    """

    tool_call_id: str
    content: str
    is_error: bool = False


# ─────────────────────────────────────────────────────────────────
# Token Usage — Tracking API costs
# ─────────────────────────────────────────────────────────────────


@dataclass
class TokenUsage:
    """Tracks how many tokens were used across all turns.

    Fields:
        input_tokens:          Tokens sent to the LLM
        output_tokens:         Tokens received from the LLM
        cache_read_tokens:     Tokens served from cache (Anthropic)
        cache_creation_tokens: Tokens that created new cache entries
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        """Total tokens = input + output."""
        return self.input_tokens + self.output_tokens

    def add(self, other: TokenUsage) -> None:
        """Add another turn's usage to the running total."""
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_creation_tokens += other.cache_creation_tokens


# ─────────────────────────────────────────────────────────────────
# Agent Configuration — How the agent behaves
# ─────────────────────────────────────────────────────────────────


@dataclass
class AgentConfig:
    """Settings that control agent behavior.

    Fields:
        model:            Which LLM model to use (default: gemini-2.0-flash)
        provider:         Which provider (gemini, openai, anthropic, groq, custom)
        api_key:          API key for the provider
        api_endpoint:     Custom endpoint URL (for Ollama, LM Studio, etc.)
        max_turns:        Maximum conversation turns (prevents infinite loops)
        approval_policy:  How to handle tool approvals
        context_window:   Max tokens the model can handle
        budget_threshold: Start trimming at this % of context_window (0.8 = 80%)
        max_retries:      Retry failed API calls this many times
        system_prompt:    Instructions prepended to every conversation
    """

    model: str = "gemini-2.0-flash"
    provider: str = "gemini"
    api_key: str = ""
    api_endpoint: str = ""
    max_turns: int = 100
    approval_policy: ToolApprovalPolicy = ToolApprovalPolicy.DEFAULT
    context_window: int = 200_000
    budget_threshold: float = 0.8
    max_retries: int = 3
    system_prompt: str = ""


# ─────────────────────────────────────────────────────────────────
# Agent State — The live, mutable data during execution
# ─────────────────────────────────────────────────────────────────


@dataclass
class AgentState:
    """The mutable state that changes as the agent runs.

    This is the single source of truth during agent execution.
    Every step of the agent loop reads and modifies this state.

    Fields:
        messages:           Full conversation history (user + AI + tool results)
        pending_tools:      Tool calls waiting to be approved/executed
        completed_tool_ids: IDs of tools that have been executed
        config:             Agent settings (immutable during a run)
        turn:               Current turn number
        usage:              Cumulative token usage
        stop_reason:        Set when the loop should end
        error:              Error message if stop_reason is ERROR
        checkpoint_id:      For session persistence (resume later)
    """

    messages: list[BaseMessage] = field(default_factory=list)
    pending_tools: list[ProposedToolCall] = field(default_factory=list)
    completed_tool_ids: set[str] = field(default_factory=set)
    config: AgentConfig = field(default_factory=AgentConfig)
    turn: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
    stop_reason: StopReason | None = None
    error: str | None = None
    checkpoint_id: str | None = None


# ─────────────────────────────────────────────────────────────────
# Agent Loop Result — What you get back after the agent finishes
# ─────────────────────────────────────────────────────────────────


@dataclass
class AgentLoopResult:
    """The final result after the agent loop completes.

    Fields:
        messages:        Complete conversation history
        stop_reason:     Why the agent stopped
        total_usage:     Total tokens used across all turns
        turns_completed: How many turns the agent ran
        error:           Error message if something went wrong
    """

    messages: list[BaseMessage]
    stop_reason: StopReason
    total_usage: TokenUsage
    turns_completed: int
    error: str | None = None
