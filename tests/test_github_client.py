"""Tests for GitHubClient."""

from app.constants import GITHUB_ACCEPT_HEADER, GITHUB_API_BASE_URL
from app.services.github.client import GitHubClient


def test_creates_client_with_token():
    """The token should be stored for later use in headers."""
    client = GitHubClient("ghp_fake123")
    assert client._token == "ghp_fake123"


def test_lazy_client_creation():
    """Calling _ensure_client without entering the context manager should create a client."""
    gh = GitHubClient("ghp_test")
    assert gh._client is None
    http_client = gh._ensure_client()
    assert http_client is not None
    # Calling again returns the same instance
    assert gh._ensure_client() is http_client


def test_client_base_url():
    """The lazy-created httpx client should use the GitHub API base URL."""
    gh = GitHubClient("ghp_test")
    http_client = gh._ensure_client()
    assert str(http_client.base_url).rstrip("/") == GITHUB_API_BASE_URL


def test_client_default_headers_include_token():
    """The default headers should include the Authorization token."""
    gh = GitHubClient("ghp_test")
    http_client = gh._ensure_client()
    assert http_client.headers["Authorization"] == "token ghp_test"
    assert http_client.headers["Accept"] == GITHUB_ACCEPT_HEADER
