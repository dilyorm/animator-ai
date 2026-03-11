"""Gemini client wrapper — shared LLM interface."""

from __future__ import annotations
import asyncio
import logging
from typing import Any

from google import genai
from google.genai import types

from api.config import settings

logger = logging.getLogger(__name__)

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Get or create a singleton Gemini client."""
    global _client
    if _client is None:
        api_key = settings.gemini_api_key
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file or set the environment variable:\n"
                "  GEMINI_API_KEY=your_key_here"
            )
        _client = genai.Client(api_key=api_key)
    return _client


async def generate_text(
    prompt: str,
    system_instruction: str = "",
    model: str | None = None,
    temperature: float = 0.7,
    max_output_tokens: int = 8192,
) -> str:
    """Generate text with Gemini (async wrapper around sync call)."""
    client = get_client()
    model_name = model or settings.gemini_model

    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )

    if system_instruction:
        config.system_instruction = system_instruction

    try:
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=model_name,
            contents=prompt,
            config=config,
        )
        return response.text or ""
    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        raise


async def generate_json(
    prompt: str,
    system_instruction: str = "",
    model: str | None = None,
    temperature: float = 0.4,
    max_output_tokens: int = 8192,
    response_schema: dict[str, Any] | None = None,
) -> str:
    """Generate structured JSON output with Gemini."""
    client = get_client()
    model_name = model or settings.gemini_model

    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        response_mime_type="application/json",
    )

    if system_instruction:
        config.system_instruction = system_instruction

    if response_schema:
        config.response_schema = response_schema

    try:
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=model_name,
            contents=prompt,
            config=config,
        )
        return response.text or "{}"
    except Exception as e:
        logger.error(f"Gemini JSON API error: {e}")
        raise
