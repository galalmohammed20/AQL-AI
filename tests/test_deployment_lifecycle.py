"""Offline lifecycle tests using real subprocesses on temporary loopback ports."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.aqlctl import (
    ControlError, Identity, Manager, Service, healthy, identity, occupied,
    same_process, signal_owned,
)

SERVER = """
from http.server import BaseHTTPRequestHandler, HTTPServer
import json,sys
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/redirect':
            self.send_response(302)
            self.send_header('Location','http://127.0.0.1:%s/health'%sys.argv[1])
            self.end_headers()
            return
        body=json.dumps({'status':'ok'}).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
HTTPServer(('127.0.0.1',int(sys.argv[1])),Handler).serve_forever()
"""


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@unittest.skipUnless(sys.platform.startswith("linux") and hasattr(os, "pidfd_open"), "Linux pidfd required")
class TestDeploymentLifecycle(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.names = ("first", "second", "third")
        ports = set()
        while len(ports) < 3:
            ports.add(free_port())
        self.services = tuple(Service(name, port, "/health", "ok", (sys.executable, "-c", SERVER, str(port)), self.root, 4)
                              for name, port in zip(self.names, ports))
        self.manager = Manager(self.root / "state", self.services, dict(os.environ))
        self.addCleanup(self.cleanup_services)

    def cleanup_services(self):
        # Tests may intentionally inject invalid state; don't signal arbitrary PIDs.
        try:
            with redirect_stdout(StringIO()):
                self.manager.stop()
        except ControlError:
            pass

    def test_start_status_stop_and_idempotency(self):
        with redirect_stdout(StringIO()):
            self.manager.start()
            first = self.manager.load()
            self.assertEqual(len(first), 3)
            self.assertTrue(self.manager.status())
            self.manager.start()
            self.assertEqual(first, self.manager.load())
            self.manager.stop()
            self.assertFalse(self.manager.status())
        self.assertEqual(self.manager.load(), {})
        self.assertTrue(all(not same_process(r) for r in first.values()))

    def test_occupied_port_not_adopted_or_killed(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", self.services[1].port))
            listener.listen()
            with self.assertRaisesRegex(ControlError, "unmanaged"):
                self.manager.start()
            self.assertTrue(occupied(self.services[1].port))
            self.assertFalse(occupied(self.services[0].port))
            with redirect_stdout(StringIO()):
                self.manager.stop()
            self.assertTrue(occupied(self.services[1].port))

    def test_failed_second_service_rolls_back_first(self):
        self.manager.services = (self.services[0], replace(self.services[1], command=(sys.executable, "-c", "raise SystemExit(2)")), self.services[2])
        with redirect_stdout(StringIO()), self.assertRaises(ControlError):
            self.manager.start()
        self.assertEqual(self.manager.load(), {})
        self.assertFalse(occupied(self.services[0].port))
        self.assertFalse(occupied(self.services[2].port))

    def test_unhealthy_response_rolls_back(self):
        self.manager.services = (replace(self.services[0], expected="ready", timeout=1),)
        with redirect_stdout(StringIO()), self.assertRaisesRegex(ControlError, "timed out"):
            self.manager.start()
        self.assertEqual(self.manager.load(), {})

    def test_redirect_is_not_followed(self):
        self.manager.services = (self.services[0],)
        with redirect_stdout(StringIO()):
            self.manager.start()
        self.assertTrue(healthy(self.services[0]))
        self.assertFalse(healthy(replace(self.services[0], path="/redirect")))

    def test_stale_pid_identity_never_signalled(self):
        current = identity(os.getpid())
        self.assertIsNotNone(current)
        stale = Identity(current.pid, str(int(current.start) + 1), current.boot)
        with patch("signal.pidfd_send_signal") as send:
            signal_owned(stale, 15)
            send.assert_not_called()
        self.manager.save({"first": stale})
        with redirect_stdout(StringIO()):
            self.manager.stop()
        self.assertEqual(self.manager.load(), {})

    def test_stale_boot_never_signalled(self):
        current = identity(os.getpid())
        record = replace(current, boot="00000000-0000-0000-0000-000000000000")
        with patch("signal.pidfd_send_signal") as send:
            signal_owned(record, 15)
            send.assert_not_called()

    def test_invalid_state_fails_closed(self):
        self.manager.state.write_text(json.dumps({"unknown":{"pid":os.getpid()}}))
        with self.assertRaisesRegex(ControlError, "Invalid process state"):
            self.manager.stop()

    def test_private_state_directory(self):
        bad = self.root / "public"
        bad.mkdir(mode=0o755)
        with self.assertRaisesRegex(ControlError, "Unsafe state directory"):
            Manager(bad, self.services, {})

    def test_lock_conflict(self):
        with self.manager.locked():
            with self.assertRaisesRegex(ControlError, "Another lifecycle"):
                with self.manager.locked():
                    self.fail("Unexpected second lock")

    def test_log_tail_is_bounded(self):
        path = self.manager.directory / "first.log"
        path.write_text("old\n" + "x"*140000 + "\nlast\n")
        output = StringIO()
        with redirect_stdout(output):
            self.manager.logs("first", 1)
        self.assertEqual(output.getvalue(), "last\n")

    def test_no_automatic_sigkill_when_service_does_not_stop(self):
        record = identity(os.getpid())
        self.manager.save({"first": record})
        with patch("scripts.aqlctl.signal_owned") as send, patch("scripts.aqlctl.same_process", return_value=True), patch("scripts.aqlctl.time.monotonic", side_effect=[0, 20]):
            with self.assertRaisesRegex(ControlError, "did not exit"):
                self.manager.stop()
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[1], 15)
        # Remove synthetic state before the test's cleanup.
        self.manager.save({})


if __name__ == "__main__":
    unittest.main()
