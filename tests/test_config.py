import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.core.config import load_settings, parse_bool


class TestConfiguration(unittest.TestCase):

    def test_parse_true(self):
        self.assertIs(parse_bool("true"), True)

    def test_parse_false(self):
        self.assertIs(parse_bool("false"), False)

    def test_invalid_boolean(self):
        with self.assertRaises(ValueError):
            parse_bool("invalid")

    @patch.dict("os.environ", {"API_PORT": "9000"}, clear=True)
    def test_valid_port(self):
        self.assertEqual(load_settings()["api_port"], 9000)

    @patch.dict("os.environ", {"API_PORT": "99999"}, clear=True)
    def test_invalid_port(self):
        with self.assertRaises(ValueError):
            load_settings()

    def test_environment_priority(self):
        with TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("API_PORT=7000\n")

            with patch("backend.app.core.config.ENV_FILE", env_file):
                with patch.dict("os.environ", {}, clear=True):
                    self.assertEqual(load_settings()["api_port"], 7000)

                with patch.dict(
                    "os.environ", {"API_PORT": "9000"}, clear=True
                ):
                    self.assertEqual(load_settings()["api_port"], 9000)

    @patch.dict(
        "os.environ",
        {"CLOUD_ENABLED": "true", "OPENAI_API_KEY": ""},
        clear=True
    )
    def test_cloud_without_api_key(self):
        with self.assertRaises(ValueError):
            load_settings()


if __name__ == "__main__":
    unittest.main()
