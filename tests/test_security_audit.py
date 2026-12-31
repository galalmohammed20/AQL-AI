import json
import logging
import unittest

from uuid import uuid4

import httpx

from fastapi import FastAPI

from backend.app.security.audit import (
    SecurityAuditLogger
)

from backend.app.security.api_middleware import (
    APISecurityMiddleware
)


class TestSecurityAudit(unittest.TestCase):

    def setUp(self):

        self.logger = logging.getLogger(
            "aql_test.security"
        )

        self.audit = SecurityAuditLogger(
            self.logger
        )

    def test_success_event(self):

        identifier = uuid4()

        with self.assertLogs(
            self.logger,
            level="INFO"
        ) as captured:

            self.audit.record_response(
                identifier,
                200
            )

        event = json.loads(
            captured.records[0].getMessage()
        )

        self.assertEqual(
            event["request_id"],
            str(identifier)
        )

        self.assertEqual(event["status_code"], 200)

    def test_rejected_event(self):

        with self.assertLogs(
            self.logger,
            level="WARNING"
        ) as captured:

            self.audit.record_response(
                uuid4(),
                429
            )

        event = json.loads(
            captured.records[0].getMessage()
        )

        self.assertEqual(event["status_code"], 429)

    def test_invalid_identifier(self):

        with self.assertRaises(TypeError):

            self.audit.record_response(
                "invalid",
                200
            )

    def test_invalid_status(self):

        with self.assertRaises(ValueError):

            self.audit.record_response(
                uuid4(),
                999
            )


class TestAuditIntegration(
    unittest.IsolatedAsyncioTestCase
):

    async def test_request_id_and_metadata_only(self):

        app = FastAPI()

        app.add_middleware(APISecurityMiddleware)

        @app.post("/api/v1/test")
        async def test_route():

            return {"status": "ok"}

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver"
        ) as client:

            with self.assertLogs(
                "aql_ai.security.audit",
                level="INFO"
            ) as captured:

                response = await client.post(
                    "/api/v1/test",
                    content="SYNTHETIC_PRIVATE_DATA"
                )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "X-AQL-Request-ID",
            response.headers
        )

        event = json.loads(
            captured.records[0].getMessage()
        )

        self.assertEqual(
            event["request_id"],
            response.headers["X-AQL-Request-ID"]
        )

        self.assertNotIn(
            "SYNTHETIC_PRIVATE_DATA",
            str(captured.output)
        )
