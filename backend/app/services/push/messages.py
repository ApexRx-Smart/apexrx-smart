"""Texts of the push notifications a patient receives, in the phone's language.

Push texts travel through Expo, Apple and Google and are shown on the lock
screen, so they name the pharmacy and the reservation reference only, never
the medicine, the quantity, the contact phone or a reason typed by the
pharmacy: the patient opens the app for those.

The Kinyarwanda texts reuse the patient app's wording and must be reviewed by
a native speaker before release, like the rest of the app's Kinyarwanda.
"""

from datetime import datetime, timedelta, timezone

# Rwanda has no daylight saving time: Central Africa Time, UTC+2 all year.
KIGALI = timezone(timedelta(hours=2))

# The patient notification kinds that are pushed (app/services/reservations.py).
PUSHED_KINDS = (
    "reservation_confirmed",
    "reservation_declined",
    "reservation_cancelled",
    "reservation_withdrawn",
    "reservation_expired",
)

TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "en": {
        "reservation_confirmed": (
            "Reservation confirmed",
            "{pharmacy} is holding your medicine. Collect it before {deadline} and show {reference}.",
        ),
        "reservation_declined": (
            "Reservation declined",
            "{pharmacy} declined your request {reference}. Open the app to see why.",
        ),
        "reservation_cancelled": (
            "Reservation cancelled",
            "{pharmacy} cancelled your reservation {reference}. Open the app to see why.",
        ),
        "reservation_withdrawn": (
            "Reservation cancelled",
            "{pharmacy} is not taking reservations for now, so {reference} was cancelled.",
        ),
        "reservation_expired": (
            "Reservation expired",
            "Your reservation {reference} at {pharmacy} has expired. You can send a new one.",
        ),
    },
    "fr": {
        "reservation_confirmed": (
            "Réservation confirmée",
            "{pharmacy} garde votre médicament. Retirez-le avant le {deadline} en présentant {reference}.",
        ),
        "reservation_declined": (
            "Réservation refusée",
            "{pharmacy} a refusé votre demande {reference}. Ouvrez l’application pour voir pourquoi.",
        ),
        "reservation_cancelled": (
            "Réservation annulée",
            "{pharmacy} a annulé votre réservation {reference}. Ouvrez l’application pour voir pourquoi.",
        ),
        "reservation_withdrawn": (
            "Réservation annulée",
            "{pharmacy} n’accepte plus de réservations pour le moment : {reference} a été annulée.",
        ),
        "reservation_expired": (
            "Réservation expirée",
            "Votre réservation {reference} chez {pharmacy} a expiré. Vous pouvez en envoyer une nouvelle.",
        ),
    },
    "rw": {
        "reservation_confirmed": (
            "Byemejwe",
            "{pharmacy} yakubikiye umuti. Jya kuwufata mbere ya {deadline}, werekane {reference}.",
        ),
        "reservation_declined": (
            "Byanzwe",
            "{pharmacy} yanze ubusabe bwawe {reference}. Fungura porogaramu urebe impamvu.",
        ),
        "reservation_cancelled": (
            "Byahagaritswe",
            "{pharmacy} yahagaritse ubusabe bwawe {reference}. Fungura porogaramu urebe impamvu.",
        ),
        "reservation_withdrawn": (
            "Byahagaritswe",
            "{pharmacy} ntiyakira ubusabe muri iki gihe, bityo {reference} bwahagaritswe.",
        ),
        "reservation_expired": (
            "Igihe cyarangiye",
            "Igihe cy’ubusabe bwawe {reference} kuri {pharmacy} cyarangiye. Ushobora kohereza ubundi.",
        ),
    },
}

LOCALES = tuple(TEXTS)


def _deadline(value: datetime | None) -> str:
    if value is None:
        return "-"
    return value.astimezone(KIGALI).strftime("%d/%m %H:%M")


def render(kind: str, locale: str, *, reference: str, pharmacy: str,
           expires_at: datetime | None) -> tuple[str, str]:
    """(title, body) for a pushed kind, in ``locale`` (English when unknown)."""
    texts = TEXTS.get(locale) or TEXTS["en"]
    title, body = texts[kind]
    # The pharmacy name is the only free text; keep the message short.
    pharmacy = " ".join(pharmacy.split())[:80] or "ApexRX"
    return title, body.format(pharmacy=pharmacy, reference=reference, deadline=_deadline(expires_at))
