from pydantic import BaseModel, Field


class ChangedFile(BaseModel):
    """Metadata and patch for a single file changed in a PR."""

    filename: str = Field(description="Path to the file relative to the repo root")
    patch: str = Field(default="", description="Unified diff patch for this file")
    status: str = Field(description="Change type: added, removed, modified, renamed, etc.")
    additions: int = Field(description="Number of lines added")
    deletions: int = Field(description="Number of lines deleted")


class PRContext(BaseModel):
    """Immutable snapshot of all PR data needed to run a review.

    Assembled from multiple GitHub API responses (PR metadata, diff,
    and per-file change details) into a single object that is passed
    to every LLM provider.
    """

    repo_full_name: str = Field(description="Full repository name in owner/repo format")
    pr_number: int = Field(description="Pull request number")
    title: str = Field(description="PR title as written by the author")
    description: str = Field(description="PR body/description, may be empty")
    diff: str = Field(description="Full unified diff of all changes in the PR")
    head_sha: str = Field(description="SHA of the head commit for posting reviews")
    changed_files: list[ChangedFile] = Field(
        description="Per-file change details including filename, patch, and stats"
    )
