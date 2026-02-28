"""Helpers for instantiating configured providers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.providers.base import LLMProvider
from app.services.providers.provider_definitions import (
    PROVIDER_DEFINITIONS,
    ProviderDefinition,
)

if TYPE_CHECKING:
    from app.config import Settings

def get_provider_names() -> list[str]:
    """Return the canonical provider names supported by the app."""
    return list(PROVIDER_DEFINITIONS)


def get_provider_definitions() -> dict[str, ProviderDefinition]:
    """Expose the provider definitions mapping."""
    return PROVIDER_DEFINITIONS


def get_active_provider_names(settings: "Settings") -> list[str]:
    """Return names of providers that have an API key configured."""
    registry = get_provider_definitions()
    return [
        name
        for name, definition in registry.items()
        if getattr(settings, definition.api_key_attr)
    ]


def create_provider(name: str, settings: "Settings") -> LLMProvider:
    """Instantiate a provider by name using values from settings."""
    registry = get_provider_definitions()
    definition = registry.get(name)
    if definition is None:
        valid = ", ".join(sorted(registry))
        raise ValueError(f"Unknown provider {name!r}. Valid providers: {valid}")

    api_key = getattr(settings, definition.api_key_attr)
    if not api_key:
        raise ValueError(
            f"Provider {name!r} requires {definition.api_key_attr} to be set."
        )

    model = getattr(settings, definition.model_attr)
    return definition.factory(
        api_key, model,
        temperature=settings.temperature,
        max_tokens=settings.max_tokens,
    )
