"""Deduplicates and merges review comments from multiple LLM providers."""

import logging

from app.models import ConsolidatedReview, ProviderReview, ReviewComment
from app.models.review import ConsolidatedReviewResponse
from app.prompts import CONSOLIDATOR_SYSTEM_PROMPT, CONSOLIDATOR_USER_PROMPT
from app.services.providers.base import LLMProvider
from app.utils import parse_llm_json

logger = logging.getLogger(__name__)


async def consolidate(
    provider_reviews: list[ProviderReview],
    consolidator_llm: LLMProvider,
) -> ConsolidatedReview:
    """Merge reviews from all providers into a single deduplicated review.

    When only one provider contributed, consolidation is skipped as an
    optimisation — the single provider's output is returned directly.
    For multiple providers the consolidator LLM identifies duplicates
    and keeps only unique findings, appending provider attribution tags
    when several providers flagged the same issue.

    Args:
        provider_reviews: Reviews collected from each LLM provider.
        consolidator_llm: The LLM used to perform deduplication.

    Returns:
        A consolidated review with unique comments and a merged summary.

    Raises:
        json.JSONDecodeError: If the consolidator LLM returns unparseable output.
    """
    providers_used = [review.provider for review in provider_reviews]

    if len(provider_reviews) == 1:
        return _single_provider_passthrough(provider_reviews[0], providers_used)

    user_prompt = _build_consolidator_prompt(provider_reviews)
    raw_response = await consolidator_llm.call_llm(
        CONSOLIDATOR_SYSTEM_PROMPT,
        user_prompt,
        response_model=ConsolidatedReviewResponse,
    )
    data = parse_llm_json(raw_response, context="consolidator")
    parsed = ConsolidatedReviewResponse.model_validate(data)

    comments = []
    for c in parsed.comments:
        body = c.body
        if c.providers_agreed and "[Flagged by:" not in body:
            body += f" [Flagged by: {', '.join(c.providers_agreed)}]"
        comments.append(
            ReviewComment(
                file_path=c.file_path,
                line=c.line,
                body=body,
                severity=c.severity,
                provider="council",
            )
        )

    return ConsolidatedReview(
        comments=comments,
        summary=parsed.summary,
        providers_used=providers_used,
    )


def _single_provider_passthrough(
    review: ProviderReview,
    providers_used: list[str],
) -> ConsolidatedReview:
    """Return the original review unchanged when only one provider contributed."""

    return ConsolidatedReview(
        comments=review.comments,
        summary=review.summary,
        providers_used=providers_used,
    )


def _build_consolidator_prompt(provider_reviews: list[ProviderReview]) -> str:
    """Render the consolidator user prompt from the provider reviews."""

    reviews_text = _format_reviews_for_prompt(provider_reviews)
    return CONSOLIDATOR_USER_PROMPT.format(
        count=len(provider_reviews),
        reviews=reviews_text,
    )


def _format_reviews_for_prompt(provider_reviews: list[ProviderReview]) -> str:
    """Format provider reviews as markdown to feed into the LLM prompt."""

    sections: list[str] = []
    for review in provider_reviews:
        section = f"\n## {review.provider.upper()} Review\n"
        section += f"Summary: {review.summary}\n\n"
        for comment in review.comments:
            section += (
                f"- [{comment.severity}] {comment.file_path}:{comment.line} | {comment.body}\n"
            )
        sections.append(section)

    return "".join(sections)
