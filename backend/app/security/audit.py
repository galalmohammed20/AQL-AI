"""Minimal security audit events for AQL AI."""

import json
import logging

from datetime import datetime, UTC
from uuid import UUID

from backend.app.core.logger import get_logger


class SecurityAuditLogger:

    def __init__(
        self,
        logger: logging.Logger | None = None
    ):

        self.logger = (
            logger
            if logger is not None
            else get_logger("security.audit")
        )

    def record_response(
        self,
        request_id: UUID,
        status_code: int
    ) -> None:

        if not isinstance(request_id, UUID):

            raise TypeError("Invalid request identifier")

        if (
            type(status_code) is not int
            or not 100 <= status_code <= 599
        ):

            raise ValueError("Invalid status code")

        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": "api_response_started",
            "request_id": str(request_id),
            "status_code": status_code
        }

        message = json.dumps(
            event,
            ensure_ascii=False,
            separators=(",", ":")
        )

        if status_code >= 400:

            self.logger.warning(message)

        else:

            self.logger.info(message)
