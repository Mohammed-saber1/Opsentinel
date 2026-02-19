"""
Context — Message cleanup pipeline that runs before every LLM call.

WHY THIS EXISTS:
    LLM APIs have strict requirements:
    1. Token limits — messages can't exceed the context window
    2. Role alternation — Anthropic requires user/assistant alternation
    3. Tool integrity — every tool_use must have a matching tool_result

    This module cleans messages to satisfy all constraints.

PIPELINE (runs before every inference):
    1. remove_orphaned_tool_results() — Drop tool results without matching tool calls
    2. dedup_tool_results()           — Remove duplicate results (same tool_call_id)
    3. merge_consecutive_same_role()  — Merge adjacent human messages
    4. trim_to_budget()               — Drop old messages if over token budget
"""

from __future__ import annotations

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)


def reduce_context(
    messages: list[BaseMessage],
    max_tokens: int = 200_000,
    budget_threshold: float = 0.8,
) -> list[BaseMessage]:
    """Run the full cleanup pipeline on the message history.

    This is the main entry point — called before every LLM call.

    Args:
        messages:         Current conversation history
        max_tokens:       Model's context window size
        budget_threshold: Fraction before trimming (0.8 = trim at 80%)

    Returns:
        Cleaned, possibly shortened message list.
    """
    result = list(messages)
    result = remove_orphaned_tool_results(result)
    result = dedup_tool_results(result)
    result = merge_consecutive_same_role(result)
    result = trim_to_budget(result, max_tokens, budget_threshold)
    return result


# ── Step 1: Remove Orphaned Tool Results ────────────────────────


def remove_orphaned_tool_results(
    messages: list[BaseMessage],
) -> list[BaseMessage]:
    """Drop tool results that don't have a matching tool_use call.

    This happens when a tool call was cancelled but the result
    was already queued, or when message editing removed the
    assistant message containing the tool_use.
    """
    # Collect all valid tool_call_ids from AI messages
    valid_ids: set[str] = set()
    for msg in messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tc in msg.tool_calls:
                valid_ids.add(tc.get("id", ""))

    # Keep only tool messages that reference a valid tool call
    return [
        msg
        for msg in messages
        if not isinstance(msg, ToolMessage)
        or msg.tool_call_id in valid_ids
    ]


# ── Step 2: Deduplicate Tool Results ───────────────────────────


def dedup_tool_results(
    messages: list[BaseMessage],
) -> list[BaseMessage]:
    """Remove duplicate tool results (same tool_call_id).

    Keeps the first occurrence. Duplicates arise from retry logic.
    """
    seen: set[str] = set()
    result: list[BaseMessage] = []

    for msg in messages:
        if isinstance(msg, ToolMessage):
            if msg.tool_call_id in seen:
                continue
            seen.add(msg.tool_call_id)
        result.append(msg)

    return result


# ── Step 3: Merge Consecutive Same-Role Messages ──────────────


def merge_consecutive_same_role(
    messages: list[BaseMessage],
) -> list[BaseMessage]:
    """Merge consecutive human messages into one.

    Required by Anthropic's API (strictly alternating roles).
    Tool messages are never merged (they reference specific tool_call_ids).
    """
    if not messages:
        return []

    result: list[BaseMessage] = [messages[0]]

    for msg in messages[1:]:
        prev = result[-1]
        if isinstance(msg, HumanMessage) and isinstance(prev, HumanMessage):
            prev_text = _get_text(prev)
            curr_text = _get_text(msg)
            result[-1] = HumanMessage(content=f"{prev_text}\n\n{curr_text}")
        else:
            result.append(msg)

    return result


# ── Step 4: Token Budget Trimming ──────────────────────────────


def trim_to_budget(
    messages: list[BaseMessage],
    max_tokens: int,
    budget_threshold: float = 0.8,
) -> list[BaseMessage]:
    """Drop old messages if estimated tokens exceed the budget.

    Preserves:
    - System messages (always kept)
    - The most recent messages (within budget)

    Uses ~4 chars per token as a rough estimate.
    """
    budget = int(max_tokens * budget_threshold)
    estimated = estimate_tokens(messages)

    if estimated <= budget:
        return messages

    system = [m for m in messages if isinstance(m, SystemMessage)]
    non_system = [m for m in messages if not isinstance(m, SystemMessage)]

    system_tokens = estimate_tokens(system)
    remaining = budget - system_tokens

    # Keep from the end (most recent first)
    kept: list[BaseMessage] = []
    running = 0
    for msg in reversed(non_system):
        msg_tokens = estimate_tokens([msg])
        if running + msg_tokens > remaining:
            break
        kept.insert(0, msg)
        running += msg_tokens

    return system + kept


def estimate_tokens(messages: list[BaseMessage]) -> int:
    """Rough token estimate: 1 token ≈ 4 characters."""
    total = 0
    for msg in messages:
        total += len(_get_text(msg))
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tc in msg.tool_calls:
                total += len(str(tc.get("args", {})))
    return total // 4


def _get_text(msg: BaseMessage) -> str:
    """Extract text content from any message type."""
    if isinstance(msg.content, str):
        return msg.content
    if isinstance(msg.content, list):
        parts = []
        for block in msg.content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                parts.append(block.get("text", ""))
        return " ".join(parts)
    return str(msg.content)
