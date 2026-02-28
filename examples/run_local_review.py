#!/usr/bin/env python3
"""Run an LLM council review locally against a GitHub PR.

This script lets you test the review pipeline without GitHub Actions.
It fetches the PR diff from GitHub, sends it to your configured LLM
providers, consolidates the results, and prints them to stdout instead
of posting to GitHub.

Usage:
    # Set API keys in your environment or .env file
    export GITHUB_TOKEN=ghp_...
    export ANTHROPIC_API_KEY=sk-ant-...

    # Review a PR
    python examples/run_local_review.py owner/repo 42

    # Use all three providers
    export OPENAI_API_KEY=sk-...
    export GEMINI_API_KEY=AI...
    python examples/run_local_review.py owner/repo 42

    # Override settings
    python examples/run_local_review.py owner/repo 42 --temperature 0.5 --max-tokens 8192
"""

import argparse
import asyncio
import logging
import os
import sys

# Allow running from the repo root without installing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import Settings
from app.models import ChangedFile, PRContext
from app.models.review import Severity
from app.services.consolidator import consolidate
from app.services.github.client import GitHubClient
from app.services.providers.provider_registry import create_provider, get_active_provider_names

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

SEVERITY_EMOJI = {
    Severity.CRITICAL: "🔴",
    Severity.WARNING: "🟡",
    Severity.SUGGESTION: "🔵",
    Severity.NITPICK: "⚪",
}


async def run_local_review(repo: str, pr_number: int, settings: Settings) -> None:
    """Run the review pipeline and print results to stdout."""
    github = GitHubClient(settings.github_token)

    try:
        # Fetch PR data
        print(f"\n📥 Fetching PR #{pr_number} from {repo}...")
        pr_data, pr_diff, changed_files = await asyncio.gather(
            github.get_pull_request(repo, pr_number),
            github.get_pull_diff(repo, pr_number),
            github.get_pull_files(repo, pr_number),
        )

        pr_title = pr_data.get("title", "")
        print(f"   Title: {pr_title}")
        print(f"   Files changed: {len(changed_files)}")

        # Build context
        context = PRContext(
            repo_full_name=repo,
            pr_number=pr_number,
            title=pr_title,
            description=pr_data.get("body", "") or "",
            diff=pr_diff,
            head_sha=pr_data["head"]["sha"],
            changed_files=[
                ChangedFile(
                    filename=file_info["filename"],
                    patch=file_info.get("patch", ""),
                    status=file_info["status"],
                    additions=file_info["additions"],
                    deletions=file_info["deletions"],
                )
                for file_info in changed_files
            ],
        )

        # Run providers
        active_providers = get_active_provider_names(settings)
        print(f"\n🤖 Sending to {len(active_providers)} provider(s): {', '.join(active_providers)}")

        providers = [create_provider(name, settings) for name in active_providers]
        results = await asyncio.gather(
            *[provider.review(context) for provider in providers],
            return_exceptions=True,
        )

        successful_reviews = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"   ❌ {active_providers[i]} failed: {result}")
            else:
                print(f"   ✅ {active_providers[i]}: {len(result.comments)} comments")
                successful_reviews.append(result)

        if not successful_reviews:
            print("\n❌ All providers failed. No review to show.")
            return

        # Consolidate
        consolidator = create_provider(settings.consolidator_provider, settings)
        print(f"\n🔄 Consolidating with {settings.consolidator_provider}...")
        consolidated = await consolidate(successful_reviews, consolidator)

        # Print results
        print("\n" + "=" * 60)
        print("📋 LLM COUNCIL REVIEW")
        print("=" * 60)
        print(f"\nReviewed by: {', '.join(consolidated.providers_used)}")
        print(f"\n{consolidated.summary}")

        if consolidated.comments:
            print(f"\n--- {len(consolidated.comments)} comment(s) ---\n")
            for comment in consolidated.comments:
                emoji = SEVERITY_EMOJI.get(comment.severity, "")
                print(f"{emoji} [{comment.severity.upper()}] {comment.file_path}:{comment.line}")
                print(f"   {comment.body}\n")
        else:
            print("\n✨ No issues found.")

        print("=" * 60)

    finally:
        await github.close()


def main():
    parser = argparse.ArgumentParser(
        description="Run an LLM council review locally against a GitHub PR.",
    )
    parser.add_argument("repo", help="Repository in owner/repo format")
    parser.add_argument("pr_number", type=int, help="Pull request number")
    parser.add_argument("--temperature", type=float, help="LLM temperature (default: 0.2)")
    parser.add_argument("--max-tokens", type=int, help="Max response tokens (default: 4096)")
    args = parser.parse_args()

    # Apply CLI overrides as env vars (Settings reads from env)
    if args.temperature is not None:
        os.environ["TEMPERATURE"] = str(args.temperature)
    if args.max_tokens is not None:
        os.environ["MAX_TOKENS"] = str(args.max_tokens)

    try:
        settings = Settings()
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        print("\nMake sure you have set at least:")
        print("  GITHUB_TOKEN=ghp_...")
        print("  and one of: OPENAI_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY")
        sys.exit(1)

    active_providers = get_active_provider_names(settings)
    if not active_providers:
        print("❌ No LLM providers configured. Set at least one API key.")
        sys.exit(1)

    asyncio.run(run_local_review(args.repo, args.pr_number, settings))


if __name__ == "__main__":
    main()
