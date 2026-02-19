"""
Providers — LLM API integrations.

Each provider implements the same interface (LLMProvider) so the
agent loop doesn't care which LLM is being used.

Supported Providers:
    - Gemini  (FREE tier at aistudio.google.com) ← default
    - OpenAI  (GPT-4, GPT-3.5)
    - Groq    (FREE tier for Llama, Mixtral)
    - Ollama  (100% local, no API key needed)
    - Anthropic (Claude, requires langchain-anthropic)
"""

from providers.base import LLMProvider, LLMResponse
from providers.openai_provider import OpenAIProvider
from providers.gemini_provider import GeminiProvider

__all__ = [
    "LLMProvider",
    "LLMResponse",
    "OpenAIProvider",
    "GeminiProvider",
    "create_provider",
]


def create_provider(
    provider_type: str,
    model: str,
    api_key: str,
    api_endpoint: str = "",
) -> LLMProvider:
    """Create the right LLM provider based on type.

    Args:
        provider_type: "gemini", "openai", "groq", "custom", "anthropic"
        model:         Model name (e.g., "gemini-2.0-flash")
        api_key:       API key
        api_endpoint:  Custom endpoint (for Ollama, LM Studio)

    Returns:
        A configured LLMProvider ready to use.
    """
    # Handle prefixed models: "offline/llama3" → "llama3"
    actual_model = model.split("/", 1)[1] if "/" in model else model

    match provider_type:
        case "gemini":
            return GeminiProvider(model=actual_model, api_key=api_key)
        case "openai":
            return OpenAIProvider(
                model=actual_model,
                api_key=api_key,
                api_endpoint=api_endpoint or "https://api.openai.com/v1",
            )
        case "groq":
            return OpenAIProvider(
                model=actual_model,
                api_key=api_key,
                api_endpoint="https://api.groq.com/openai/v1",
            )
        case "custom":
            return OpenAIProvider(
                model=actual_model,
                api_key=api_key,
                api_endpoint=api_endpoint or "http://localhost:11434/v1",
            )
        case "anthropic":
            try:
                from providers.anthropic_provider import AnthropicProvider
                return AnthropicProvider(model=actual_model, api_key=api_key)
            except ImportError:
                raise ImportError(
                    "Anthropic support requires: pip install opsentinel[anthropic]"
                )
        case _:
            raise ValueError(
                f"Unknown provider: {provider_type}. "
                f"Supported: gemini, openai, groq, custom, anthropic"
            )
