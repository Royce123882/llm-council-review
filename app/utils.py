"""Shared utility functions."""

import json
import logging

logger = logging.getLogger(__name__)


def parse_llm_json(raw_response: str, *, context: str = "") -> dict:
    """Parse a JSON response from an LLM, stripping markdown fences if needed.

    LLMs occasionally wrap valid JSON in ```json ... ``` markdown fences
    despite being told not to. This function handles that gracefully.

    Args:
        raw_response: The raw text returned by the LLM.
        context: Optional label (e.g. provider name) included in error
            messages to simplify debugging.

    Returns:
        The parsed JSON as a dict.

    Raises:
        json.JSONDecodeError: If the response is not valid JSON even after
            stripping markdown fences.
    """
    try:
        return json.loads(raw_response)
    except json.JSONDecodeError:
        cleaned = raw_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            label = f" ({context})" if context else ""
            logger.error(
                "Failed to parse LLM JSON response%s. Raw output:\n%s",
                label,
                raw_response[:500],
            )
            raise
