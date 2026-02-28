"""Tests for the LLMProvider base class."""

import json

import pytest

from app.models import ChangedFile, Severity
from app.models.review import ReviewResponse
from tests.conftest import FakeLLM, make_context


def test_build_prompt_includes_file_diff():
    """build_prompt should include the file's patch in the output."""
    provider = FakeLLM("{}")
    context = make_context()
    prompt = provider.build_prompt(context)
    assert "main.py" in prompt
    assert "+import os" in prompt


def test_build_prompt_skips_files_without_patches():
    """Files with empty patches (e.g. binary files) should be excluded."""
    provider = FakeLLM("{}")
    context = make_context()
    context.changed_files.append(
        ChangedFile(
            filename="image.png",
            patch="",
            status="added",
            additions=0,
            deletions=0,
        )
    )
    prompt = provider.build_prompt(context)
    assert "image.png" not in prompt


def test_build_prompt_uses_placeholder_for_empty_description():
    """An empty description should be replaced with a placeholder."""
    provider = FakeLLM("{}")
    context = make_context()
    context.description = ""
    prompt = provider.build_prompt(context)
    assert "(no description)" in prompt


@pytest.mark.asyncio
async def test_review_parses_valid_response():
    """review() should parse a valid JSON response into a ProviderReview."""
    response = json.dumps({
        "comments": [
            {
                "file_path": "main.py",
                "line": 5,
                "body": "Missing import guard.",
                "severity": "warning",
            }
        ],
        "summary": "Minor issue found.",
    })

    provider = FakeLLM(response)
    result = await provider.review(make_context())

    assert result.provider == "fake"
    assert len(result.comments) == 1
    assert result.comments[0].severity == Severity.WARNING
    assert result.comments[0].provider == "fake"
    assert result.summary == "Minor issue found."


@pytest.mark.asyncio
async def test_review_handles_markdown_fenced_response():
    """review() should handle JSON wrapped in markdown fences."""
    response = '```json\n{"comments": [], "summary": "Looks good."}\n```'
    provider = FakeLLM(response)
    result = await provider.review(make_context())

    assert len(result.comments) == 0
    assert result.summary == "Looks good."


@pytest.mark.asyncio
async def test_review_defaults_severity_to_suggestion():
    """Comments without a severity should default to 'suggestion'."""
    response = json.dumps({
        "comments": [
            {"file_path": "main.py", "line": 1, "body": "Consider renaming."}
        ],
        "summary": "",
    })

    provider = FakeLLM(response)
    result = await provider.review(make_context())

    assert result.comments[0].severity == Severity.SUGGESTION


@pytest.mark.asyncio
async def test_review_passes_response_model_to_call_llm():
    """review() should pass ReviewResponse as the response_model to call_llm."""
    provider = FakeLLM(json.dumps({"comments": [], "summary": "ok"}))
    await provider.review(make_context())
    assert provider.last_response_model is ReviewResponse
