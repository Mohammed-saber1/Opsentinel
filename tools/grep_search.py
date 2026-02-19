"""
Grep Search Tool — Search for text patterns in files.

WHAT IT DOES:
    Searches files for a text pattern (with optional regex support).
    Can search a single file or an entire directory recursively.
    Returns matching lines with line numbers.

SECURITY:
    Read-only → Auto-approved.
"""

from __future__ import annotations

import os
import re
from typing import Any

from tools.base import Tool

# Max results to prevent huge outputs
MAX_RESULTS = 50


class GrepSearchTool(Tool):
    """Search for a text pattern in files (like grep)."""

    @property
    def name(self) -> str:
        return "grep_search"

    @property
    def description(self) -> str:
        return (
            "Search for a pattern in files. Supports regex. "
            "Searches recursively through directories. "
            "Returns matching lines with file names and line numbers."
        )

    @property
    def is_read_only(self) -> bool:
        return True  # Safe: only reads

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "The text or regex pattern to search for",
                },
                "path": {
                    "type": "string",
                    "description": "File or directory to search in (default: current dir)",
                },
                "is_regex": {
                    "type": "boolean",
                    "description": "Treat pattern as regex? (default: false = literal text)",
                },
            },
            "required": ["pattern"],
        }

    async def execute(
        self,
        pattern: str,
        path: str = ".",
        is_regex: bool = False,
        **kwargs: Any,
    ) -> str:
        """Search for the pattern in files.

        Steps:
        1. Compile the pattern (regex or literal)
        2. Walk the directory tree (skip hidden dirs, binary files)
        3. Search each file line by line
        4. Return up to MAX_RESULTS matches
        """
        path = os.path.expanduser(path)

        if not os.path.exists(path):
            return f"Error: Path not found: {path}"

        # Compile pattern
        try:
            if is_regex:
                regex = re.compile(pattern, re.IGNORECASE)
            else:
                regex = re.compile(re.escape(pattern), re.IGNORECASE)
        except re.error as e:
            return f"Error: Invalid regex pattern: {e}"

        matches: list[str] = []

        if os.path.isfile(path):
            matches = self._search_file(path, regex)
        else:
            matches = self._search_directory(path, regex)

        if not matches:
            return f"No matches for '{pattern}' in {path}"

        header = f"Found {len(matches)} match(es) for '{pattern}':\n"
        return header + "\n".join(matches)

    def _search_file(
        self, file_path: str, regex: re.Pattern[str]
    ) -> list[str]:
        """Search a single file for matches."""
        results: list[str] = []
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                for line_num, line in enumerate(f, 1):
                    if len(results) >= MAX_RESULTS:
                        break
                    if regex.search(line):
                        clean = line.rstrip()
                        results.append(f"  {file_path}:{line_num}: {clean}")
        except (OSError, UnicodeDecodeError):
            pass
        return results

    def _search_directory(
        self, dir_path: str, regex: re.Pattern[str]
    ) -> list[str]:
        """Recursively search a directory."""
        results: list[str] = []

        # Skip these directories
        skip_dirs = {".git", "__pycache__", "node_modules", ".venv", "venv"}
        # Only search text file extensions
        text_exts = {
            ".py", ".js", ".ts", ".md", ".txt", ".yaml", ".yml",
            ".json", ".toml", ".cfg", ".ini", ".sh", ".bash",
            ".html", ".css", ".xml", ".csv", ".sql", ".rs", ".go",
        }

        for root, dirs, files in os.walk(dir_path):
            dirs[:] = [d for d in dirs if d not in skip_dirs]

            for fname in sorted(files):
                if len(results) >= MAX_RESULTS:
                    return results

                ext = os.path.splitext(fname)[1].lower()
                if ext not in text_exts and ext != "":
                    continue

                full_path = os.path.join(root, fname)
                results.extend(self._search_file(full_path, regex))

                if len(results) >= MAX_RESULTS:
                    return results

        return results
