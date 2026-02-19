"""
Settings — Loads configuration from env vars, config files, and defaults.

ENVIRONMENT VARIABLES:
    GEMINI_API_KEY   — Google Gemini API key (FREE at aistudio.google.com)
    GROQ_API_KEY     — Groq API key (FREE at console.groq.com)
    OPENAI_API_KEY   — OpenAI API key
    ANTHROPIC_API_KEY — Anthropic API key
    OPSENTINEL_MODEL      — Override model name
    OPSENTINEL_PROVIDER   — Override provider (gemini, openai, groq, custom)

CONFIG FILE:
    ~/.opsentinel/config.toml

    [agent]
    model = "gemini-2.0-flash"
    provider = "gemini"

    [keys]
    gemini = "AIza..."
"""

from __future__ import annotations

import os
from typing import Any

from core.state import AgentConfig, ToolApprovalPolicy


def load_config(config_path: str = "") -> AgentConfig:
    """Load configuration from all sources.

    Priority: env vars > config file > defaults.

    Returns:
        A fully configured AgentConfig.
    """
    # Start with defaults
    config = AgentConfig()

    # Load from config file (if exists)
    file_config = _load_config_file(config_path)

    # Determine API key and provider
    api_key, provider = _detect_provider(file_config)
    config.api_key = api_key
    config.provider = provider

    # Model (env var > config file > default for provider)
    model = os.environ.get("OPSENTINEL_MODEL") or file_config.get("model", "")
    if model:
        config.model = model
    elif provider == "groq":
        config.model = "llama-3.1-70b-versatile"
    elif provider == "openai":
        config.model = "gpt-4o"
    elif provider == "anthropic":
        config.model = "claude-sonnet-4-20250514"
    else:
        config.model = "gemini-2.0-flash"

    # Provider override from env
    if os.environ.get("OPSENTINEL_PROVIDER"):
        config.provider = os.environ["OPSENTINEL_PROVIDER"]

    # Endpoint (for custom providers like Ollama)
    config.api_endpoint = (
        os.environ.get("OPSENTINEL_ENDPOINT")
        or file_config.get("endpoint", "")
    )

    # System prompt
    config.system_prompt = (
        os.environ.get("OPSENTINEL_SYSTEM_PROMPT")
        or file_config.get("system_prompt", "")
        or _default_system_prompt()
    )

    return config


def _detect_provider(
    file_config: dict[str, Any],
) -> tuple[str, str]:
    """Auto-detect the best available provider.

    Checks env vars in priority order:
    1. Gemini (free tier!)
    2. Groq (free tier!)
    3. OpenAI
    4. Anthropic

    Returns:
        (api_key, provider_name) tuple.
    """
    # Check env vars (priority order: free first)
    checks = [
        ("GEMINI_API_KEY", "gemini"),
        ("GROQ_API_KEY", "groq"),
        ("OPENAI_API_KEY", "openai"),
        ("ANTHROPIC_API_KEY", "anthropic"),
    ]

    for env_var, provider_name in checks:
        key = os.environ.get(env_var, "")
        if key:
            return key, provider_name

    # Check config file
    keys = file_config.get("keys", {})
    for key_name, provider_name in [
        ("gemini", "gemini"),
        ("groq", "groq"),
        ("openai", "openai"),
        ("anthropic", "anthropic"),
    ]:
        if keys.get(key_name):
            return keys[key_name], provider_name

    return "", "gemini"


def _load_config_file(path: str = "") -> dict[str, Any]:
    """Load config from TOML file."""
    path = path or os.path.expanduser("~/.opsentinel/config.toml")

    if not os.path.exists(path):
        return {}

    try:
        import tomli

        with open(path, "rb") as f:
            data = tomli.load(f)
        return data.get("agent", {})
    except Exception:
        return {}


def _default_system_prompt() -> str:
    """Default system prompt for the agent."""
    return (
        "You are Opsentinel, a security-hardened DevOps AI assistant.\n"
        "You help with infrastructure, deployment, and system administration.\n"
        "You have access to tools for reading files, running commands, and searching.\n"
        "Always explain what you're about to do before using tools.\n"
        "Be concise and practical."
    )
