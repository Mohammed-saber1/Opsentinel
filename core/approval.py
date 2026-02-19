"""
Approval — Decides whether each tool call needs user permission.

WHY THIS EXISTS:
    An AI agent that can run arbitrary shell commands is dangerous.
    The approval system prevents destructive actions without human consent.

HOW IT WORKS:
    Each tool is categorized as:
    - READ-ONLY  (read_file, grep_search)    → Auto-approved ✅
    - MUTATING   (write_file, run_command)    → Asks user ⚠️
    - UNKNOWN    (anything else)              → Asks user (safe default)

    The user can override with policies:
    - NONE:    Auto-approve everything (⚠️ dangerous)
    - ALL:     Ask for every tool (🔒 maximum safety)
    - DEFAULT: Smart defaults (reads=auto, writes=ask)
"""

from __future__ import annotations

from core.state import (
    ProposedToolCall,
    ToolApprovalAction,
    ToolApprovalPolicy,
)


# ── Tool Categories ────────────────────────────────────────────

# These tools only READ data — safe to auto-approve
READ_ONLY_TOOLS: set[str] = {
    "read_file",
    "list_directory",
    "grep_search",
}

# These tools CHANGE things — require user approval
MUTATING_TOOLS: set[str] = {
    "write_file",
    "run_command",
}


# ── Approval State Machine ─────────────────────────────────────


class ApprovalStateMachine:
    """Decides whether to approve, ask, or deny each tool call.

    Usage:
        machine = ApprovalStateMachine(ToolApprovalPolicy.DEFAULT)
        action = machine.get_action(tool_call)
        # action is APPROVE, ASK, or DENY
    """

    def __init__(
        self,
        policy: ToolApprovalPolicy = ToolApprovalPolicy.DEFAULT,
    ) -> None:
        self._policy = policy

    def get_action(self, tool_call: ProposedToolCall) -> ToolApprovalAction:
        """Determine the approval action for a tool call.

        Priority:
        1. Policy override (NONE=approve all, ALL=ask all)
        2. Tool category (read=approve, write=ask)
        """
        tool_name = tool_call.name

        # Strip MCP prefix: "server__run_command" → "run_command"
        if "__" in tool_name:
            tool_name = tool_name.split("__", 1)[1]

        match self._policy:
            case ToolApprovalPolicy.NONE:
                return ToolApprovalAction.APPROVE
            case ToolApprovalPolicy.ALL:
                return ToolApprovalAction.ASK
            case ToolApprovalPolicy.DEFAULT:
                if tool_name in READ_ONLY_TOOLS:
                    return ToolApprovalAction.APPROVE
                return ToolApprovalAction.ASK
