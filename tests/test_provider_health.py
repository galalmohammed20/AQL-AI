"""Tests for provider health monitoring."""

import unittest

from backend.app.routing.health import (
    ProviderHealthMonitor,
    HealthStatus,
)


class TestProviderHealth(unittest.TestCase):

    def setUp(self):

        self.now = 100.0

        self.monitor = ProviderHealthMonitor(
            ttl_seconds=30,
            degraded_latency_ms=2000,
            clock=lambda: self.now
        )

    def test_unknown_provider(self):

        snapshot = self.monitor.get("local-model")

        self.assertEqual(
            snapshot.status,
            HealthStatus.UNKNOWN
        )

    def test_healthy_provider(self):

        snapshot = self.monitor.record_success(
            "local-model", 250
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.HEALTHY
        )

    def test_degraded_provider(self):

        snapshot = self.monitor.record_success(
            "local-model", 3500
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.DEGRADED
        )

    def test_provider_failure(self):

        self.monitor.record_failure("local-model")

        snapshot = self.monitor.record_failure(
            "local-model"
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.UNAVAILABLE
        )

        self.assertEqual(
            snapshot.consecutive_failures,
            2
        )

    def test_provider_recovery(self):

        self.monitor.record_failure("local-model")

        snapshot = self.monitor.record_success(
            "local-model", 100
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.HEALTHY
        )

        self.assertEqual(
            snapshot.consecutive_failures,
            0
        )

    def test_expired_health_result(self):

        self.monitor.record_success(
            "local-model", 100
        )

        self.now += 31

        snapshot = self.monitor.get("local-model")

        self.assertEqual(
            snapshot.status,
            HealthStatus.UNKNOWN
        )

    def test_provider_isolation(self):

        self.monitor.record_success(
            "local-model", 100
        )

        self.monitor.record_failure("cloud-model")

        self.assertEqual(
            self.monitor.get("local-model").status,
            HealthStatus.HEALTHY
        )

        self.assertEqual(
            self.monitor.get("cloud-model").status,
            HealthStatus.UNAVAILABLE
        )

    def test_active_probe(self):

        def probe():

            self.now += 0.5

            return True

        snapshot = self.monitor.check(
            "local-model", probe
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.HEALTHY
        )

        self.assertAlmostEqual(
            snapshot.latency_ms,
            500
        )

    def test_probe_timeout(self):

        def probe():

            raise TimeoutError()

        snapshot = self.monitor.check(
            "cloud-model", probe
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.UNAVAILABLE
        )

    def test_invalid_latency(self):

        for value in (
            -1,
            float("inf"),
            float("nan"),
            True
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.monitor.record_success(
                        "local-model",
                        value
                    )
