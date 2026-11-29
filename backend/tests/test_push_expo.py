"""The Expo Push Service adapter (app/services/push/expo.py), against a fake
HTTP transport: nothing reaches Expo."""

import json

import httpx
import pytest

from app.services.push import PushMessage, PushUnavailable
from app.services.push.expo import SEND_URL, ExpoPushProvider

TOKEN = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"


def provider(handler, access_token=None):
    return ExpoPushProvider(access_token=access_token, timeout=5, transport=httpx.MockTransport(handler))


def message(to=TOKEN):
    return PushMessage(to=to, title="Reservation confirmed", body="Body", data={"url": "/reservation/RX-1"})


def test_sends_the_documented_payload_and_reads_tickets_in_order():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"data": [
            {"status": "ok", "id": "1"},
            {"status": "error", "message": "gone", "details": {"error": "DeviceNotRegistered"}},
        ]})

    tickets = provider(handler, access_token="secret-token").send([message(), message("ExponentPushToken[b]")])
    assert seen["url"] == SEND_URL and seen["auth"] == "Bearer secret-token"
    first = seen["body"][0]
    assert first["to"] == TOKEN and first["channelId"] == "reservations" and first["data"]["url"] == "/reservation/RX-1"
    assert tickets[0].ok and not tickets[1].ok and tickets[1].device_gone


def test_no_authorization_header_without_an_access_token():
    def handler(request):
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"data": [{"status": "ok"}]})

    assert provider(handler).send([message()])[0].ok


@pytest.mark.parametrize("response", [
    httpx.Response(429, json={"errors": [{"code": "TOO_MANY_REQUESTS"}]}),
    httpx.Response(503, text="unavailable"),
    httpx.Response(200, json={"data": []}),  # not one ticket per message
    httpx.Response(200, text="not json"),
])
def test_whole_request_failures_are_retryable(response):
    with pytest.raises(PushUnavailable):
        provider(lambda request: response).send([message()])


def test_network_errors_are_retryable():
    def handler(request):
        raise httpx.ConnectError("down")

    with pytest.raises(PushUnavailable) as exc:
        provider(handler).send([message()])
    assert exc.value.reason == "network:ConnectError"
