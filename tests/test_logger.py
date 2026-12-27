import json
import logging
import unittest
from unittest.mock import patch

from backend.app.core.logger import (
    JsonFormatter,
    configure_logging,
    get_logger
)
from backend.app.core.chat_service import ChatService
from backend.app.core.schemas import Conversation
from backend.app.llm.echo import EchoProvider


class TestLogging(unittest.TestCase):

    def test_json_formatter(self):
        record = logging.LogRecord(
            name="aql_ai.test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test_event",
            args=(),
            exc_info=None
        )

        result = json.loads(JsonFormatter().format(record))

        self.assertEqual(result["level"], "INFO")
        self.assertEqual(result["event"], "test_event")
        self.assertIn("timestamp", result)

    def test_logger_name(self):
        self.assertEqual(
            get_logger("chat").name,
            "aql_ai.chat"
        )

    def test_logging_configuration(self):
        logger = logging.Logger("test")

        with patch(
            "backend.app.core.logger.logging.getLogger",
            return_value=logger
        ):
            configure_logging(debug=True)

            self.assertEqual(logger.level, logging.DEBUG)

            configure_logging(debug=False)

            self.assertEqual(logger.level, logging.INFO)
            self.assertEqual(len(logger.handlers), 1)

    def test_successful_chat_logging(self):
        service = ChatService(EchoProvider())

        with self.assertLogs("aql_ai.chat", level="INFO") as logs:
            service.send(Conversation(), "Hello")

        self.assertIn(
            "message_processed_successfully",
            "\n".join(logs.output)
        )

    def test_message_privacy(self):
        service = ChatService(EchoProvider())
        secret = "PRIVATE_TEST_MESSAGE"

        with self.assertLogs("aql_ai.chat", level="DEBUG") as logs:
            service.send(Conversation(), secret)

        self.assertNotIn(secret, "\n".join(logs.output))
