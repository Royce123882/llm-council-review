"""Tests for the GitHub Action entrypoint."""

import json
import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.action_runner import main


def _write_event(tmp_path: Path, event: dict) -> str:
    """Write a fake GitHub event to a temp file and return the path."""
    event_file = tmp_path / "event.json"
    event_file.write_text(json.dumps(event))
    return str(event_file)


def _base_event(comment_body: str = "@llm-council-review review this") -> dict:
    """Return a minimal valid GitHub ``issue_comment`` event payload."""
    return {
        "action": "created",
        "issue": {
            "number": 42,
            "pull_request": {"url": "https://api.github.com/repos/org/repo/pulls/42"},
        },
        "comment": {"body": comment_body},
        "repository": {"full_name": "org/repo"},
    }


def test_exits_when_not_a_pr(tmp_path):
    """Events on issues (not PRs) should exit cleanly with code 0."""
    event = {
        "action": "created",
        "issue": {"number": 1},
        "comment": {"body": "@llm-council-review review"},
        "repository": {"full_name": "org/repo"},
    }
    event_path = _write_event(tmp_path, event)
    env = {
        "GITHUB_EVENT_PATH": event_path,
        "GITHUB_TOKEN": "ghp_fake",
        "ANTHROPIC_API_KEY": "sk-ant-fake",
    }
    with patch.dict(os.environ, env, clear=False):
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 0


def test_exits_when_trigger_keyword_missing(tmp_path):
    """Comments without the trigger keyword should exit cleanly."""
    event = _base_event(comment_body="just a normal comment")
    event_path = _write_event(tmp_path, event)
    env = {
        "GITHUB_EVENT_PATH": event_path,
        "GITHUB_TOKEN": "ghp_fake",
        "ANTHROPIC_API_KEY": "sk-ant-fake",
    }
    with patch.dict(os.environ, env, clear=False):
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 0


def test_exits_when_no_event_path():
    """Missing GITHUB_EVENT_PATH should exit with error code 1."""
    env = {"GITHUB_TOKEN": "ghp_fake", "ANTHROPIC_API_KEY": "sk-ant-fake"}
    with patch.dict(os.environ, env, clear=False):
        os.environ.pop("GITHUB_EVENT_PATH", None)
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1


@patch("app.action_runner.ReviewPipeline", autospec=True)
def test_runs_pipeline_on_valid_event(mock_pipeline_cls, tmp_path):
    """A valid PR comment with the trigger keyword should run the pipeline."""
    mock_instance = mock_pipeline_cls.return_value
    mock_instance.run = AsyncMock()

    event = _base_event()
    event_path = _write_event(tmp_path, event)
    env = {
        "GITHUB_EVENT_PATH": event_path,
        "GITHUB_TOKEN": "ghp_fake",
        "ANTHROPIC_API_KEY": "sk-ant-fake",
    }
    with patch.dict(os.environ, env, clear=False):
        main()

    mock_instance.run.assert_called_once_with("org/repo", 42)
