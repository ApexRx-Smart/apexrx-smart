"""Expo Push Service adapter (https://docs.expo.dev/push-notifications/sending-notifications/).

  POST https://exp.host/--/api/v2/push/send
  Authorization: Bearer <access token>      only when "enhanced security for
                                            push" is on in the Expo dashboard
  [ {"to": "ExponentPushToken[...]", "title": ..., "body": ..., "data": {...}, ...}, ... ]
                                            at most 100 messages per request
  200 {"data": [ {"status": "ok", "id": ...}
               | {"status": "error", "message": ..., "details": {"error": "DeviceNotRegistered"}} ]}
      one ticket per message, in the order sent
  4xx / 5xx {"errors": [{"code": ..., "message": ...}]} for the whole request

"ok" only means Expo took the message; Apple or Google may still refuse it
later (push receipts, not checked yet: see README, "Push notifications").
429 and 5xx are retryable with backoff; a 400 is a malformed request.

Nothing secret is logged: no token, no access token, no message text.
"""

import logging

import httpx

from app.core.config import settings
from app.services.push import PushMessage, PushTicket, PushUnavailable

logger = logging.getLogger("apexrx.push.expo")

SEND_URL = "https://exp.host/--/api/v2/push/send"
ANDROID_CHANNEL = "reservations"  # created by the app (src/lib/push.ts)


def _payload(message: PushMessage) -> dict:
    return {
        "to": message.to,
        "title": message.title,
        "body": message.body,
        "data": message.data,
        "sound": "default",
        "priority": "high",
        "channelId": ANDROID_CHANNEL,
        # A reservation update older than a day is no longer worth an alert.
        "ttl": 24 * 3600,
    }


class ExpoPushProvider:
    name = "expo"

    def __init__(self, *, access_token: str | None, timeout: float,
                 transport: httpx.BaseTransport | None = None) -> None:
        self._access_token = access_token
        self._timeout = timeout
        self._transport = transport

    @classmethod
    def from_settings(cls) -> "ExpoPushProvider":
        token = settings.expo_access_token.get_secret_value() if settings.expo_access_token else None
        return cls(access_token=token or None, timeout=settings.expo_push_timeout_seconds)

    def send(self, messages: list[PushMessage]) -> list[PushTicket]:
        if not messages:
            return []
        headers = {"accept": "application/json", "content-type": "application/json"}
        if self._access_token:
            headers["authorization"] = f"Bearer {self._access_token}"
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(SEND_URL, json=[_payload(m) for m in messages], headers=headers)
        except httpx.HTTPError as exc:
            raise PushUnavailable(f"network:{type(exc).__name__}") from None
        if response.status_code != 200:
            code = _first_error_code(response)
            logger.warning("Expo push request refused: HTTP %s %s", response.status_code, code)
            raise PushUnavailable(f"http_{response.status_code}")
        try:
            tickets = response.json()["data"]
        except (ValueError, KeyError, TypeError):
            raise PushUnavailable("bad_response") from None
        if not isinstance(tickets, list) or len(tickets) != len(messages):
            raise PushUnavailable("bad_response")
        return [_ticket(t) for t in tickets]


def _ticket(raw: object) -> PushTicket:
    if isinstance(raw, dict) and raw.get("status") == "ok":
        return PushTicket(ok=True)
    details = raw.get("details") if isinstance(raw, dict) else None
    error = details.get("error") if isinstance(details, dict) else None
    return PushTicket(ok=False, error=str(error)[:40] if error else "error")


def _first_error_code(response: httpx.Response) -> str:
    try:
        errors = response.json().get("errors") or []
        return str(errors[0].get("code", ""))[:40] if errors else ""
    except (ValueError, AttributeError, TypeError, IndexError):
        return ""
