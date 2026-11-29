"""Push notifications to patients' phones: registration and delivery.

What is pushed: the reservation events already recorded for a patient as
notification rows (app/services/reservations.py), the kinds in
``messages.PUSHED_KINDS``: confirmed, declined, cancelled by the pharmacy,
withdrawn (pharmacy suspended), expired. Recording stays exactly as before;
pushing happens afterwards, outside those transactions, so a slow or broken
push service can never block or undo a reservation change.

How (an outbox, push_delivery):

1. ``deliver_pending`` first records a 'pending' row for every recent patient
   notification of a pushed kind that has none yet.
2. It then claims pending rows (FOR UPDATE SKIP LOCKED: concurrent senders
   never send the same notification), sends one message per registered
   phone of the patient, and records the outcome in the same transaction:
   'sent' (at least one phone accepted), 'no_device', 'failed', or still
   'pending' for a retry when the service was unreachable (at most
   MAX_ATTEMPTS). Rows older than PUSH_MAX_AGE_HOURS are 'given_up'.

It runs after each request that can create such a notification (FastAPI
background task: pharmacy confirm, decline and cancel, admin suspension) and
after each batch of the expiry job. A phone only receives notifications
created after it was registered, so old events are never pushed.
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import case, delete, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Location, Notification, Organization, PushDelivery, PushDevice, Reservation, User
from app.services.push import (
    MAX_BATCH,
    PushMessage,
    PushNotConfigured,
    PushUnavailable,
    get_push_provider,
    messages,
)

logger = logging.getLogger("apexrx.push")

MAX_ATTEMPTS = 3
# Ticket errors worth another attempt later; any other error is final.
RETRYABLE_TICKET_ERRORS = frozenset({"MessageRateExceeded"})


# ---------------------------------------------------------------------------
# Registration (the patient app, signed in)
# ---------------------------------------------------------------------------
def register_device(db: Session, user: User, *, token: str, platform: str, locale: str) -> None:
    """Receive this account's reservation updates on the phone that holds
    ``token``. A token registered by another account moves to this one and
    starts afresh (created_at), so it never receives the previous account's
    earlier events. Keeps at most PUSH_MAX_DEVICES_PER_USER phones per account
    (the least recently registered go)."""
    stmt = pg_insert(PushDevice).values(user_id=user.user_id, token=token, platform=platform, locale=locale)
    db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_push_device_token",
            set_={
                "user_id": stmt.excluded.user_id,
                "platform": stmt.excluded.platform,
                "locale": stmt.excluded.locale,
                "updated_at": func.clock_timestamp(),
                # Same account: keep its date. Another account: start afresh.
                "created_at": case(
                    (PushDevice.user_id == stmt.excluded.user_id, PushDevice.created_at),
                    else_=func.clock_timestamp(),
                ),
            },
        )
    )
    keep = (
        select(PushDevice.push_device_id)
        .where(PushDevice.user_id == user.user_id)
        .order_by(PushDevice.updated_at.desc(), PushDevice.push_device_id.desc())
        .limit(settings.push_max_devices_per_user)
    )
    db.execute(delete(PushDevice).where(PushDevice.user_id == user.user_id, PushDevice.push_device_id.not_in(keep)))
    db.commit()


def unregister_device(db: Session, user: User, token: str) -> None:
    """Stop pushing to this phone (sign-out). Only the caller's own row."""
    db.execute(delete(PushDevice).where(PushDevice.user_id == user.user_id, PushDevice.token == token))
    db.commit()


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------
@dataclass
class DeliveryResult:
    queued: int = 0  # new pending rows
    claimed: int = 0
    sent: int = 0  # notifications accepted by at least one phone
    messages: int = 0  # messages accepted (one per phone)
    no_device: int = 0
    failed: int = 0
    retry: int = 0
    given_up: int = 0
    devices_removed: int = 0
    skipped: str | None = None  # why nothing was attempted

    def as_log(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v}


@dataclass
class _Pending:
    notification_id: int
    user_id: int
    kind: str
    created_at: datetime
    reference: str
    pharmacy: str
    expires_at: datetime | None
    attempts: int
    accepted: int = 0
    retryable: str | None = None
    error: str | None = None
    devices: list[PushDevice] = field(default_factory=list)


def _queue_new(db: Session) -> int:
    cutoff = func.clock_timestamp() - timedelta(hours=settings.push_max_age_hours)
    candidates = select(Notification.notification_id).where(
        Notification.recipient_user_id.is_not(None),
        Notification.reservation_id.is_not(None),
        Notification.kind.in_(messages.PUSHED_KINDS),
        Notification.created_at > cutoff,
        ~exists().where(PushDelivery.notification_id == Notification.notification_id),
    )
    result = db.execute(
        pg_insert(PushDelivery)
        .from_select(["notification_id"], candidates)
        .on_conflict_do_nothing()
        .returning(PushDelivery.notification_id)
    )
    return len(result.all())


def _give_up_stale(db: Session) -> int:
    cutoff = func.clock_timestamp() - timedelta(hours=settings.push_max_age_hours)
    stale = exists().where(
        Notification.notification_id == PushDelivery.notification_id, Notification.created_at <= cutoff
    )
    result = db.execute(
        update(PushDelivery)
        .where(PushDelivery.status == "pending", stale)
        .values(status="given_up", updated_at=func.clock_timestamp())
        .returning(PushDelivery.notification_id)
        .execution_options(synchronize_session=False)
    )
    return len(result.all())


