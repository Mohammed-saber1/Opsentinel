"""
List Directory Tool — Shows contents of a directory.

WHAT IT DOES:
    Lists all files and subdirectories in a given path.
    Shows file sizes and directory markers for easy navigation.

SECURITY:
    Read-only → Auto-approved.
"""

from __future__ import annotations

import os
from typing import Any

from tools.base import Tool


class ListDirectoryTool(Tool):
    """List files and subdirectories in a directory."""

    @property
    def name(self) -> str:
        return "list_directory"

    @property
    def description(self) -> str:
        return "List the contents of a directory, showing files and subdirectories."

    @property
    def is_read_only(self) -> bool:
        return True  # Safe: just reading

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the directory to list (default: current dir)",
                }
            },
            "required": [],
        }

    async def execute(self, path: str = ".", **kwargs: Any) -> str:
        """List directory contents with sizes.

        Format: one entry per line
        - Directories: 📁 dirname/
        - Files: 📄 filename (size)
        """
        path = os.path.expanduser(path)

        if not os.path.exists(path):
            return f"Error: Directory not found: {path}"

        if not os.path.isdir(path):
            return f"Error: Not a directory: {path}"

        try:
            entries = sorted(os.listdir(path))
            lines = [f"Directory: {os.path.abspath(path)}\n"]

            for entry in entries:
                full = os.path.join(path, entry)
                if os.path.isdir(full):
                    lines.append(f"  📁 {entry}/")
                else:
                    size = os.path.getsize(full)
                    if size < 1024:
                        size_str = f"{size} B"
                    elif size < 1_048_576:
                        size_str = f"{size / 1024:.1f} KB"
                    else:
                        size_str = f"{size / 1_048_576:.1f} MB"
                    lines.append(f"  📄 {entry} ({size_str})")

            lines.append(f"\n{len(entries)} items total")
            return "\n".join(lines)
        except Exception as e:
            return f"Error listing {path}: {e}"
