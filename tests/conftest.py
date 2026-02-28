"""Shared test fixtures and factories."""

from app.models import ChangedFile, PRContext, ReviewComment, Severity
from app.services.providers.base import LLMProvider


class FakeLLM(LLMProvider):
    """Test double for any LLM provider.

    Stores a canned response and returns it from call_llm().
    Tracks all calls for assertion in tests.
    """

    name = "fake"

    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[tuple[str, str]] = []
        self.last_response_model = None

    async def call_llm(self, system_prompt: str, user_prompt: str, response_model=None) -> str:
        self.calls.append((system_prompt, user_prompt))
        self.last_response_model = response_model
        return self.response


def make_context(**overrides) -> PRContext:
    """Create a PRContext with sensible defaults for testing."""
    defaults = {
        "repo_full_name": "org/repo",
        "pr_number": 1,
        "title": "Fix bug",
        "description": "Fixes a null check issue",
        "diff": "diff --git a/main.py b/main.py\n+    if x is None:",
        "head_sha": "abc123",
        "changed_files": [
            ChangedFile(
                filename="main.py",
                patch="@@ -1,3 +1,4 @@\n+import os",
                status="modified",
                additions=1,
                deletions=0,
            ),
        ],
    }
    defaults.update(overrides)
    return PRContext(**defaults)


def make_comment(
    file_path: str = "main.py",
    line: int = 10,
    body: str = "Missing null check",
    severity: Severity = Severity.CRITICAL,
    provider: str = "openai",
) -> ReviewComment:
    """Create a ReviewComment with sensible defaults for testing."""
    return ReviewComment(
        file_path=file_path,
        line=line,
        body=body,
        severity=severity,
        provider=provider,
    )