def _pharmacy_label(pharmacy: str, branch: str) -> str:
    """As the app shows it: "Kigali Pharmacy (Downtown)", or the name alone."""
    return pharmacy if branch.strip().casefold() == pharmacy.strip().casefold() else f"{pharmacy} ({branch})"


def _claim(db: Session, limit: int) -> list[_Pending]:
    rows = db.execute(
        select(
            PushDelivery.notification_id,
            PushDelivery.attempts,
            Notification.recipient_user_id,
            Notification.kind,
            Notification.created_at,
            Reservation.reference,
            Reservation.expires_at,
            Organization.name,
            Location.name,
        )
        .join(Notification, Notification.notification_id == PushDelivery.notification_id)
        .join(Reservation, Reservation.reservation_id == Notification.reservation_id)
        .join(Location, Location.location_id == Reservation.location_id)
        .join(Organization, Organization.organization_id == Reservation.pharmacy_organization_id)
        .where(PushDelivery.status == "pending")
        .order_by(PushDelivery.notification_id)
        .limit(limit)
        .with_for_update(of=PushDelivery, skip_locked=True)
    ).all()
    return [
        _Pending(notification_id=r[0], attempts=r[1], user_id=r[2], kind=r[3], created_at=r[4],
                 reference=r[5], expires_at=r[6], pharmacy=_pharmacy_label(r[7], r[8]))
        for r in rows
    ]


def _attach_devices(db: Session, pending: list[_Pending]) -> None:
    user_ids = {p.user_id for p in pending}
    devices = db.scalars(select(PushDevice).where(PushDevice.user_id.in_(user_ids))).all()
    by_user: dict[int, list[PushDevice]] = defaultdict(list)
    for device in devices:
        by_user[device.user_id].append(device)
    for p in pending:
        # Only phones registered (to this account) before the event.
        p.devices = [d for d in by_user[p.user_id] if d.created_at <= p.created_at]


def _send(provider, pending: list[_Pending], result: DeliveryResult) -> set[str]:
    """Send every message; returns the tokens Expo reported as gone."""
    outgoing: list[tuple[_Pending, PushMessage]] = []
    for p in pending:
        for device in p.devices:
            title, body = messages.render(p.kind, device.locale, reference=p.reference,
                                          pharmacy=p.pharmacy, expires_at=p.expires_at)
            data = {"url": f"/reservation/{p.reference}", "reference": p.reference, "kind": p.kind}
            outgoing.append((p, PushMessage(to=device.token, title=title, body=body, data=data)))
    gone: set[str] = set()
    for start in range(0, len(outgoing), MAX_BATCH):
        chunk = outgoing[start:start + MAX_BATCH]
        try:
            tickets = provider.send([m for _, m in chunk])
        except PushUnavailable as exc:
            for p, _ in chunk:
                p.retryable = exc.reason[:40]
            continue
        except Exception as exc:  # noqa: BLE001 - recorded and bounded by MAX_ATTEMPTS, never repeated blindly
            for p, _ in chunk:
                p.retryable = f"error:{type(exc).__name__}"[:40]
            continue
        for (p, message), ticket in zip(chunk, tickets):
            if ticket.ok:
                p.accepted += 1
                result.messages += 1
            elif ticket.device_gone:
                gone.add(message.to)
                p.error = p.error or "DeviceNotRegistered"
            elif ticket.error in RETRYABLE_TICKET_ERRORS:
                p.retryable = ticket.error
            else:
                p.error = (ticket.error or "error")[:40]
    return gone


def _record(db: Session, pending: list[_Pending], result: DeliveryResult) -> None:
    for p in pending:
        values: dict = {"updated_at": func.clock_timestamp()}
        if not p.devices:
            values["status"] = "no_device"
            result.no_device += 1
        elif p.accepted:
            values.update(status="sent", accepted=p.accepted, attempts=p.attempts + 1)
            result.sent += 1
        elif p.retryable and p.attempts + 1 < MAX_ATTEMPTS:
            values.update(attempts=p.attempts + 1, last_error=p.retryable)
            result.retry += 1
        else:
            values.update(status="failed", attempts=p.attempts + 1, last_error=p.retryable or p.error)
            result.failed += 1
        db.execute(update(PushDelivery).where(PushDelivery.notification_id == p.notification_id).values(**values))


def deliver_pending(db: Session, *, limit: int = 200) -> DeliveryResult:
    """Queue and send what is due (see the module docstring). Commits."""
    result = DeliveryResult()
    try:
        provider = get_push_provider()
    except PushNotConfigured as exc:
        result.skipped = str(exc)
        return result
    try:
        result.queued = _queue_new(db)
        db.commit()
        result.given_up = _give_up_stale(db)
        pending = _claim(db, limit)
        result.claimed = len(pending)
        if pending:
            _attach_devices(db, pending)
            gone = _send(provider, pending, result)
            _record(db, pending, result)
            if gone:
                removed = db.execute(
                    delete(PushDevice).where(PushDevice.token.in_(gone)).returning(PushDevice.push_device_id)
                )
                result.devices_removed = len(removed.all())
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return result


def deliver_pending_in_background() -> None:
    """For FastAPI background tasks and scripts: its own session, never raises,
    logs counts only (no token, reference or text)."""
    try:
        with SessionLocal() as db:
            result = deliver_pending(db)
        if result.claimed or result.queued or result.given_up:
            logger.info("Push delivery: %s", result.as_log())
    except Exception as exc:  # noqa: BLE001 - a notification must never break anything
        logger.warning("Push delivery failed: %s", type(exc).__name__)


__all__ = [
    "DeliveryResult",
    "deliver_pending",
    "deliver_pending_in_background",
    "register_device",
    "unregister_device",
]
