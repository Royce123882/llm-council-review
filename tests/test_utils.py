"""Tests for shared utility functions."""

import json

import pytest

from app.utils import parse_llm_json


def test_parses_valid_json():
    """Plain valid JSON should be parsed directly."""
    result = parse_llm_json('{"key": "value"}')
    assert result == {"key": "value"}


def test_strips_json_markdown_fences():
    """JSON wrapped in ```json ... ``` fences should be parsed."""
    raw = '```json\n{"key": "value"}\n```'
    result = parse_llm_json(raw)
    assert result == {"key": "value"}


def test_strips_plain_markdown_fences():
    """JSON wrapped in plain ``` ... ``` fences should be parsed."""
    raw = '```\n{"key": "value"}\n```'
    result = parse_llm_json(raw)
    assert result == {"key": "value"}


def test_raises_on_invalid_json():
    """Completely invalid input should raise JSONDecodeError."""
    with pytest.raises(json.JSONDecodeError):
        parse_llm_json("this is not json at all")


def test_context_included_in_error_log(caplog):
    """The context label should appear in log output on failure."""
    with pytest.raises(json.JSONDecodeError):
        parse_llm_json("bad input", context="test-provider")
    assert "test-provider" in caplog.text


def test_parses_json_with_surrounding_whitespace():
    """Leading/trailing whitespace around JSON should be tolerated."""
    raw = '  \n  {"key": "value"}  \n  '
    result = parse_llm_json(raw)
    assert result == {"key": "value"}
