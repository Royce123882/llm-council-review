"""
Entrypoint for running as a GitHub Action.
Reads the event from GITHUB_EVENT_PATH, checks the trigger,
and runs the review pipeline using GITHUB_TOKEN auth.
"""

import asyncio
import json
import logging
import os
import sys

from app.config import Settings
from app.services.pipeline import ReviewPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        logger.error("GITHUB_EVENT_PATH not set. Are you running inside GitHub Actions?")
        sys.exit(1)

    with open(event_path) as f:
        event = json.load(f)

    settings = Settings()

    # Only act on PR comments (issues and PRs share the comment endpoint)
    if "pull_request" not in event.get("issue", {}):
        logger.info("Event is not on a pull request. Skipping.")
        sys.exit(0)

    comment_body = event.get("comment", {}).get("body", "")
    if settings.trigger_keyword.lower() not in comment_body.lower():
        logger.info("Trigger keyword not found in comment. Skipping.")
        sys.exit(0)

    repo = event["repository"]["full_name"]
    pr_number = event["issue"]["number"]

    logger.info(f"Triggered review for {repo}#{pr_number}")

    pipeline = ReviewPipeline(settings)
    asyncio.run(pipeline.run(repo, pr_number))


if __name__ == "__main__":
    main()
