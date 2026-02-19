"""
Run Command Tool — Executes shell commands.

WHAT IT DOES:
    Runs a shell command and returns its output (stdout + stderr).
    Has a timeout (default 30s) to prevent hanging.

SECURITY:
    MUTATING ⚠️ — The most dangerous tool!
    Always requires user approval by default.
    Has basic safety guardrails for destructive commands.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from tools.base import Tool

# Commands that could be destructive — extra warning shown
DANGEROUS_PATTERNS = [
    "rm -rf",
    "mkfs",
    "dd if=",
    "> /dev/",
    "chmod 777",
    ":(){ :|:& };:",  # fork bomb
]


class RunCommandTool(Tool):
    """Execute a shell command and return its output."""

    @property
    def name(self) -> str:
        return "run_command"

    @property
    def description(self) -> str:
        return (
            "Execute a shell command and return stdout+stderr. "
            "Has a 30-second timeout. Use for: installing packages, "
            "running scripts, checking system info, git operations."
        )

    @property
    def is_read_only(self) -> bool:
        return False  # ⚠️ Can do anything → always ask

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default: 30)",
                },
            },
            "required": ["command"],
        }

    async def execute(
        self,
        command: str,
        timeout: int = 30,
        **kwargs: Any,
    ) -> str:
        """Run the command in a subprocess.

        Steps:
        1. Check for obviously dangerous commands
        2. Run with timeout
        3. Capture and return output

        Output format:
            $ <command>
            <stdout>
            [stderr: <stderr>]
            Exit code: <code>
        """
        # Safety check
        for pattern in DANGEROUS_PATTERNS:
            if pattern in command:
                return f"⚠️ Blocked dangerous command containing '{pattern}'"

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=os.getcwd(),
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )

            out = stdout.decode("utf-8", errors="replace").strip()
            err = stderr.decode("utf-8", errors="replace").strip()

            # Truncate very long output
            max_len = 10_000
            if len(out) > max_len:
                out = out[:max_len] + f"\n... (truncated, {len(out)} chars total)"
            if len(err) > max_len:
                err = err[:max_len] + f"\n... (truncated, {len(err)} chars total)"

            parts = [f"$ {command}"]
            if out:
                parts.append(out)
            if err:
                parts.append(f"[stderr]\n{err}")
            parts.append(f"Exit code: {process.returncode}")

            return "\n".join(parts)

        except asyncio.TimeoutError:
            return f"Command timed out after {timeout}s: {command}"
        except Exception as e:
            return f"Error running command: {e}"
