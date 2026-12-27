import unittest
from io import StringIO
from contextlib import redirect_stdout

from backend.app.main import APP_NAME, APP_VERSION, main


class TestApplication(unittest.TestCase):

    def test_app_name(self):
        self.assertEqual(APP_NAME, "AQL AI")

    def test_app_version(self):
        self.assertEqual(APP_VERSION, "0.1.0")

    def test_main_output(self):
        output = StringIO()

        with redirect_stdout(output):
            main()

        self.assertIn("Welcome to AQL AI", output.getvalue())


if __name__ == "__main__":
    unittest.main()
