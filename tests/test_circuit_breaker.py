"""Tests for circuit breaker state transitions."""

import unittest

from unittest.mock import Mock

from backend.app.core.exceptions import (
    InvalidMessageError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
)

from backend.app.routing.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
    CircuitOpenError,
)


class TestCircuitBreaker(unittest.TestCase):

    def setUp(self):

        self.now = 100.0

        self.breaker = CircuitBreaker(
            failure_threshold=3,
            cooldown_seconds=30,
            clock=lambda: self.now
        )

    def fail(self):

        operation = Mock(
            side_effect=ProviderUnavailableError(
                "Unavailable"
            )
        )

        with self.assertRaises(
            ProviderUnavailableError
        ):

            self.breaker.call(operation)

    def open_circuit(self):

        for _ in range(3):

            self.fail()

    def test_initial_state(self):

        self.assertEqual(
            self.breaker.snapshot().state,
            CircuitState.CLOSED
        )

    def test_successful_operation(self):

        result = self.breaker.call(
            lambda: "Success"
        )

        self.assertEqual(result, "Success")

    def test_opens_after_threshold(self):

        self.open_circuit()

        snapshot = self.breaker.snapshot()

        self.assertEqual(
            snapshot.state,
            CircuitState.OPEN
        )

        self.assertEqual(
            snapshot.consecutive_failures,
            3
        )

    def test_open_circuit_blocks_request(self):

        self.open_circuit()

        operation = Mock()

        with self.assertRaises(CircuitOpenError):

            self.breaker.call(operation)

        operation.assert_not_called()

    def test_successful_recovery(self):

        self.open_circuit()

        self.now += 31

        def operation():

            self.assertEqual(
                self.breaker.snapshot().state,
                CircuitState.HALF_OPEN
            )

            return "Recovered"

        result = self.breaker.call(operation)

        self.assertEqual(result, "Recovered")

        self.assertEqual(
            self.breaker.snapshot().state,
            CircuitState.CLOSED
        )

    def test_failed_recovery(self):

        self.open_circuit()

        self.now += 31

        self.fail()

        snapshot = self.breaker.snapshot()

        self.assertEqual(
            snapshot.state,
            CircuitState.OPEN
        )

        self.assertEqual(
            snapshot.retry_after_seconds,
            30
        )

    def test_single_half_open_trial(self):

        self.open_circuit()

        self.now += 31

        def trial():

            another = Mock()

            with self.assertRaises(
                CircuitOpenError
            ):

                self.breaker.call(another)

            another.assert_not_called()

            return "Recovered"

        self.breaker.call(trial)

    def test_non_provider_errors_not_counted(self):

        for error in (
            InvalidMessageError("Invalid input"),
            ProviderAuthenticationError(
                "Invalid credential"
            )
        ):

            operation = Mock(side_effect=error)

            with self.assertRaises(type(error)):

                self.breaker.call(operation)

        self.assertEqual(
            self.breaker.snapshot()
            .consecutive_failures,
            0
        )

    def test_success_resets_failures(self):

        self.fail()

        self.fail()

        self.breaker.call(lambda: "Success")

        self.assertEqual(
            self.breaker.snapshot()
            .consecutive_failures,
            0
        )

    def test_stale_success_does_not_close_circuit(self):

        def old_operation():

            self.open_circuit()

            return "Late response"

        self.breaker.call(old_operation)

        self.assertEqual(
            self.breaker.snapshot().state,
            CircuitState.OPEN
        )

    def test_inconclusive_recovery_reopens(self):

        self.open_circuit()

        self.now += 31

        operation = Mock(
            side_effect=InvalidMessageError(
                "Invalid trial request"
            )
        )

        with self.assertRaises(InvalidMessageError):

            self.breaker.call(operation)

        self.assertEqual(
            self.breaker.snapshot().state,
            CircuitState.OPEN
        )
