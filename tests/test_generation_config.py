import unittest

from unittest.mock import patch

from backend.app.core.config import load_settings
from backend.app.core.generation_config import GenerationOptions
from backend.app.core.schemas import Message
from backend.app.llm.llama_cpp import LlamaCppProvider
from backend.app.llm.factory import create_provider


class TestGenerationConfig(unittest.TestCase):

    def test_default_options(self):

        options = GenerationOptions()

        self.assertEqual(options.max_tokens, 256)
        self.assertEqual(options.temperature, 0.3)

    def test_invalid_options(self):

        invalid_settings = [
            {"max_tokens": 0},
            {"temperature": -1},
            {"top_p": 1.5},
            {"top_k": 0},
            {"repeat_penalty": 3}
        ]

        for settings in invalid_settings:

            with self.subTest(settings=settings):

                with self.assertRaises(ValueError):
                    GenerationOptions(**settings)

    @patch("backend.app.core.config.read_config")
    def test_configuration(self, config):

        config.return_value = {
            "LLAMA_CPP_MAX_TOKENS": "512",
            "LLAMA_CPP_TEMPERATURE": "0.2"
        }

        settings = load_settings()

        options = settings["llama_cpp_generation"]

        self.assertEqual(options["max_tokens"], 512)
        self.assertEqual(options["temperature"], 0.2)

    @patch("backend.app.llm.factory.load_settings")
    def test_factory_options(self, settings):

        settings.return_value = {
            "llama_cpp_base_url": "http://127.0.0.1:8081",
            "llama_cpp_model": "qwen2.5-0.5b-instruct",
            "llama_cpp_generation": {
                "max_tokens": 512
            }
        }

        provider = create_provider("llama_cpp")

        self.assertEqual(
            provider.options.max_tokens, 512
        )

    def test_streaming_and_normal_payload(self):

        provider = LlamaCppProvider(
            options=GenerationOptions(
                max_tokens=512,
                temperature=0.2
            )
        )

        messages = [Message("user", "Hello")]

        normal = provider._build_payload(messages)

        streaming = provider._build_payload(
            messages, streaming=True
        )

        self.assertEqual(normal["max_tokens"], 512)
        self.assertEqual(streaming["max_tokens"], 512)

        self.assertFalse(normal["stream"])
        self.assertTrue(streaming["stream"])
