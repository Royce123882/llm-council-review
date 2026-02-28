"""Tests for the ReviewPipeline orchestration logic."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.constants import (
    NO_ISSUES_SUFFIX,
    STATUS_ALL_FAILED,
    STATUS_REVIEWING,
)
from app.models import ConsolidatedReview, ProviderReview, Severity
from app.services.pipeline import ReviewPipeline
from tests.conftest import make_comment

REPO = "owner/repo"
PR_NUMBER = 7
HEAD_SHA = "abc123"


def _make_settings(**overrides):
    """Create a mock Settings object with sensible defaults."""
    defaults = {
        "github_token": "ghp_fake",
        "openai_api_key": "sk-fake",
        "gemini_api_key": "",
        "anthropic_api_key": "sk-ant-fake",
        "openai_model": "gpt-4o",
        "gemini_model": "gemini-2.0-flash",
        "anthropic_model": "claude-opus-4-6",
        "consolidator_provider": "anthropic",
        "trigger_keyword": "@llm-council-review",
    }
    defaults.update(overrides)
    settings = MagicMock()
    for key, value in defaults.items():
        setattr(settings, key, value)
    return settings


def _make_provider_review(provider="openai", body="Missing null check", severity=Severity.CRITICAL):
    """Create a ProviderReview with one comment."""
    return ProviderReview(
        provider=provider,
        comments=[
            make_comment(body=body, severity=severity, provider=provider)
        ],
        summary=f"Review from {provider}",
    )


def _make_consolidated(comments=None, providers_used=None):
    """Create a ConsolidatedReview with defaults."""
    if comments is None:
        comments = [make_comment(provider="council")]
    return ConsolidatedReview(
        comments=comments,
        summary="One critical issue found.",
        providers_used=providers_used or ["openai"],
    )


@pytest.fixture
def mock_github():
    """Mock GitHubClient with all async methods."""
    client = AsyncMock()
    client.get_pull_request.return_value = {
        "title": "Fix null check",
        "body": "Adds null safety",
        "head": {"sha": HEAD_SHA},
    }
    client.get_pull_diff.return_value = "diff content"
    client.get_pull_files.return_value = [
        {
            "filename": "main.py",
            "patch": "@@ -1,3 +1,4 @@\n+    if x is None:",
            "status": "modified",
            "additions": 1,
            "deletions": 0,
        }
    ]
    client.post_issue_comment.return_value = {}
    client.create_pr_review.return_value = {}
    return client


@pytest.fixture
def mock_provider():
    """Mock LLM provider that returns a successful review."""
    provider = AsyncMock()
    provider.name = "openai"
    provider.review.return_value = _make_provider_review()
    return provider


@pytest.fixture
def pipeline(mock_github, mock_provider):
    """Create a ReviewPipeline with mocked dependencies."""
    settings = _make_settings()
    with patch("app.services.pipeline.GitHubClient", return_value=mock_github), \
         patch("app.services.pipeline.get_active_provider_names", return_value=["openai"]), \
         patch("app.services.pipeline.create_provider", return_value=mock_provider):
        p = ReviewPipeline(settings)
    p.github = mock_github
    return p


@pytest.mark.asyncio
async def test_run_posts_status_comment_first(pipeline, mock_github):
    """The pipeline should post a 'reviewing...' status comment before doing work."""
    with patch("app.services.pipeline.consolidate", new_callable=AsyncMock) as mock_consolidate:
        mock_consolidate.return_value = _make_consolidated()
        await pipeline.run(REPO, PR_NUMBER)

    # First call to post_issue_comment should be the status message
    first_call = mock_github.post_issue_comment.call_args_list[0]
    assert first_call.args == (REPO, PR_NUMBER, STATUS_REVIEWING)


@pytest.mark.asyncio
async def test_run_fetches_pr_data_in_parallel(pipeline, mock_github):
    """The pipeline should fetch PR metadata, diff, and files."""
    with patch("app.services.pipeline.consolidate", new_callable=AsyncMock) as mock_consolidate:
        mock_consolidate.return_value = _make_consolidated()
        await pipeline.run(REPO, PR_NUMBER)

    mock_github.get_pull_request.assert_called_once_with(REPO, PR_NUMBER)
    mock_github.get_pull_diff.assert_called_once_with(REPO, PR_NUMBER)
    mock_github.get_pull_files.assert_called_once_with(REPO, PR_NUMBER)


@pytest.mark.asyncio
async def test_run_posts_review_with_inline_comments(pipeline, mock_github):
    """When there are comments, a PR review with inline comments should be posted."""
    with patch("app.services.pipeline.consolidate", new_callable=AsyncMock) as mock_consolidate:
        mock_consolidate.return_value = _make_consolidated()
        await pipeline.run(REPO, PR_NUMBER)

    mock_github.create_pr_review.assert_called_once()
    call_args = mock_github.create_pr_review.call_args
    assert call_args.args[0] == REPO
    assert call_args.args[1] == PR_NUMBER
    assert call_args.args[2] == HEAD_SHA
    inline_comments = call_args.args[4]
    assert len(inline_comments) == 1
    assert inline_comments[0]["path"] == "main.py"
    assert inline_comments[0]["line"] == 10


@pytest.mark.asyncio
async def test_run_posts_issue_comment_when_no_inline_comments(pipeline, mock_github):
    """When consolidation produces no comments, post a simple issue comment instead."""
    with patch("app.services.pipeline.consolidate", new_callable=AsyncMock) as mock_consolidate:
        mock_consolidate.return_value = _make_consolidated(comments=[], providers_used=["openai"])
        await pipeline.run(REPO, PR_NUMBER)

    mock_github.create_pr_review.assert_not_called()
    # Second call (first is status message) should be the no-issues comment
    second_call = mock_github.post_issue_comment.call_args_list[1]
    assert NO_ISSUES_SUFFIX in second_call.args[2]


@pytest.mark.asyncio
async def test_run_handles_all_providers_failing(pipeline, mock_github):
    """When all providers fail, an error message should be posted."""
    for provider in pipeline.providers:
        provider.review.side_effect = RuntimeError("API down")

    await pipeline.run(REPO, PR_NUMBER)

    # Should post the "all failed" message
    calls = mock_github.post_issue_comment.call_args_list
    assert any(STATUS_ALL_FAILED in str(call) for call in calls)


@pytest.mark.asyncio
async def test_run_continues_with_partial_provider_results(pipeline, mock_github):
    """When some providers fail but at least one succeeds, the review proceeds."""
    failing_provider = AsyncMock()
    failing_provider.name = "gemini"
    failing_provider.review.side_effect = RuntimeError("API error")

    pipeline.providers.append(failing_provider)

    with patch("app.services.pipeline.consolidate", new_callable=AsyncMock) as mock_consolidate:
        mock_consolidate.return_value = _make_consolidated()
        await pipeline.run(REPO, PR_NUMBER)

    # Consolidate should still be called with the successful review
    mock_consolidate.assert_called_once()
    reviews_arg = mock_consolidate.call_args.args[0]
    assert len(reviews_arg) == 1


@pytest.mark.asyncio
async def test_run_posts_error_comment_on_pipeline_failure(pipeline, mock_github):
    """When the pipeline itself fails, an error comment should be posted to the PR."""
    mock_github.get_pull_request.side_effect = RuntimeError("GitHub API down")

    await pipeline.run(REPO, PR_NUMBER)

    # Should post an error comment (second call after status)
    calls = mock_github.post_issue_comment.call_args_list
    assert len(calls) >= 2
    error_call = calls[1]
    assert "failed" in error_call.args[2].lower() or "error" in error_call.args[2].lower()


@pytest.mark.asyncio
async def test_format_summary_includes_providers():
    """The summary should list the providers used."""
    settings = _make_settings()
    with patch("app.services.pipeline.GitHubClient"), \
         patch("app.services.pipeline.get_active_provider_names", return_value=["openai"]), \
         patch("app.services.pipeline.create_provider"):
        p = ReviewPipeline(settings)

    result = p._format_summary("All good.", ["openai", "gemini"])
    assert "openai" in result
    assert "gemini" in result
    assert "All good." in result


@pytest.mark.asyncio
async def test_fetch_pr_context_assembles_context(pipeline, mock_github):
    """_fetch_pr_context should combine API data into a PRContext."""
    context = await pipeline._fetch_pr_context(REPO, PR_NUMBER)

    assert context.repo_full_name == REPO
    assert context.pr_number == PR_NUMBER
    assert context.title == "Fix null check"
    assert context.head_sha == HEAD_SHA
    assert len(context.changed_files) == 1
    assert context.changed_files[0].filename == "main.py"


def test_init_providers_raises_when_none_configured():
    """Pipeline should raise ValueError if no providers have API keys."""
    settings = _make_settings(openai_api_key="", gemini_api_key="", anthropic_api_key="")
    with patch("app.services.pipeline.GitHubClient"), \
         patch("app.services.pipeline.get_active_provider_names", return_value=[]):
        with pytest.raises(ValueError, match="No LLM providers configured"):
            ReviewPipeline(settings)
