import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings
from app.services.ai_provider import (
    ClaudeProvider,
    GeminiProvider,
    OpenAICompatibleProvider,
    ProviderError,
    configured_provider,
    provider_status,
)


class AIProviderTests(unittest.TestCase):
    def test_provider_is_disabled_without_both_provider_and_key(self):
        self.assertIsNone(configured_provider(Settings()))
        self.assertIn("not configured", provider_status(Settings()))
        settings = Settings(ai_provider="openai")
        self.assertIsNone(configured_provider(settings))
        self.assertIn("missing", provider_status(settings))

    def test_openai_compatible_response_is_parsed(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "  Hello from Aven.  "}}]
        }).encode()
        with patch("app.services.ai_provider.urlopen", return_value=response) as open_url:
            provider = OpenAICompatibleProvider("secret", "model", "https://api.example/v1", 8)
            self.assertEqual(provider.generate("Hi", "en"), "Hello from Aven.")
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(open_url.call_args.kwargs["timeout"], 8)

    def test_openai_compatible_provider_sends_context(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "Your name is Maya."}}]
        }).encode()
        with patch("app.services.ai_provider.urlopen", return_value=response) as open_url:
            provider = OpenAICompatibleProvider("secret", "model", "https://api.example/v1", 8)
            provider.generate(
                "What is my name?", "en",
                [("user", "My name is Maya."), ("assistant", "Nice to meet you, Maya.")],
            )
        payload = json.loads(open_url.call_args.args[0].data)
        self.assertEqual(
            [message["role"] for message in payload["messages"]],
            ["system", "user", "assistant", "user"],
        )

    def test_gemini_provider_sends_multilingual_context(self):
        client = MagicMock()
        client.models.generate_content.return_value.text = "तुमचे नाव माया आहे."
        provider = GeminiProvider("secret", "gemini-test", 8, client=client)
        answer = provider.generate("माझे नाव काय?", "mr", [("user", "माझे नाव माया आहे.")])
        self.assertEqual(answer, "तुमचे नाव माया आहे.")
        request = client.models.generate_content.call_args.kwargs
        self.assertEqual(request["contents"][0]["role"], "user")
        self.assertEqual(request["contents"][-1]["parts"][0]["text"], "माझे नाव काय?")
        self.assertIn("Marathi", request["config"]["system_instruction"])

    def test_gemini_sdk_client_uses_configured_timeout(self):
        client = MagicMock()
        client.models.generate_content.return_value.text = "Answer"
        with patch("google.genai.Client", return_value=client) as create_client:
            GeminiProvider("secret", "gemini-test", 8).generate("Hi", "en")
        self.assertEqual(create_client.call_args.kwargs["api_key"], "secret")
        self.assertEqual(create_client.call_args.kwargs["http_options"].timeout, 8000)

    def test_gemini_api_errors_are_safe_on_reused_client(self):
        from google.genai.errors import APIError

        client = MagicMock()
        client.models.generate_content.side_effect = [
            SimpleNamespace(text="First answer"),
            APIError(429, {"error": "quota and confidential details"}),
        ]
        with patch("google.genai.Client", return_value=client):
            provider = GeminiProvider("secret", "gemini-test", 8)
            self.assertEqual(provider.generate("First", "en"), "First answer")
            with self.assertRaisesRegex(ProviderError, "unavailable right now") as error:
                provider.generate("Second", "en")
        self.assertNotIn("confidential", str(error.exception))

    def test_claude_provider_sends_conversation_history(self):
        client = MagicMock()
        client.messages.create.return_value.content = [
            type("TextBlock", (), {"type": "text", "text": "Your name is Maya."})()
        ]
        provider = ClaudeProvider("secret", "claude-test", 8, client=client)
        self.assertEqual(
            provider.generate(
                "What is my name?", "en",
                [("user", "My name is Maya."), ("assistant", "Nice to meet you, Maya.")],
            ),
            "Your name is Maya.",
        )
        request = client.messages.create.call_args.kwargs
        self.assertEqual(
            [message["role"] for message in request["messages"]],
            ["user", "assistant", "user"],
        )
        self.assertEqual(request["max_tokens"], 350)

    def test_claude_sdk_client_uses_configured_timeout(self):
        client = MagicMock()
        client.messages.create.return_value.content = [
            type("TextBlock", (), {"type": "text", "text": "Answer"})()
        ]
        with patch("anthropic.Anthropic", return_value=client) as create_client:
            ClaudeProvider("secret", "claude-test", 8).generate("Hi", "en")
        self.assertEqual(create_client.call_args.kwargs["api_key"], "secret")
        self.assertEqual(create_client.call_args.kwargs["timeout"], 8)

    def test_claude_api_errors_are_safe_on_reused_client(self):
        import httpx2
        from anthropic import APIError

        client = MagicMock()
        client.messages.create.side_effect = [
            SimpleNamespace(content=[SimpleNamespace(type="text", text="First answer")]),
            APIError(
                "quota exceeded",
                request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"),
                body={"error": "quota and confidential details"},
            ),
        ]
        with patch("anthropic.Anthropic", return_value=client):
            provider = ClaudeProvider("secret", "claude-test", 8)
            self.assertEqual(provider.generate("First", "en"), "First answer")
            with self.assertRaisesRegex(ProviderError, "unavailable right now") as error:
                provider.generate("Second", "en")
        self.assertNotIn("confidential", str(error.exception))

    def test_configured_provider_selects_gemini_and_claude(self):
        gemini = configured_provider(Settings(ai_provider="gemini", ai_api_key="secret"))
        claude = configured_provider(Settings(ai_provider="claude", ai_api_key="secret"))
        self.assertIsInstance(gemini, GeminiProvider)
        self.assertIsInstance(claude, ClaudeProvider)
        self.assertIn("gemini-2.5-flash", provider_status(Settings(
            ai_provider="gemini", ai_api_key="secret"
        )))

    def test_network_error_is_safe_and_not_sensitive(self):
        with patch("app.services.ai_provider.urlopen", side_effect=TimeoutError):
            provider = OpenAICompatibleProvider("secret", "model", "https://api.example/v1", 1)
            with self.assertRaisesRegex(ProviderError, "could not be reached") as error:
                provider.generate("private content", "en")
        self.assertNotIn("secret", str(error.exception))
        self.assertNotIn("private content", str(error.exception))

    def test_remote_insecure_endpoint_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            OpenAICompatibleProvider("secret", "model", "http://api.example/v1", 1)


if __name__ == "__main__":
    unittest.main()