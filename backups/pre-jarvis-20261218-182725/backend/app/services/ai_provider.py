"""Optional online AI providers; credentials stay out of logs."""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.core.config import DEFAULT_AI_MODELS, Settings

log = logging.getLogger("aven.ai")


ConversationHistory = Sequence[tuple[str, str]]


class AIProvider(Protocol):
    def generate(
        self, text: str, language: str, history: ConversationHistory = ()
    ) -> str: ...


class ProviderError(RuntimeError):
    """A provider failure with a safe, user-facing message."""


def _system_prompt(language: str) -> str:
    language_names = {"en": "English", "hi": "Hindi", "mr": "Marathi"}
    return (
        "You are Aven, a concise personal assistant. Use conversation history only "
        "to answer the current user. Reply in "
        f"{language_names.get(language, 'the language they used')}. Keep the answer brief. "
        "Never claim to have performed a computer action."
    )


def _response_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ProviderError("The AI provider returned an empty response.")
    return value.strip()


class OpenAICompatibleProvider:
    def __init__(self, api_key: str, model: str, base_url: str, timeout: int) -> None:
        parsed = urlparse(base_url)
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or (parsed.scheme != "https" and parsed.hostname not in local_hosts)
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("AI_BASE_URL must use HTTPS except for a local provider")
        self._api_key = api_key
        self._model = model
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._timeout = timeout

    def generate(
        self, text: str, language: str, history: ConversationHistory = ()
    ) -> str:
        messages = [{"role": "system", "content": _system_prompt(language)}]
        messages.extend({"role": role, "content": content} for role, content in history)
        messages.append({"role": "user", "content": text})
        payload = json.dumps({
            "model": self._model,
            "messages": messages,
            "max_tokens": 350,
            "stream": False,
        }).encode("utf-8")
        request = Request(
            self._url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            return _response_text(data["choices"][0]["message"]["content"])
        except ProviderError:
            raise
        except HTTPError as exc:
            log.warning("AI provider returned HTTP status %s", exc.code)
            raise ProviderError("Online AI is unavailable right now.") from exc
        except (URLError, TimeoutError, OSError):
            log.warning("AI provider request failed or timed out")
            raise ProviderError("Online AI could not be reached. Please try again.") from None
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
            log.warning("AI provider returned an invalid response")
            raise ProviderError("Online AI returned an unreadable response.") from None


class GeminiProvider:
    def __init__(
        self, api_key: str, model: str, timeout: int, client: Any | None = None
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = client
        self._api_errors: tuple[type[BaseException], ...] = ()

    def generate(
        self, text: str, language: str, history: ConversationHistory = ()
    ) -> str:
        if self._client is None:
            try:
                from google import genai
                from google.genai import types
                from google.genai.errors import APIError
            except ImportError as exc:
                raise ProviderError(
                    "Gemini support is not installed. Install backend requirements."
                ) from exc
            self._api_errors = (APIError,)
            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=self._timeout * 1000),
            )

        contents = [
            {
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": content}],
            }
            for role, content in history
        ]
        contents.append({"role": "user", "parts": [{"text": text}]})
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=contents,
                config={
                    "system_instruction": _system_prompt(language),
                    "max_output_tokens": 350,
                },
            )
            return _response_text(response.text)
        except ProviderError:
            raise
        except (TimeoutError, OSError):
            log.warning("Gemini request failed or timed out")
            raise ProviderError("Online AI could not be reached. Please try again.") from None
        except self._api_errors:
            log.warning("Gemini provider returned an API error")
            raise ProviderError("Online AI is unavailable right now.") from None


class ClaudeProvider:
    def __init__(
        self, api_key: str, model: str, timeout: int, client: Any | None = None
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = client
        self._api_errors: tuple[type[BaseException], ...] = ()

    def generate(
        self, text: str, language: str, history: ConversationHistory = ()
    ) -> str:
        if self._client is None:
            try:
                from anthropic import APIError, Anthropic
            except ImportError as exc:
                raise ProviderError(
                    "Claude support is not installed. Install backend requirements."
                ) from exc
            self._api_errors = (APIError,)
            self._client = Anthropic(api_key=self._api_key, timeout=self._timeout)

        messages = [{"role": role, "content": content} for role, content in history]
        messages.append({"role": "user", "content": text})
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=350,
                system=_system_prompt(language),
                messages=messages,
            )
            text_blocks = [
                block.text for block in response.content
                if getattr(block, "type", None) == "text"
                and isinstance(getattr(block, "text", None), str)
            ]
            return _response_text("\n".join(text_blocks))
        except ProviderError:
            raise
        except (TimeoutError, OSError):
            log.warning("Claude request failed or timed out")
            raise ProviderError("Online AI could not be reached. Please try again.") from None
        except self._api_errors:
            log.warning("Claude provider returned an API error")
            raise ProviderError("Online AI is unavailable right now.") from None


def configured_provider(settings: Settings) -> AIProvider | None:
    if not settings.ai_api_key:
        return None
    model = settings.ai_model or DEFAULT_AI_MODELS.get(settings.ai_provider, "")
    if settings.ai_provider == "openai":
        return OpenAICompatibleProvider(
            settings.ai_api_key, model, settings.ai_base_url, settings.ai_timeout_seconds
        )
    if settings.ai_provider == "gemini":
        return GeminiProvider(settings.ai_api_key, model, settings.ai_timeout_seconds)
    if settings.ai_provider in {"claude", "anthropic"}:
        return ClaudeProvider(settings.ai_api_key, model, settings.ai_timeout_seconds)
    return None


def provider_status(settings: Settings) -> str:
    if not settings.ai_provider:
        return "Offline fallback (AI_PROVIDER is not configured)"
    if settings.ai_provider not in {"openai", "gemini", "claude", "anthropic"}:
        return f"Unsupported provider: {settings.ai_provider}"
    if not settings.ai_api_key:
        return "Not configured (AI_API_KEY is missing)"
    model = settings.ai_model or DEFAULT_AI_MODELS[settings.ai_provider]
    return f"Configured ({settings.ai_provider}, {model})"