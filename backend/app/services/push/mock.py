"""Mock push provider for development and tests.

It sends nothing. Messages are kept in a small in-memory outbox (never in the
database or logs). Refused in production (see app/services/push/__init__.py).
"""

import threading
from collections import deque

from app.services.push import PushMessage, PushTicket, PushUnavailable

OUTBOX_SIZE = 200


class MockPushProvider:
    name = "mock"

    def __init__(self) -> None:
        self._outbox: deque[PushMessage] = deque(maxlen=OUTBOX_SIZE)
        self._lock = threading.Lock()
        # Tests set these to simulate failures.
        self.unavailable: str | None = None  # every send raises PushUnavailable(reason)
        self.gone_tokens: set[str] = set()  # these answer DeviceNotRegistered

    def send(self, messages: list[PushMessage]) -> list[PushTicket]:
        if self.unavailable:
            raise PushUnavailable(self.unavailable)
        tickets = []
        with self._lock:
            for message in messages:
                if message.to in self.gone_tokens:
                    tickets.append(PushTicket(ok=False, error="DeviceNotRegistered"))
                else:
                    self._outbox.append(message)
                    tickets.append(PushTicket(ok=True))
        return tickets

    def messages(self, to: str | None = None) -> list[PushMessage]:
        with self._lock:
            return [m for m in self._outbox if to is None or m.to == to]

    def reset(self) -> None:
        with self._lock:
            self._outbox.clear()
        self.unavailable = None
        self.gone_tokens = set()


mock_provider = MockPushProvider()
