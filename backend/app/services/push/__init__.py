"""Provider-independent push delivery to the patient app.

The delivery service (app/services/push/delivery.py) only calls
``get_push_provider().send()``. Providers only DELIVER messages: they never
choose recipients or texts.

* ``expo``: the Expo Push Service (app/services/push/expo.py), which forwards
  to Apple (APNs) and Google (FCM).
* ``mock``: development and tests. Messages stay in memory; refused in production.

No usable provider -> ``PushNotConfigured``: nothing is sent and nothing is
recorded, so the notifications stay available in the app as before.
"""

from dataclasses import dataclass, field
from typing import Callable, Protocol

from app.core.config import settings


class PushError(Exception):
    pass


class PushNotConfigured(PushError):
    """No usable push provider (unset, unknown, or mock in production)."""


class PushUnavailable(PushError):
    """The provider could not be reached or refused the whole request
    (network, 429, 5xx). Retryable. ``reason`` is a short code safe to log."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class PushMessage:
    to: str  # an Expo push token
    title: str
    body: str
    data: dict = field(default_factory=dict)


@dataclass(frozen=True)
class PushTicket:
    """The provider's answer for one message, in the order sent."""

    ok: bool
    # Short error code when not ok, e.g. "DeviceNotRegistered" (stop sending
    # to this token) or "MessageRateExceeded". Never message text.
    error: str | None = None

    @property
    def device_gone(self) -> bool:
        return self.error == "DeviceNotRegistered"


class PushProvider(Protocol):
    name: str

    def send(self, messages: list[PushMessage]) -> list[PushTicket]:
        """Send up to 100 messages. Return one ticket per message, in order.
        Raise PushUnavailable when nothing could be handed over."""
        ...


MAX_BATCH = 100  # Expo Push Service limit per request


def _mock_factory() -> PushProvider:
    from app.services.push.mock import mock_provider

    return mock_provider


def _expo_factory() -> PushProvider:
    from app.services.push.expo import ExpoPushProvider

    return ExpoPushProvider.from_settings()


PROVIDERS: dict[str, Callable[[], PushProvider]] = {
    "mock": _mock_factory,
    "expo": _expo_factory,
}

_override: PushProvider | None = None


def set_push_provider(provider: PushProvider | None) -> None:
    """Replace the provider (tests). ``None`` restores the configured one."""
    global _override
    _override = provider


def get_push_provider() -> PushProvider:
    if _override is not None:
        return _override
    name = settings.push_provider
    if not name:
        raise PushNotConfigured("PUSH_PROVIDER is not set.")
    if name == "mock" and settings.is_production:
        raise PushNotConfigured("The mock push provider cannot be used in production.")
    factory = PROVIDERS.get(name)
    if factory is None:
        raise PushNotConfigured(f"Unknown PUSH_PROVIDER '{name}'.")
    return factory()


def push_configuration_problem() -> str | None:
    """Why push notifications cannot be sent with the current settings, or None."""
    try:
        get_push_provider()
    except PushNotConfigured as exc:
        return str(exc)
    return None
