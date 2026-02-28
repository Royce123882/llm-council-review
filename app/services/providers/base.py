"""Abstract base class for LLM review providers."""

import logging
from abc import ABC, abstractmethod

from pydantic import BaseModel

from app.models import PRContext, ProviderReview, ReviewComment
from app.models.review import ReviewResponse
from app.prompts import REVIEW_SYSTEM_PROMPT, REVIEW_USER_PROMPT
from app.utils import parse_llm_json

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Base class that all LLM review providers must extend.

    Each provider sends the PR diff to a specific LLM and returns
    structured review comments. Subclasses only need to implement
    ``call_llm()`` with the provider-specific SDK call.

    The ``review()`` template method handles prompt construction,
    JSON parsing, and model instantiation so that subclasses remain
    focused on the API transport layer.
    """

    name: str = "base"

    @abstractmethod
    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        """Send prompts to the LLM and return the raw text response.

        Args:
            system_prompt: Instructions defining the LLM's role and output format.
            user_prompt: The PR context and review request.
            response_model: Optional Pydantic model for structured output enforcement.

        Returns:
            Raw JSON string from the LLM.
        """
        ...

    async def review(self, context: PRContext) -> ProviderReview:
        """Run a full review: build prompt, call LLM, parse structured JSON response.

        This is the template method that orchestrates the review flow.
        Subclasses should not override this; override ``call_llm()`` instead.

        Raises:
            json.JSONDecodeError: If the LLM response cannot be parsed as JSON.
        """
        user_prompt = self.build_prompt(context)
        raw_response = await self.call_llm(
            REVIEW_SYSTEM_PROMPT, user_prompt, response_model=ReviewResponse,
        )

        data = parse_llm_json(raw_response, context=self.name)
        parsed = ReviewResponse.model_validate(data)

        comments = []
        for comment in parsed.comments:
            review_comment = ReviewComment(
                file_path=comment.file_path,
                line=comment.line,
                body=comment.body,
                severity=comment.severity,
                provider=self.name,
            )
            comments.append(review_comment)

        return ProviderReview(
            provider=self.name,
            comments=comments,
            summary=parsed.summary,
        )

    def build_prompt(self, context: PRContext) -> str:
        """Format PR context into the user prompt sent to the LLM.

        Iterates over changed files and includes each file's diff patch
        in a fenced code block. Files without patches (e.g. binary files)
        are skipped.
        """
        file_sections = []
        for changed_file in context.changed_files:
            if not changed_file.patch:
                continue
            header = f"### {changed_file.filename}"
            diff_block = f"```diff\n{changed_file.patch}\n```"
            file_sections.append(f"\n{header}\n{diff_block}\n")

        files_text = "".join(file_sections)

        return REVIEW_USER_PROMPT.format(
            title=context.title,
            description=context.description or "(no description)",
            changed_files=files_text,
        )
