"""Google Gemini LLM provider."""

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.constants import DEFAULT_GEMINI_MODEL, DEFAULT_MAX_TOKENS, DEFAULT_TEMPERATURE
from app.services.providers.base import LLMProvider


class GeminiProvider(LLMProvider):
    """Review provider backed by the Google Gemini API.

    Uses ``response_json_schema`` for structured output with schema
    enforcement alongside ``response_mime_type="application/json"``.
    """

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_GEMINI_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        """Call the Gemini content generation API with structured output."""
        config_kwargs: dict = {
            "system_instruction": system_prompt,
            "temperature": self.temperature,
            "max_output_tokens": self.max_tokens,
            "response_mime_type": "application/json",
        }
        if response_model is not None:
            config_kwargs["response_json_schema"] = response_model.model_json_schema()

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return response.text
