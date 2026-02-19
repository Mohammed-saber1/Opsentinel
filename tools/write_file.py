"""
Write File Tool — Creates or overwrites a file.

WHAT IT DOES:
    Writes text content to a file on disk.
    Creates parent directories automatically if they don't exist.

SECURITY:
    MUTATING ⚠️ — Requires user approval by default.
    The user will see what the LLM wants to write before it happens.
"""

from __future__ import annotations

import os
from typing import Any

from tools.base import Tool


class WriteFileTool(Tool):
    """Write content to a file (creates parent dirs automatically)."""

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Write content to a file. Creates the file and directories if needed."

    @property
    def is_read_only(self) -> bool:
        return False  # ⚠️ Changes files → needs approval

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path where the file should be written",
                },
                "content": {
                    "type": "string",
                    "description": "The text content to write to the file",
                },
            },
            "required": ["path", "content"],
        }

    async def execute(self, path: str, content: str, **kwargs: Any) -> str:
        """Write content to the file.

        Steps:
        1. Expand ~ to home dir
        2. Create parent directories if they don't exist
        3. Write the file
        """
        path = os.path.expanduser(path)

        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

            return f"Successfully wrote {len(content)} chars to {path}"
        except Exception as e:
            return f"Error writing to {path}: {e}"
