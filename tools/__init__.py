"""
Tools — Tool registry and all built-in tools.

This package provides:
    - ToolRegistry and base Tool class
    - 5 built-in tools, each in its own file:

    ┌──────────────────┬───────────────┬────────────────────────────────┐
    │ Tool             │ Type          │ File                           │
    ├──────────────────┼───────────────┼────────────────────────────────┤
    │ read_file        │ 📖 Read-only  │ tools/read_file.py             │
    │ write_file       │ ✏️ Mutating    │ tools/write_file.py            │
    │ list_directory   │ 📖 Read-only  │ tools/list_directory.py        │
    │ run_command      │ ⚠️ Mutating    │ tools/run_command.py           │
    │ grep_search      │ 📖 Read-only  │ tools/grep_search.py           │
    └──────────────────┴───────────────┴────────────────────────────────┘

    Read-only   = auto-approved (no user prompt)
    Mutating    = requires user approval before execution
"""

from tools.base import Tool, ToolRegistry
from tools.read_file import ReadFileTool
from tools.write_file import WriteFileTool
from tools.list_directory import ListDirectoryTool
from tools.run_command import RunCommandTool
from tools.grep_search import GrepSearchTool


def create_default_registry() -> ToolRegistry:
    """Create a registry pre-loaded with all built-in tools.

    Usage:
        tools = create_default_registry()
        tools.list_tools()  # ['read_file', 'write_file', ...]
    """
    registry = ToolRegistry()
    registry.register(ReadFileTool())
    registry.register(WriteFileTool())
    registry.register(ListDirectoryTool())
    registry.register(RunCommandTool())
    registry.register(GrepSearchTool())
    return registry


__all__ = [
    "Tool",
    "ToolRegistry",
    "create_default_registry",
    "ReadFileTool",
    "WriteFileTool",
    "ListDirectoryTool",
    "RunCommandTool",
    "GrepSearchTool",
]
