"""Orchestrates the end-to-end PR review pipeline."""

import asyncio
import logging

from app.config import Settings
from app.constants import (
    BOT_NAME,
    GITHUB_DIFF_SIDE,
    NO_ISSUES_SUFFIX,
    REVIEW_HEADER_TEMPLATE,
    SEVERITY_EMOJI,
    STATUS_ALL_FAILED,
    STATUS_ERROR_TEMPLATE,
    STATUS_REVIEWING,
)
from app.models import ChangedFile, PRContext
from app.services.consolidator import consolidate
from app.services.github.client import GitHubClient
from app.services.providers.base import LLMProvider
from app.services.providers.provider_registry import (
    create_provider,
    get_active_provider_names,
)

logger = logging.getLogger(__name__)


class ReviewPipeline:
    """Orchestrates the full review flow.

    1. Post a status comment so the user knows the review started.
    2. Fetch PR context from GitHub (metadata, diff, files — in parallel).
    3. Fan out to all configured LLM providers in parallel.
    4. Consolidate (deduplicate) comments across providers.
    5. Post one clean review on the PR with inline comments.

    Provider failures are handled gracefully: if some providers fail
    but at least one succeeds, the review proceeds with partial results.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.github = GitHubClient(settings.github_token)
        self.providers = self._init_providers()
        self.consolidator_llm = self._init_consolidator()

    async def run(self, repo: str, pr_number: int) -> None:
        """Execute the full review pipeline.

        Posts a status comment, fetches PR data, fans out to providers,
        consolidates results, and posts the final review. On failure,
        an error comment is posted to the PR so the user is informed.
        """
        try:
            # Post a status comment so the user knows it started
            await self.github.post_issue_comment(repo, pr_number, STATUS_REVIEWING)

            # 1. Fetch PR context (includes head_sha for posting reviews)
            context = await self._fetch_pr_context(repo, pr_number)

            # 2. Fan out to all providers in parallel
            provider_names = [provider.name for provider in self.providers]
            logger.info("Sending PR to %d providers: %s", len(self.providers), provider_names)

            results = await asyncio.gather(
                *[provider.review(context) for provider in self.providers],
                return_exceptions=True,
            )

            # Filter out failures
            successful_reviews = []
            for result in results:
                if isinstance(result, Exception):
                    logger.error("Provider failed: %s", result)
                else:
                    successful_reviews.append(result)

            if not successful_reviews:
                await self.github.post_issue_comment(repo, pr_number, STATUS_ALL_FAILED)
                return

            # 3. Consolidate (deduplicate)
            consolidated = await consolidate(successful_reviews, self.consolidator_llm)

            # 4. Post the review to GitHub (head_sha from context, no extra API call)
            inline_comments = []
            for comment in consolidated.comments:
                emoji = SEVERITY_EMOJI.get(comment.severity, "")
                inline_comments.append(
                    {
                        "path": comment.file_path,
                        "line": comment.line,
                        "side": GITHUB_DIFF_SIDE,
                        "body": f"{emoji} **{comment.severity.upper()}**: {comment.body}",
                    }
                )

            summary_body = self._format_summary(
                consolidated.summary, consolidated.providers_used
            )

            if inline_comments:
                await self.github.create_pr_review(
                    repo, pr_number, context.head_sha, summary_body, inline_comments,
                )
            else:
                await self.github.post_issue_comment(
                    repo, pr_number, summary_body + NO_ISSUES_SUFFIX,
                )

            logger.info(
                "Review posted for %s#%d: %d comments",
                repo, pr_number, len(consolidated.comments),
            )

        except Exception as exc:
            logger.exception("Pipeline failed for %s#%d: %s", repo, pr_number, exc)
            try:
                await self.github.post_issue_comment(
                    repo, pr_number, STATUS_ERROR_TEMPLATE.format(exc),
                )
            except Exception:
                logger.exception("Failed to post error comment")

    def _init_providers(self) -> list[LLMProvider]:
        """Create an instance of every provider that has an API key configured.

        Raises:
            ValueError: If no providers have API keys configured.
        """
        active_names = get_active_provider_names(self.settings)
        if not active_names:
            raise ValueError("No LLM providers configured. Set at least one API key.")

        return [create_provider(name, self.settings) for name in active_names]

    def _init_consolidator(self) -> LLMProvider:
        """Create the LLM instance used for the deduplication step.

        The chosen provider is validated at Settings construction time,
        so we can assume its API key is present here.
        """
        return create_provider(self.settings.consolidator_provider, self.settings)

    async def _fetch_pr_context(self, repo: str, pr_number: int) -> PRContext:
        """Gather all PR data from GitHub in parallel.

        Makes three concurrent requests for PR metadata, the unified diff,
        and the per-file change list, then assembles them into a single
        immutable ``PRContext``.
        """
        pr_data, diff, files = await asyncio.gather(
            self.github.get_pull_request(repo, pr_number),
            self.github.get_pull_diff(repo, pr_number),
            self.github.get_pull_files(repo, pr_number),
        )

        return PRContext(
            repo_full_name=repo,
            pr_number=pr_number,
            title=pr_data.get("title", ""),
            description=pr_data.get("body", "") or "",
            diff=diff,
            head_sha=pr_data["head"]["sha"],
            changed_files=[
                ChangedFile(
                    filename=file_info["filename"],
                    patch=file_info.get("patch", ""),
                    status=file_info["status"],
                    additions=file_info["additions"],
                    deletions=file_info["deletions"],
                )
                for file_info in files
            ],
        )

    def _format_summary(self, summary: str, providers_used: list[str]) -> str:
        """Format the top-level review body posted on the PR."""
        provider_list = ", ".join(providers_used)
        return REVIEW_HEADER_TEMPLATE.format(
            bot_name=BOT_NAME,
            providers=provider_list,
            summary=summary,
        )
