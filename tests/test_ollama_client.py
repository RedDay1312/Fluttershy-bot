import unittest
from unittest.mock import Mock, patch

import httpx

from core import ollama_client


class OllamaClientTests(unittest.TestCase):
    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post")
    def test_sends_fluttershy_persona_and_returns_model_reply(self, post):
        response = Mock()
        response.json.return_value = {"message": {"content": "Ой, конечно! ♡"}}
        post.return_value = response

        result = ollama_client.generate_ollama_response(
            text="Как поживают твои зверята?",
            username="Алекс",
            chat_history=[
                {"name": "Алекс", "text": "Привет", "is_bot": False},
                {"name": "Флаттершай", "text": "Здравствуй!", "is_bot": True},
            ],
        )

        self.assertEqual(result, "Ой, конечно! ♡")
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["json"]["model"], ollama_client.OLLAMA_MODEL)
        self.assertFalse(kwargs["json"]["stream"])
        self.assertIn("Флаттершай", kwargs["json"]["messages"][0]["content"])

    def test_long_model_reply_is_limited_at_sentence_boundary(self):
        source = "Первое предложение. " + ("Очень длинное продолжение " * 40)
        result = ollama_client._limit_answer(source, max_chars=100)
        self.assertLessEqual(len(result), 101)
        self.assertTrue(result.endswith(".") or result.endswith("…"))

    @patch.object(ollama_client, "OLLAMA_ENABLED", False)
    @patch.object(ollama_client.httpx, "post")
    def test_disabled_returns_none_without_http_request(self, post):
        self.assertIsNone(ollama_client.generate_ollama_response(text="Привет"))
        post.assert_not_called()

    @patch.object(ollama_client, "OLLAMA_ENABLED", True)
    @patch.object(ollama_client.httpx, "post", side_effect=httpx.ConnectError("offline"))
    def test_connection_error_returns_none_without_template_fallback(self, post):
        self.assertIsNone(ollama_client.generate_ollama_response(text="Привет"))
        post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
