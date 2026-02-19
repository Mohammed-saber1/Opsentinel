"""
Tool Base — Abstract interface and registry for all tools.

HOW TOOLS WORK:
    1. Each tool is a Python class extending `Tool`
    2. Tools define: name, description, parameters (JSON schema)
    3. Tools are registered in a `ToolRegistry`
    4. The agent sends tool definitions to the LLM
    5. The LLM calls tools by name with JSON arguments
    6. The registry finds the tool and executes it
    7. The result goes back to the LLM
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from core.state import ProposedToolCall, ToolResult


class Tool(ABC):
    """Abstract base class for all tools.

    To create a new tool:
    1. Subclass this class
    2. Set name, description, and is_read_only
    3. Define parameters_schema (JSON Schema format)
    4. Implement execute()
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name (e.g., 'read_file'). Must be unique."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """What the tool does (shown to the LLM)."""
        ...

    @property
    def is_read_only(self) -> bool:
        """True = auto-approved. False = needs user approval."""
        return True

    @property
    @abstractmethod
    def parameters_schema(self) -> dict[str, Any]:
        """JSON Schema for the tool's parameters."""
        ...

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """Run the tool and return text output."""
        ...


@dataclass
class ToolRegistry:
    """Registry that holds all available tools.

    Usage:
        registry = ToolRegistry()
        registry.register(ReadFileTool())
        result = await registry.execute(tool_call)
    """

    _tools: dict[str, Tool]

    def __init__(self) -> None:
        self._tools = {}

    def register(self, tool: Tool) -> None:
        """Add a tool to the registry."""
        self._tools[tool.name] = tool

    def list_tools(self) -> list[str]:
        """Get all registered tool names."""
        return list(self._tools.keys())

    def get_definitions(self) -> list[dict[str, Any]]:
        """Get tool definitions in the format LLMs expect.

        Returns a list of OpenAI-compatible function definitions.
        """
        defs = []
        for tool in self._tools.values():
            defs.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters_schema,
                },
            })
        return defs

    async def execute(self, call: ProposedToolCall) -> ToolResult:
        """Execute a tool call and return the result.

        If the tool doesn't exist, returns an error result.
        """
        tool = self._tools.get(call.name)
        if not tool:
            return ToolResult(
                tool_call_id=call.id,
                content=f"Unknown tool: '{call.name}'. Available: {self.list_tools()}",
                is_error=True,
            )

        try:
            output = await tool.execute(**call.arguments)
            return ToolResult(tool_call_id=call.id, content=output)
        except Exception as e:
            return ToolResult(
                tool_call_id=call.id,
                content=f"Error in {call.name}: {e}",
                is_error=True,
            )
