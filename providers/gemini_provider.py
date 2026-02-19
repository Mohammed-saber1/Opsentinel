"""
Gemini Provider — Google Gemini API (FREE tier available!).

Supports:
    - Gemini 2.0 Flash (default, FREE at aistudio.google.com)
    - Gemini 2.0 Pro
    - Gemini 1.5 Flash / Pro

HOW IT WORKS:
    Gemini supports the OpenAI API format, so this extends
    OpenAIProvider and just changes the endpoint URL.

GET YOUR FREE KEY:
    https://aistudio.google.com → Create API Key
"""

from __future__ import annotations

from providers.openai_provider import OpenAIProvider


class GeminiProvider(OpenAIProvider):
    """Google Gemini via the OpenAI-compatible endpoint.

    Usage:
        provider = GeminiProvider(
            model="gemini-2.0-flash",
            api_key="your-free-key",
        )
    """

    def __init__(
        self,
        model: str = "gemini-2.0-flash",
        api_key: str = "",
    ) -> None:
        super().__init__(
            model=model,
            api_key=api_key,
            api_endpoint="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
