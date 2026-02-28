"""Async GitHub API client using token-based auth (GITHUB_TOKEN from Actions)."""

import logging
from types import TracebackType

import httpx

from app.constants import (
    GITHUB_ACCEPT_HEADER,
    GITHUB_API_BASE_URL,
    GITHUB_DIFF_ACCEPT_HEADER,
    GITHUB_FILES_PER_PAGE,
    GITHUB_REVIEW_EVENT,
)

logger = logging.getLogger(__name__)


class GitHubClient:
    """Async HTTP client for the GitHub REST API.

    Uses a bearer token provided by the GitHub Actions runtime. A single
    ``httpx.AsyncClient`` is reused across all requests for connection
    pooling and HTTP/2 multiplexing.

    Use as an async context manager::

        async with GitHubClient(token) as gh:
            pr = await gh.get_pull_request(repo, 1)
    """

    def __init__(self, token: str) -> None:
        self._token = token
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "GitHubClient":
        self._client = self._build_client()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_pull_request(self, repo: str, pr_number: int) -> dict:
        """Fetch PR metadata (title, description, head SHA, etc.)."""
        return await self._request_json("GET", f"/repos/{repo}/pulls/{pr_number}")

    async def get_pull_diff(self, repo: str, pr_number: int) -> str:
        """Fetch the raw unified diff for a PR.

        Overrides the Accept header to request the diff media type.
        """
        resp = await self._request(
            "GET",
            f"/repos/{repo}/pulls/{pr_number}",
            headers={"Accept": GITHUB_DIFF_ACCEPT_HEADER},
        )
        return resp.text

    async def get_pull_files(self, repo: str, pr_number: int) -> list[dict]:
        """Fetch the list of changed files with their patches."""
        return await self._request_json(
            "GET",
            f"/repos/{repo}/pulls/{pr_number}/files",
            params={"per_page": GITHUB_FILES_PER_PAGE},
        )

    async def create_pr_review(
        self,
        repo: str,
        pr_number: int,
        commit_id: str,
        body: str,
        comments: list[dict],
    ) -> dict:
        """Submit a full PR review with inline comments in one API call.

        Args:
            repo: Full repository name (owner/repo).
            pr_number: Pull request number.
            commit_id: SHA of the commit to attach comments to.
            body: Top-level review body (markdown).
            comments: List of dicts, each with keys: path, line, side, body.
        """
        return await self._request_json(
            "POST",
            f"/repos/{repo}/pulls/{pr_number}/reviews",
            json_data={
                "commit_id": commit_id,
                "body": body,
                "event": GITHUB_REVIEW_EVENT,
                "comments": comments,
            },
        )

    async def post_issue_comment(
        self, repo: str, pr_number: int, body: str
    ) -> dict:
        """Post a general comment on the PR (not tied to a specific line)."""
        return await self._request_json(
            "POST",
            f"/repos/{repo}/issues/{pr_number}/comments",
            json_data={"body": body},
        )

    def _ensure_client(self) -> httpx.AsyncClient:
        """Return the shared HTTP client, creating one lazily if needed.

        When the class is used without ``async with``, a client is
        created on the first call. Callers are responsible for calling
        ``close()`` or using the context manager to clean up.
        """
        if self._client is None:
            self._client = self._build_client()
        return self._client

    def _build_client(self) -> httpx.AsyncClient:
        """Construct a new HTTP client with shared headers."""
        return httpx.AsyncClient(
            base_url=GITHUB_API_BASE_URL,
            headers={
                "Authorization": f"token {self._token}",
                "Accept": GITHUB_ACCEPT_HEADER,
            },
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict | None = None,
        params: dict | None = None,
        json_data: dict | None = None,
    ) -> httpx.Response:
        """Execute an HTTP request and raise for HTTP errors."""
        client = self._ensure_client()
        resp = await client.request(
            method,
            path,
            headers=headers,
            params=params,
            json=json_data,
        )
        resp.raise_for_status()
        return resp

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        headers: dict | None = None,
        params: dict | None = None,
        json_data: dict | None = None,
    ) -> dict:
        """Execute an HTTP request and return the JSON payload."""
        resp = await self._request(
            method,
            path,
            headers=headers,
            params=params,
            json_data=json_data,
        )
        return resp.json()
