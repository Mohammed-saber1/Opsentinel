"""
Read File Tool — Reads the contents of a file.

WHAT IT DOES:
    Reads a file from disk and returns its contents as text.
    Limited to 50KB to prevent sending huge files to the LLM.

SECURITY:
    Read-only → Auto-approved (no user prompt needed).

LLM USAGE:
    The LLM calls this when it needs to see what's in a file.
    Example: "Let me read the config file to understand the setup."
"""

from __future__ import annotations

import os
from typing import Any

from tools.base import Tool


class ReadFileTool(Tool):
    """Read a file and return its contents."""

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read the contents of a file. Returns the file text (max 50KB)."

    @property
    def is_read_only(self) -> bool:
        return True  # Safe: doesn't change anything

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute or relative path to the file to read",
                }
            },
            "required": ["path"],
        }

    async def execute(self, path: str, **kwargs: Any) -> str:
        """Read the file and return its contents.

        Safety checks:
        - File must exist
        - File must be ≤ 50KB (to avoid overwhelming the LLM)
        """
        # Expand ~ to home directory
        path = os.path.expanduser(path)

        if not os.path.exists(path):
            return f"Error: File not found: {path}"

        if not os.path.isfile(path):
            return f"Error: Not a file: {path}"

        size = os.path.getsize(path)
        if size > 50_000:
            return f"Error: File too large ({size:,} bytes, max 50KB): {path}"

        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            return f"File: {path} ({len(content)} chars)\n\n{content}"
        except Exception as e:
            return f"Error reading {path}: {e}"
