"""Provider metadata and factory wiring."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.providers.base import LLMProvider
from app.services.providers.claude_provider import ClaudeProvider
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.openai_provider import OpenAIProvider


@dataclass(frozen=True)
class ProviderDefinition:
    """Configuration required to instantiate a provider."""

    api_key_attr: str
    model_attr: str
    factory: "type[LLMProvider]"


PROVIDER_DEFINITIONS: dict[str, ProviderDefinition] = {
    "openai": ProviderDefinition("openai_api_key", "openai_model", OpenAIProvider),
    "gemini": ProviderDefinition("gemini_api_key", "gemini_model", GeminiProvider),
    "anthropic": ProviderDefinition("anthropic_api_key", "anthropic_model", ClaudeProvider),
}
