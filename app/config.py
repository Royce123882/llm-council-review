from __future__ import annotations

from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings

from app.constants import (
    DEFAULT_ANTHROPIC_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_MAX_TOKENS,
    DEFAULT_OPENAI_MODEL,
    DEFAULT_TEMPERATURE,
)
from app.services.providers.provider_definitions import PROVIDER_DEFINITIONS
from app.services.providers.provider_registry import get_active_provider_names


class Settings(BaseSettings):
    """Configuration loaded from environment variables or GitHub Action inputs.

    At least one LLM provider API key must be set. The
    ``consolidator_provider`` must name a provider whose key is also set.
    """

    # Token provided by GitHub Actions runtime
    github_token: str

    # LLM provider API keys (all optional individually, at least one required)
    openai_api_key: str = ""
    gemini_api_key: str = ""
    anthropic_api_key: str = ""

    # Model overrides (sensible defaults)
    openai_model: str = DEFAULT_OPENAI_MODEL
    gemini_model: str = DEFAULT_GEMINI_MODEL
    anthropic_model: str = DEFAULT_ANTHROPIC_MODEL

    # LLM parameters
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int = DEFAULT_MAX_TOKENS

    # Which LLM to use for consolidation
    consolidator_provider: Literal["openai", "gemini", "anthropic"] = "anthropic"

    # Trigger keyword in PR comments
    trigger_keyword: str = "@llm-council-review"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def active_providers(self) -> list[str]:
        """Return names of providers that have API keys configured."""
        return get_active_provider_names(self)

    @model_validator(mode="after")
    def _validate_consolidator_has_key(self) -> "Settings":
        """Ensure the chosen consolidator provider has its API key set."""
        entry = PROVIDER_DEFINITIONS.get(self.consolidator_provider)
        if entry and not getattr(self, entry.api_key_attr):
            raise ValueError(
                f"consolidator_provider is {self.consolidator_provider!r} but "
                f"{entry.api_key_attr} is not set."
            )
        return self
