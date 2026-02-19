"""
Secret Manager — Redacts credentials before sending to the LLM.

WHY THIS EXISTS:
    When you set GEMINI_API_KEY="AIzaXYZ..." and the agent reads
    config files or environment variables, those secrets could end up
    in the conversation. The SecretManager replaces real values with
    {{PLACEHOLDER}} tokens BEFORE the messages reach the LLM.

    When a tool needs the real value (e.g., run_command with an env var),
    the manager restores the placeholders back to real secrets.

HOW IT WORKS:
    1. Register secrets:     manager.add_secret("sk-abc123")
    2. Auto-detect patterns: API keys, tokens, passwords
    3. Before LLM call:      manager.redact(text) → "key is {{SECRET_1}}"
    4. Before tool exec:     manager.restore(text) → "key is sk-abc123"
"""

from __future__ import annotations

import re
from typing import Any


# Patterns that look like secrets (API keys, tokens, passwords)
SECRET_PATTERNS = [
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),           # OpenAI keys
    re.compile(r"sk-ant-[a-zA-Z0-9-]{20,}"),       # Anthropic keys
    re.compile(r"AIza[a-zA-Z0-9_-]{30,}"),         # Google API keys
    re.compile(r"gsk_[a-zA-Z0-9]{20,}"),           # Groq keys
    re.compile(r"ghp_[a-zA-Z0-9]{36,}"),           # GitHub tokens
    re.compile(r"glpat-[a-zA-Z0-9_-]{20,}"),       # GitLab tokens
    re.compile(r"xoxb-[a-zA-Z0-9-]{20,}"),         # Slack bot tokens
    re.compile(r"AKIA[A-Z0-9]{16}"),               # AWS access keys
    re.compile(r"eyJ[a-zA-Z0-9_-]{50,}"),          # JWT tokens
    re.compile(r"(?:password|passwd|pwd)\s*[=:]\s*\S{8,}", re.I),  # Passwords
]


class SecretManager:
    """Manages secret redaction and restoration.

    Usage:
        manager = SecretManager()
        manager.add_secret("AIzaSyDLsUUE...")

        # Before sending to LLM:
        safe = manager.redact("key is AIzaSyDLsUUE...")
        # safe = "key is {{SECRET_1}}"

        # Before tool execution:
        real = manager.restore("export KEY={{SECRET_1}}")
        # real = "export KEY=AIzaSyDLsUUE..."
    """

    def __init__(self) -> None:
        self._secrets: dict[str, str] = {}  # placeholder → real value
        self._reverse: dict[str, str] = {}  # real value → placeholder
        self._counter = 0

    def add_secret(self, value: str) -> str:
        """Register a secret value. Returns its placeholder.

        Args:
            value: The real secret (e.g., "AIzaSyDLsUUE...")

        Returns:
            A placeholder like "{{SECRET_1}}"
        """
        if not value or len(value) < 8:
            return value

        if value in self._reverse:
            return self._reverse[value]

        self._counter += 1
        placeholder = f"{{{{SECRET_{self._counter}}}}}"
        self._secrets[placeholder] = value
        self._reverse[value] = placeholder
        return placeholder

    def redact(self, text: str) -> str:
        """Replace all known secrets in text with placeholders.

        Also auto-detects new secrets matching common patterns.
        """
        if not text:
            return text

        # Auto-detect new secrets by pattern
        for pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                secret_val = match.group(0)
                if secret_val not in self._reverse:
                    self.add_secret(secret_val)

        # Replace known secrets with placeholders
        result = text
        for real_value, placeholder in sorted(
            self._reverse.items(), key=lambda x: -len(x[0])
        ):
            result = result.replace(real_value, placeholder)

        return result

    def restore(self, text: str) -> str:
        """Replace all placeholders back with real secret values."""
        if not text:
            return text

        result = text
        for placeholder, real_value in self._secrets.items():
            result = result.replace(placeholder, real_value)
        return result
