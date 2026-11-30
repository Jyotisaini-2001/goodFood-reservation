"""OpenAI-compatible chat client (Groq, OpenAI, local llama.cpp, etc.)."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx


class LLMError(RuntimeError):
    pass


GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"


def _config() -> tuple[str, str, str]:
    """Resolve key, base URL, and model.

    Explicit LLM_* wins. Otherwise a Gemini key (the one Cairn uses) talks to
    Google's OpenAI-compatible endpoint. Groq is the fallback when that is the
    only key present.
    """
    explicit_key = os.getenv("LLM_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    groq_key = os.getenv("GROQ_API_KEY")

    if explicit_key:
        api_key = explicit_key
        base_url = os.getenv("LLM_BASE_URL") or "https://api.groq.com/openai/v1"
        model = os.getenv("LLM_MODEL") or "llama-3.1-8b-instant"
    elif gemini_key:
        api_key = gemini_key
        base_url = os.getenv("LLM_BASE_URL") or GEMINI_OPENAI_BASE
        model = os.getenv("LLM_MODEL") or os.getenv("CAIRN_MODEL") or "gemini-flash-lite-latest"
    else:
        api_key = groq_key or ""
        base_url = os.getenv("LLM_BASE_URL") or "https://api.groq.com/openai/v1"
        model = os.getenv("LLM_MODEL") or "llama-3.1-8b-instant"

    return api_key, base_url.rstrip("/"), model


class ChatLLM:
    """Minimal chat + tools client. No LangChain."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        env_key, env_base, env_model = _config()
        self.api_key = api_key if api_key is not None else env_key
        self.base_url = (base_url or env_base).rstrip("/")
        self.model = model or env_model
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = "auto",
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise LLMError(
                "No model key found. Set GEMINI_API_KEY (same key as Cairn), "
                "GROQ_API_KEY, or LLM_API_KEY in .env."
            )

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            if tool_choice is not None:
                payload["tool_choice"] = tool_choice

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise LLMError(f"LLM HTTP {resp.status_code}: {resp.text[:500]}")
            data = resp.json()

        try:
            return data["choices"][0]["message"]
        except (KeyError, IndexError) as e:
            raise LLMError(f"Unexpected LLM response: {json.dumps(data)[:500]}") from e
