from enum import StrEnum

from pydantic import BaseModel, Field


class Severity(StrEnum):
    """Impact level for a review comment.

    Using StrEnum so values serialize to plain strings in JSON and
    can be compared directly with string literals from LLM output.
    """

    CRITICAL = "critical"
    WARNING = "warning"
    SUGGESTION = "suggestion"
    NITPICK = "nitpick"


class ReviewComment(BaseModel):
    """A single inline review comment anchored to a file and line in the diff."""

    file_path: str = Field(description="Path to the file relative to the repo root")
    line: int = Field(description="Line number on the new (right) side of the diff")
    body: str = Field(description="The review comment text with actionable feedback")
    severity: Severity = Field(
        description="Impact level: critical, warning, suggestion, or nitpick"
    )
    provider: str = Field(description="Name of the LLM provider that generated this comment")


class ProviderReview(BaseModel):
    """Complete review output from a single LLM provider for one PR."""

    provider: str = Field(description="Name of the LLM provider (e.g. openai, anthropic, gemini)")
    comments: list[ReviewComment] = Field(description="Inline comments produced by this provider")
    summary: str = Field(description="Provider's overall assessment of the PR")


class ReviewCommentResponse(BaseModel):
    """LLM-facing review comment schema (no ``provider`` field — injected by code)."""

    file_path: str = Field(description="Path to the file relative to the repo root")
    line: int = Field(description="Line number on the new (right) side of the diff")
    body: str = Field(description="The review comment text with actionable feedback")
    severity: Severity = Field(
        default=Severity.SUGGESTION,
        description="Impact level: critical, warning, suggestion, or nitpick",
    )


class ReviewResponse(BaseModel):
    """LLM-facing schema for a full provider review response."""

    comments: list[ReviewCommentResponse] = Field(
        description="Inline comments produced by the reviewer"
    )
    summary: str = Field(description="Overall assessment of the PR")


class ConsolidatedCommentResponse(BaseModel):
    """LLM-facing consolidated comment schema with provider agreement tracking."""

    file_path: str = Field(description="Path to the file relative to the repo root")
    line: int = Field(description="Line number on the new (right) side of the diff")
    body: str = Field(description="The review comment text with actionable feedback")
    severity: Severity = Field(
        default=Severity.SUGGESTION,
        description="Impact level: critical, warning, suggestion, or nitpick",
    )
    providers_agreed: list[str] = Field(
        default_factory=list,
        description="Names of providers that flagged this same issue",
    )


class ConsolidatedReviewResponse(BaseModel):
    """LLM-facing schema for the consolidator's output."""

    comments: list[ConsolidatedCommentResponse] = Field(
        description="Unique comments after deduplication"
    )
    summary: str = Field(description="Combined overall assessment of the PR")


class ConsolidatedReview(BaseModel):
    """Deduplicated review merging findings from all providers into a single PR review."""

    comments: list[ReviewComment] = Field(
        description="Unique comments after deduplication across providers"
    )
    summary: str = Field(description="Combined overall assessment of the PR")
    providers_used: list[str] = Field(
        description="Names of providers whose reviews were consolidated"
    )
