"""Push notifications to the patient app (app/services/push): registration,
what is pushed to whom, privacy of the texts, retries and token clean-up.

Local *_test database only (see conftest). The mock push provider stands in
for the Expo Push Service; tests/test_push_expo.py covers the HTTP adapter.
"""

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal, engine
from app.services.push import delivery, set_push_provider
from app.services.push.mock import mock_provider
from tests.reservation_support import ResWorld, backdate, rows, scalar
from tests.test_reservation_api import confirm, pharmacy, reserve

TOKEN = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"
TOKEN2 = "ExponentPushToken[bbbbbbbbbbbbbbbbbbbbbb]"


@pytest.fixture
def w(client):
    mock_provider.reset()
    set_push_provider(mock_provider)
    yield ResWorld(client)
    set_push_provider(None)
    mock_provider.reset()


def register(w, who, token=TOKEN, platform="android", locale="en"):
    return w.client.put("/push-devices", json={"token": token, "platform": platform, "locale": locale},
                        headers=w.headers[who])


def deliver():
    with SessionLocal() as db:
        return delivery.deliver_pending(db)


def devices():
    return scalar("SELECT count(*) FROM push_device")


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------
def test_registration_needs_a_patient_account_and_a_valid_token(w):
    assert w.client.put("/push-devices", json={"token": TOKEN, "platform": "ios"}).status_code == 401
    r = register(w, w.staff)
    assert r.status_code == 403 and r.json()["code"] == "wrong_account_type"
    for bad in ("not-a-token", "ExponentPushToken[]", "ExponentPushToken[abc def ghij]", "x" * 300):
        assert register(w, w.patient, token=bad).status_code == 422, bad
    assert register(w, w.patient, platform="windows").status_code == 422
    assert register(w, w.patient, locale="de").status_code == 422
    assert devices() == 0
    assert register(w, w.patient).status_code == 204
    assert register(w, w.patient, locale="fr").status_code == 204  # idempotent, updates the language
    assert scalar("SELECT locale FROM push_device WHERE token = :t", t=TOKEN) == "fr"
    assert devices() == 1


def test_a_token_moves_to_the_account_that_registers_it_last(w):
    register(w, w.patient)
    ref = reserve(w)  # patient one's
    register(w, w.patient2)  # the phone changed hands
    assert scalar("SELECT user_id FROM push_device") == w.patient2
    confirm(w, ref)
    # Patient one has no phone any more; patient two never sees patient one's events.
    assert mock_provider.messages() == []


def test_removal_only_touches_the_callers_own_token(w):
    register(w, w.patient)
    assert w.client.post("/push-devices/remove", json={"token": TOKEN}, headers=w.headers[w.patient2]).status_code == 204
    assert devices() == 1
    assert w.client.post("/push-devices/remove", json={"token": TOKEN}, headers=w.headers[w.patient]).status_code == 204
    assert devices() == 0


def test_each_account_keeps_a_bounded_number_of_phones(w, monkeypatch):
    monkeypatch.setattr(delivery.settings, "push_max_devices_per_user", 2)
    for i in range(3):
        assert register(w, w.patient, token=f"ExponentPushToken[device{i}xxxxxxxxxxx]").status_code == 204
    tokens = {token for (token,) in rows("SELECT token FROM push_device")}
    assert tokens == {"ExponentPushToken[device1xxxxxxxxxxx]", "ExponentPushToken[device2xxxxxxxxxxx]"}


# ---------------------------------------------------------------------------
# What is pushed
# ---------------------------------------------------------------------------
def test_confirmation_is_pushed_to_the_patients_phones_after_the_response(w):
    register(w, w.patient, TOKEN, "android", "en")
    register(w, w.patient, TOKEN2, "ios", "fr")
    ref = reserve(w)
    assert mock_provider.messages() == []  # the request itself goes to the pharmacy, not pushed
    confirm(w, ref)  # the background task runs before TestClient returns
    sent = {m.to: m for m in mock_provider.messages()}
    assert set(sent) == {TOKEN, TOKEN2}
    en, fr = sent[TOKEN], sent[TOKEN2]
    assert en.title == "Reservation confirmed" and fr.title == "Réservation confirmée"
    assert ref in en.body and "Downtown" in en.body
    assert en.data == {"url": f"/reservation/{ref}", "reference": ref, "kind": "reservation_confirmed"}
    assert scalar("SELECT status FROM push_delivery") == "sent"
    assert scalar("SELECT accepted FROM push_delivery") == 2
    # Delivered once: running again sends nothing new.
    assert deliver().claimed == 0 and len(mock_provider.messages()) == 2


