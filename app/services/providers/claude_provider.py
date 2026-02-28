"""Anthropic Claude LLM provider."""

from anthropic import AsyncAnthropic
from pydantic import BaseModel

from app.constants import DEFAULT_ANTHROPIC_MODEL, DEFAULT_MAX_TOKENS, DEFAULT_TEMPERATURE
from app.services.providers.base import LLMProvider


class ClaudeProvider(LLMProvider):
    """Review provider backed by the Anthropic Messages API.

    Uses ``output_config`` with ``json_schema`` for structured output
    enforcement. Claude requires an explicit ``max_tokens`` parameter
    on every request.
    """

    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_ANTHROPIC_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        """Call the Anthropic Messages API with structured output."""
        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
            "temperature": self.temperature,
        }
        if response_model is not None:
            kwargs["output_config"] = {
                "format": {
                    "type": "json_schema",
                    "schema": response_model.model_json_schema(),
                }
            }

        response = await self.client.messages.create(**kwargs)
        return response.content[0].text
