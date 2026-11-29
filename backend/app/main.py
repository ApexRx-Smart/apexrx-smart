import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import (
    admin,
    auth,
    catalogue,
    dev,
    email_verification,
    insights,
    inventory,
    invitations,
    messaging,
    orders,
    organizations,
    password_reset,
    phone_verification,
    procurement,
    push,
    reservations,
    search,
)
from app.core import schema
from app.core.config import settings
from app.core.database import engine
from app.core.errors import AppError, register_error_handlers
from app.services.email import email_configuration_problem
from app.services.push import push_configuration_problem
from app.services.sms import sms_configuration_problem, sms_is_sandbox

logging.basicConfig(level=logging.INFO)

API_DESCRIPTION = """
ApexRx connects patients with pharmacies that report a medicine as available,
and pharmacies with suppliers that stock it.

* **Patients** search without an account (`/search`).
* **Pharmacies and suppliers** register an organization, upload verification
  documents, add staff, record stock and prices, and exchange purchase orders.
* **ApexRx admins** verify organizations and maintain the shared catalogue.

Authenticate with `POST /auth/login` and send `Authorization: Bearer <token>`.
"""

app = FastAPI(
    title="ApexRx API",
    description=API_DESCRIPTION,
    version="0.2.0",
    openapi_tags=[
        {"name": "Health"},
        {"name": "Authentication", "description": "Accounts and sessions"},
        {"name": "Search", "description": "Public patient search (no account)"},
        {"name": "Catalogue", "description": "Shared medicine catalogue"},
        {"name": "Organizations", "description": "Registration, members, locations, documents"},
        {"name": "Inventory", "description": "Stock and offers per location"},
        {"name": "Supplier discovery", "description": "Pharmacies search supplier stock"},
        {"name": "Purchase orders", "description": "Pharmacy to supplier ordering"},
        {"name": "Patient reservations", "description": "Patients reserve one medicine at one branch"},
        {"name": "Pharmacy reservations", "description": "Pharmacies confirm, decline, cancel and collect"},
        {"name": "Reservation settings", "description": "Medicine classification and branch unit acknowledgement"},
        {"name": "Admin", "description": "Platform administration"},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

register_error_handlers(app)


@app.middleware("http")
async def no_store_for_signed_in_requests(request, call_next):
    """Responses to signed-in requests hold private data: never cache them, so
    nothing is shown again from a cache after signing out."""
    response = await call_next(request)
    if request.headers.get("authorization"):
        response.headers["Cache-Control"] = "no-store"
    return response

_log = logging.getLogger("apexrx")

# Development behaviour (mock email, /dev endpoints) must never run on the hosted
# service: refuse to start rather than expose test verification links.
if os.environ.get("RENDER") and not settings.is_production:
    raise RuntimeError(
        f"APP_ENV={settings.app_env!r} on Render. The hosted service must run with APP_ENV=production."
    )

# Code that expects a newer schema than the database has breaks sign-in and
# every user query; say so loudly at startup (the service keeps running so
# public search stays up, and /health reports 503 until it is fixed).
try:
    with engine.connect() as _connection:
        _schema_problem = schema.schema_problem(_connection)
    if _schema_problem:
        _log.critical(_schema_problem)
except SQLAlchemyError as _exc:
    _log.error("Could not check the database schema version at startup: %s", type(_exc).__name__)

_email_problem = email_configuration_problem()
if _email_problem and settings.email_verification_required:
    _log.warning(
        "EMAIL_VERIFICATION_REQUIRED is true but email is unavailable (%s): new pharmacies and "
        "suppliers cannot register. Unset it while email delivery is disabled.",
        _email_problem,
    )
elif _email_problem:
    _log.info(
        "Email delivery is disabled (%s). Email verification is not required, \"Forgot password?\" "
        "answers 503 and staff invitations are shared as links by the inviter.",
        _email_problem,
    )

# Phone verification: sandbox codes never reach a phone, so requiring
# verification in production with a sandbox key would lock every new account.
# Refuse to start instead (Render keeps the previous deploy running).
if settings.phone_verification_required and settings.is_production and sms_is_sandbox():
    raise RuntimeError(
        "PHONE_VERIFICATION_REQUIRED=true needs live SMS in production (ESMS_MODE=live with an esms_live_ key): "
        "sandbox codes never reach a phone."
    )
_sms_problem = sms_configuration_problem()
if _sms_problem and settings.phone_verification_required:
    _log.critical(
        "PHONE_VERIFICATION_REQUIRED is true but SMS codes cannot be sent (%s): new accounts cannot be "
        "verified. Fix the SMS settings or unset PHONE_VERIFICATION_REQUIRED.", _sms_problem,
    )
elif _sms_problem:
    _log.info("SMS phone verification is unavailable (%s). It is not required.", _sms_problem)
elif sms_is_sandbox():
    _log.warning("SMS codes use the eSMS Africa SANDBOX: they are simulated and never reach a phone.")

_push_problem = push_configuration_problem()
if _push_problem:
    _log.info("Push notifications to the patient app are off (%s). They stay visible in the app.", _push_problem)

if os.environ.get("RENDER") and not settings.trusted_client_ip_header:
    logging.getLogger("apexrx").warning(
        "TRUSTED_CLIENT_IP_HEADER is not set: on Render every request comes from a private proxy address, "
        "so per-IP login limiting is inactive (per-account and per-device limits still apply). Only set it "
        "after verifying that the proxy overwrites the header (see tools/render-ip-check)."
    )

app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(email_verification.router, prefix="/auth/email", tags=["Email verification"])
app.include_router(phone_verification.router, prefix="/auth/phone", tags=["Phone verification"])
app.include_router(phone_verification.webhook_router, prefix="/webhooks", tags=["Webhooks"])
app.include_router(password_reset.router, prefix="/auth/password", tags=["Password reset"])
app.include_router(search.router, prefix="/search", tags=["Search"])
app.include_router(catalogue.router, prefix="/catalogue", tags=["Catalogue"])
app.include_router(organizations.router, prefix="/organizations", tags=["Organizations"])
app.include_router(invitations.router, prefix="/organizations", tags=["Staff invitations"])
app.include_router(invitations.public_router, prefix="/invitations", tags=["Staff invitations"])
app.include_router(inventory.router, prefix="/organizations", tags=["Inventory"])
app.include_router(insights.router, prefix="/organizations", tags=["Dashboard insights"])
app.include_router(search.supplier_router, prefix="/supplier-offers", tags=["Supplier discovery"])
app.include_router(orders.router, prefix="/purchase-orders", tags=["Purchase orders"])
app.include_router(procurement.router, prefix="/procurement-requests", tags=["Procurement requests"])
app.include_router(messaging.router, prefix="/conversations", tags=["Messaging"])
app.include_router(messaging.notifications_router, prefix="/notifications", tags=["Notifications"])
app.include_router(reservations.patient_router, prefix="/reservations", tags=["Patient reservations"])
app.include_router(reservations.pharmacy_router, prefix="/organizations", tags=["Pharmacy reservations"])
app.include_router(reservations.settings_router, prefix="/catalogue", tags=["Reservation settings"])
app.include_router(push.router, prefix="/push-devices", tags=["Push notifications"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])
app.include_router(search.legacy_router, tags=["Search"])
if not settings.is_production:
    # Development/test only (the endpoint also refuses in production itself).
    app.include_router(dev.router, prefix="/dev", tags=["Development only"])


@app.get("/health", tags=["Health"])
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            problem = schema.schema_problem(connection)
    except SQLAlchemyError:
        raise AppError("Database unavailable.", status_code=503) from None
    if problem:
        raise AppError(problem, status_code=503, extra={"database": "connected", "schema": "outdated"})
    return {"status": "healthy", "database": "connected", "schema": "up to date"}
