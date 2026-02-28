"""Tests for the consolidator deduplication logic."""

import json

import pytest

from app.models import ProviderReview
from app.models.review import ConsolidatedReviewResponse
from app.services.consolidator import consolidate
from tests.conftest import FakeLLM, make_comment


@pytest.mark.asyncio
async def test_single_provider_skips_consolidation():
    """When only one provider is used, the consolidator LLM is not called."""
    review = ProviderReview(
        provider="openai",
        comments=[make_comment()],
        summary="Looks okay but has a null issue.",
    )

    fake_llm = FakeLLM("{}")
    result = await consolidate([review], fake_llm)

    assert len(result.comments) == 1
    assert result.comments[0].body == "Missing null check"
    assert result.providers_used == ["openai"]
    assert len(fake_llm.calls) == 0


@pytest.mark.asyncio
async def test_multiple_providers_calls_consolidator():
    """When multiple providers are used, the consolidator LLM is called."""
    reviews = [
        ProviderReview(
            provider="openai",
            comments=[make_comment(provider="openai")],
            summary="Has a null issue.",
        ),
        ProviderReview(
            provider="gemini",
            comments=[
                make_comment(body="Possible NullPointerException", provider="gemini")
            ],
            summary="Null safety concern.",
        ),
    ]

    consolidated_response = """{
        "comments": [
            {
                "file_path": "main.py",
                "line": 10,
                "body": "Missing null check on this value.",
                "severity": "critical",
                "providers_agreed": ["openai", "gemini"]
            }
        ],
        "summary": "One critical null safety issue found by both reviewers."
    }"""

    fake_llm = FakeLLM(consolidated_response)
    result = await consolidate(reviews, fake_llm)

    assert len(result.comments) == 1
    assert "openai" in result.comments[0].body
    assert "gemini" in result.comments[0].body
    assert result.providers_used == ["openai", "gemini"]
    assert len(fake_llm.calls) == 1


@pytest.mark.asyncio
async def test_consolidator_handles_markdown_fenced_json():
    """The consolidator should handle JSON wrapped in markdown fences."""
    reviews = [
        ProviderReview(
            provider="openai",
            comments=[make_comment(provider="openai")],
            summary="Issue found.",
        ),
        ProviderReview(
            provider="anthropic",
            comments=[make_comment(body="Same issue", provider="anthropic")],
            summary="Same issue found.",
        ),
    ]

    fenced_response = '```json\n{"comments": [], "summary": "All good."}\n```'

    fake_llm = FakeLLM(fenced_response)
    result = await consolidate(reviews, fake_llm)

    assert len(result.comments) == 0
    assert result.summary == "All good."


@pytest.mark.asyncio
async def test_consolidator_preserves_attribution_when_already_present():
    """If the LLM already added a [Flagged by:] tag, don't duplicate it."""
    reviews = [
        ProviderReview(
            provider="openai",
            comments=[make_comment(provider="openai")],
            summary="Issue.",
        ),
        ProviderReview(
            provider="gemini",
            comments=[make_comment(provider="gemini")],
            summary="Same issue.",
        ),
    ]

    response_with_attribution = """{
        "comments": [
            {
                "file_path": "main.py",
                "line": 10,
                "body": "Null check needed. [Flagged by: openai, gemini]",
                "severity": "critical",
                "providers_agreed": ["openai", "gemini"]
            }
        ],
        "summary": "Critical issue."
    }"""

    fake_llm = FakeLLM(response_with_attribution)
    result = await consolidate(reviews, fake_llm)

    # Should NOT have a double [Flagged by:] tag
    assert result.comments[0].body.count("[Flagged by:") == 1


@pytest.mark.asyncio
async def test_consolidate_passes_response_model_to_call_llm():
    """consolidate() should pass ConsolidatedReviewResponse as response_model."""
    reviews = [
        ProviderReview(provider="openai", comments=[make_comment()], summary="s1"),
        ProviderReview(provider="gemini", comments=[make_comment()], summary="s2"),
    ]
    fake_llm = FakeLLM(json.dumps({"comments": [], "summary": "ok"}))
    await consolidate(reviews, fake_llm)
    assert fake_llm.last_response_model is ConsolidatedReviewResponse
