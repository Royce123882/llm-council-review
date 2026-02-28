"""Tests for the provider registry."""

import os
from unittest.mock import patch

import pytest

from app.config import Settings
from app.services.providers.openai_provider import OpenAIProvider
from app.services.providers.provider_registry import (
    create_provider,
    get_active_provider_names,
    get_provider_definitions,
)


def _make_settings(**overrides) -> Settings:
    """Create Settings with only the specified API keys enabled."""
    defaults = {
        "GITHUB_TOKEN": "ghp_fake",
        "OPENAI_API_KEY": "",
        "GEMINI_API_KEY": "",
        "ANTHROPIC_API_KEY": "sk-ant-fake",
        "CONSOLIDATOR_PROVIDER": "anthropic",
    }
    defaults.update(overrides)
    with patch.dict(os.environ, defaults, clear=False):
        return Settings()


def test_registry_contains_all_providers():
    """Registry should have entries for openai, gemini, and anthropic."""
    registry = get_provider_definitions()
    assert set(registry.keys()) == {"openai", "gemini", "anthropic"}


def test_get_active_provider_names_with_one_key():
    """Only providers with API keys should be returned."""
    settings = _make_settings()
    active = get_active_provider_names(settings)
    assert active == ["anthropic"]


def test_get_active_provider_names_with_all_keys():
    """All providers should be returned when all keys are set."""
    settings = _make_settings(
        OPENAI_API_KEY="sk-fake",
        GEMINI_API_KEY="AI-fake",
        ANTHROPIC_API_KEY="sk-ant-fake",
    )
    active = get_active_provider_names(settings)
    assert set(active) == {"openai", "gemini", "anthropic"}


def test_create_provider_returns_correct_type():
    """create_provider should return the correct provider class."""
    settings = _make_settings(OPENAI_API_KEY="sk-fake")
    provider = create_provider("openai", settings)
    assert isinstance(provider, OpenAIProvider)


def test_create_provider_raises_on_unknown_name():
    """An unknown provider name should raise ValueError."""
    settings = _make_settings()
    with pytest.raises(ValueError, match="Unknown provider"):
        create_provider("gpt5", settings)


def test_create_provider_raises_on_missing_key():
    """Creating a provider without its API key should raise ValueError."""
    settings = _make_settings()
    with pytest.raises(ValueError, match="requires"):
        create_provider("openai", settings)


def test_settings_validates_consolidator_key():
    """Settings should reject a consolidator whose API key is missing."""
    with pytest.raises(Exception, match="consolidator_provider"):
        _make_settings(
            ANTHROPIC_API_KEY="",
            OPENAI_API_KEY="sk-fake",
            CONSOLIDATOR_PROVIDER="anthropic",
        )
