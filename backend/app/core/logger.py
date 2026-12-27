"""Central logging configuration for AQL AI."""

import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):

    def format(self, record: logging.LogRecord) -> str:

        event = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage()
        }

        return json.dumps(event, ensure_ascii=False)


def configure_logging(debug: bool = False) -> None:

    logger = logging.getLogger("aql_ai")

    logger.setLevel(
        logging.DEBUG if debug else logging.INFO
    )

    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"aql_ai.{name}")
