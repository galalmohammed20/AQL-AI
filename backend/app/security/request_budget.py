"""Request admission and resource budgets."""

from collections import deque
from threading import Lock
from time import monotonic


class RequestBudget:

    def __init__(
        self,
        max_requests: int = 120,
        window_seconds: int = 60,
        max_concurrent: int = 8,
        clock=monotonic
    ):

        for value in (
            max_requests,
            window_seconds,
            max_concurrent
        ):

            if type(value) is not int or value <= 0:

                raise ValueError("Invalid request budget")

        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_concurrent = max_concurrent

        self.clock = clock

        self._requests = deque()
        self._active = 0
        self._lock = Lock()

    def acquire(self) -> str:

        with self._lock:

            now = self.clock()

            while (
                self._requests
                and self._requests[0] <= (
                    now - self.window_seconds
                )
            ):

                self._requests.popleft()

            if len(self._requests) >= self.max_requests:

                return "rate_limited"

            if self._active >= self.max_concurrent:

                return "capacity_exceeded"

            self._requests.append(now)

            self._active += 1

            return "allowed"

    def release(self) -> None:

        with self._lock:

            if self._active <= 0:

                raise RuntimeError("Invalid budget release")

            self._active -= 1
