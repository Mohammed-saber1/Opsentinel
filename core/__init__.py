"""
Core — The agent runtime engine.

This package contains the heart of Opsentinel:
- agent.py:    LangGraph StateGraph (inference → route → execute → loop)
- state.py:    All data types flowing through the agent (GraphState, config, enums)
- context.py:  Message cleanup pipeline (dedup, merge, trim to token budget)
- approval.py: Tool approval state machine (auto-approve reads, ask for writes)
"""

from core.agent import AgentRuntime, create_agent
from core.state import AgentConfig, GraphState, AgentLoopResult

__all__ = [
    "AgentRuntime",
    "create_agent",
    "AgentConfig",
    "GraphState",
    "AgentLoopResult",
]
