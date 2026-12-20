"""Thin Responses API adapter used by @llm.extract and @llm.outreach."""

from __future__ import annotations

import os
from typing import Any

from property_hunt.config import OpenAIConfig


def response_text(config: OpenAIConfig, *, system: str, user: str) -> str:
    """Call OpenAI Responses and return its text, raising RuntimeError on failure."""

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set")
    try:
        from openai import OpenAI, OpenAIError
    except ImportError as exc:
        raise RuntimeError("The openai package is not installed") from exc

    kwargs: dict[str, Any] = {
        "model": config.model,
        "instructions": system,
        "input": user,
    }
    if config.reasoning_effort:
        kwargs["reasoning"] = {"effort": config.reasoning_effort}

    try:
        response = OpenAI().responses.create(**kwargs)
    except OpenAIError as exc:
        raise RuntimeError(f"OpenAI request failed: {exc}") from exc
    output_text = getattr(response, "output_text", None)
    if not output_text:
        raise RuntimeError("OpenAI returned no text")
    return str(output_text)
