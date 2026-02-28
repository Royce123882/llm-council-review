"""OpenAI (GPT) LLM provider."""

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.constants import DEFAULT_MAX_TOKENS, DEFAULT_OPENAI_MODEL, DEFAULT_TEMPERATURE
from app.services.providers.base import LLMProvider


class OpenAIProvider(LLMProvider):
    """Review provider backed by the OpenAI Chat Completions API.

    Uses structured output via ``response_format`` with a JSON schema
    derived from the provided Pydantic model.
    """

    name = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_OPENAI_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        """Call the OpenAI Chat Completions API with structured output."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if response_model is not None:
            response = await self.client.chat.completions.parse(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_completion_tokens=self.max_tokens,
                response_format=response_model,
            )
        else:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_completion_tokens=self.max_tokens,
                response_format={"type": "json_object"},
            )

        return response.choices[0].message.content