def test_texts_never_carry_the_medicine_or_the_pharmacys_reason(w):
    register(w, w.patient)
    ref = reserve(w)
    r = pharmacy(w, ref, "decline", json={"reason": "Out of Panadol, sorry"})
    assert r.status_code == 200, r.text
    (message,) = mock_provider.messages()
    assert message.title == "Reservation declined"
    text = message.title + message.body + str(message.data)
    for secret in ("Panadol", "Paracetamol", "Out of", "+250"):
        assert secret not in text


def test_cancellation_suspension_and_expiry_are_pushed(w):
    register(w, w.patient)
    cancelled = reserve(w)
    confirm(w, cancelled)
    r = pharmacy(w, cancelled, "cancel", by=w.manager, json={"reason": "Damaged pack"})
    assert r.status_code == 200, r.text

    expired = reserve(w)
    backdate(scalar("SELECT reservation_id FROM reservation WHERE reference = :r", r=expired))
    w.client.get(f"/reservations/{expired}", headers=w.headers[w.patient])  # records the expiry
    deliver()  # what the expiry job does after each batch

    withdrawn = reserve(w)
    r = w.client.post(f"/admin/organizations/{w.org}/review",
                      json={"decision": "suspended", "notes": "Licence check"}, headers=w.admin_headers)
    assert r.status_code == 200, r.text

    titles = [(m.data["reference"], m.data["kind"]) for m in mock_provider.messages()]
    assert (cancelled, "reservation_confirmed") in titles
    assert (cancelled, "reservation_cancelled") in titles
    assert (expired, "reservation_expired") in titles
    assert (withdrawn, "reservation_withdrawn") in titles


def test_patient_actions_and_pharmacy_notifications_are_not_pushed(w):
    register(w, w.patient)
    ref = reserve(w)
    assert w.client.post(f"/reservations/{ref}/cancel", headers=w.headers[w.patient]).status_code == 200
    deliver()
    assert mock_provider.messages() == []
    assert scalar("SELECT count(*) FROM push_delivery") == 0


def test_a_phone_only_receives_what_happens_after_it_registered(w):
    ref = reserve(w)
    confirm(w, ref)  # no phone yet
    assert scalar("SELECT status FROM push_delivery") == "no_device"
    register(w, w.patient)
    deliver()
    assert mock_provider.messages() == []


def test_nothing_is_recorded_while_push_is_switched_off(w):
    set_push_provider(None)  # PUSH_PROVIDER is unset in the tests
    register(w, w.patient)
    confirm(w, reserve(w))
    assert scalar("SELECT count(*) FROM push_delivery") == 0
    assert deliver().skipped


# ---------------------------------------------------------------------------
# Failures
# ---------------------------------------------------------------------------
def test_an_unreachable_service_is_retried_a_bounded_number_of_times(w):
    register(w, w.patient)
    mock_provider.unavailable = "http_503"
    confirm(w, reserve(w))
    assert scalar("SELECT status FROM push_delivery") == "pending"
    assert scalar("SELECT attempts FROM push_delivery") == 1
    mock_provider.unavailable = None
    deliver()
    assert scalar("SELECT status FROM push_delivery") == "sent" and len(mock_provider.messages()) == 1

    register(w, w.patient2, TOKEN2)
    mock_provider.unavailable = "http_503"
    confirm(w, reserve(w, patient=w.patient2))
    for _ in range(5):
        deliver()
    assert scalar("SELECT status FROM push_delivery ORDER BY notification_id DESC LIMIT 1") == "failed"
    assert scalar("SELECT attempts FROM push_delivery ORDER BY notification_id DESC LIMIT 1") == delivery.MAX_ATTEMPTS


def test_unregistered_tokens_are_forgotten(w):
    register(w, w.patient, TOKEN)
    register(w, w.patient, TOKEN2)
    mock_provider.gone_tokens = {TOKEN}
    confirm(w, reserve(w))
    assert [m.to for m in mock_provider.messages()] == [TOKEN2]
    assert scalar("SELECT token FROM push_device") == TOKEN2
    assert scalar("SELECT status FROM push_delivery") == "sent"


def test_old_pending_notifications_are_given_up(w):
    register(w, w.patient)
    mock_provider.unavailable = "http_503"
    confirm(w, reserve(w))
    with engine.begin() as conn:
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        conn.execute(text("UPDATE notification SET created_at = created_at - interval '2 days'"))
    mock_provider.unavailable = None
    result = deliver()
    assert result.given_up == 1 and mock_provider.messages() == []
    assert scalar("SELECT status FROM push_delivery") == "given_up"


def test_a_push_failure_never_breaks_the_pharmacy_action(w, monkeypatch):
    register(w, w.patient)

    def boom(db, **kwargs):
        raise RuntimeError("push service exploded")

    monkeypatch.setattr(delivery, "deliver_pending", boom)
    ref = reserve(w)
    assert pharmacy(w, ref, "confirm").status_code == 200
    assert pharmacy(w, ref).json()["status"] == "confirmed"
