"""
Config — Configuration management for Opsta.

LOADING ORDER (highest priority first):
    1. Environment variables (GEMINI_API_KEY, OPSTA_MODEL, etc.)
    2. Config file (~/.opsto/config.toml)
    3. Built-in defaults (gemini-2.0-flash, free tier)
"""

from config.settings import load_config

__all__ = ["load_config"]
