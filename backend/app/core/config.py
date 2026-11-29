import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

MIN_JWT_SECRET_LENGTH = 32
# Example/placeholder values that must never sign real tokens.
KNOWN_PLACEHOLDER_SECRETS = frozenset(
    {
        "replace-with-a-long-random-secret",
        "test-secret-key-that-is-long-enough",
        "secret",
        "changeme",
        "change-me",
    }
)
PLACEHOLDER_MARKERS = ("replace-with", "change-me", "changeme", "placeholder", "your-secret", "your_secret")


class Settings(BaseSettings):
    # "production" unless explicitly set: development-only behaviour (the mock
    # email provider, the /dev endpoints) is never enabled by accident.
    app_env: Literal["development", "test", "production"] = "production"

    database_url: str
    # Validated by _strong_jwt_secret: at least 32 characters, not a placeholder.
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    # Access tokens are short-lived and renewed by real user activity
    # (POST /auth/session/activity). Each one names a server-side session
    # (auth_session) that is checked on every request, so a token stops working
    # as soon as its session is signed out, idle too long or past its maximum age.
    access_token_expire_minutes: int = Field(default=30, gt=0)
    # Signed out after this long without user activity (clicks, typing,
    # navigation; background requests do not count). Default 30 minutes.
    session_idle_timeout_minutes: int = Field(default=30, ge=1, le=24 * 60)
    # Absolute limit: sign in again after this long, however active.
    session_max_age_hours: int = Field(default=12, ge=1, le=24 * 30)

    # Comma-separated list in the environment, e.g.
    # CORS_ORIGINS=http://localhost:5501,http://127.0.0.1:5501
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://127.0.0.1:5501",
        "http://localhost:5501",
    ]

    # Organization verification documents.
    upload_dir: Path = BACKEND_DIR / "uploads"
    max_upload_size_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    allowed_document_mime_types: Annotated[list[str], NoDecode] = [
        "application/pdf",
        "image/jpeg",
        "image/png",
    ]

    # Where document files live. "auto" uses Supabase Storage when SUPABASE_URL
    # and SUPABASE_SECRET_KEY are set, and the local upload_dir otherwise
    # (local development and tests). Metadata always stays in PostgreSQL.
    document_storage: Literal["auto", "supabase", "local"] = "auto"
    supabase_url: str | None = None
    # Server-side only: never sent to the browser or written to logs.
    supabase_secret_key: SecretStr | None = None
    supabase_bucket_name: str = "organization-documents"
    supabase_timeout_seconds: int = Field(default=20, gt=0)

    # Login throttling (failed attempts in a moving window). The counters live in
    # RATE_LIMIT_STORAGE_URI: "memory://" (per process, reset on restart) or e.g.
    # "redis://host:6379" when running several instances.
    login_max_failures_per_account: int = Field(default=5, ge=1)
    login_max_failures_per_ip: int = Field(default=20, ge=1)
    login_failure_window_seconds: int = Field(default=900, ge=1)
    # Lifetime of the "known browser" tokens that keep the owner able to sign
    # in while their account is locked by someone else's wrong passwords.
    device_token_max_age_days: int = Field(default=90, ge=1)
    rate_limit_storage_uri: str = "memory://"
    # Header holding the real client IP. Only set it to a header that the proxy
    # in front of the app is VERIFIED to overwrite on every request (see
    # tools/render-ip-check); otherwise clients can choose their own rate-limit
    # key. Never X-Forwarded-For. Unset (the safe default): the TCP peer is
    # used, and per-IP limiting is skipped when that peer is a private proxy.
    trusted_client_ip_header: str | None = None

    # Default currency for offers and purchase orders (ISO 4217).
    default_currency: str = "RWF"
    # Patient reservations: open (pending or confirmed) reservations one patient
    # may hold at once, a spam control. The value awaits product-owner approval.
    reservation_max_open_per_patient: int = Field(default=3, ge=1, le=50)
    # Most one reservation may ask for, when the medicine has no limit of its own.
    reservation_default_max_quantity: int = Field(default=5, ge=1, le=1000)
    # Reservations recorded as expired per transaction by app/scripts/expire_reservations.py.
    reservation_expiry_batch_size: int = Field(default=200, ge=1, le=1000)

    # Email delivery is temporarily disabled (no real provider is integrated;
    # see app/services/email/__init__.py). Email verification is therefore not
    # required by default. Setting this to true without an email provider
    # blocks new organizations (logged at startup).
    email_verification_required: bool = False
    # Development and tests only: "mock" keeps messages in memory (refused in
    # production). Unset: email features report themselves as unavailable.
    email_provider: str | None = None
    # Where the frontend is served; used for links inside emails (development
    # and tests while email is disabled).
    frontend_base_url: str = "http://127.0.0.1:5501"
    email_verification_ttl_minutes: int = Field(default=24 * 60, ge=10, le=7 * 24 * 60)
    email_verification_resend_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    email_verification_max_sends_per_user_per_hour: int = Field(default=5, ge=1)
    email_verification_max_sends_per_ip_per_hour: int = Field(default=20, ge=1)

    # Staff invitations (app/services/invitations.py).
    invitation_ttl_hours: int = Field(default=72, ge=1, le=24 * 30)
    invitation_resend_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    invitation_max_per_organization_per_hour: int = Field(default=30, ge=1)

    # Password reset (app/services/password_reset.py).
    password_reset_ttl_minutes: int = Field(default=60, ge=5, le=24 * 60)
    password_reset_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    password_reset_max_per_user_per_hour: int = Field(default=3, ge=1)
    password_reset_max_per_ip_per_hour: int = Field(default=10, ge=1)

    # Phone numbers: parsed with this default region, and only numbers from these
    # regions are accepted (ISO 3166 codes, comma-separated).
    phone_default_region: str = "RW"
    phone_allowed_regions: Annotated[list[str], NoDecode] = ["RW"]

    # Phone verification by SMS one-time code (app/services/otp.py). ApexRX
    # generates, stores (HMAC only), expires and checks every code; the SMS
    # provider only delivers it.
    # When true, accounts created from now on (sign-up, accepted staff
    # invitations) are locked until their mobile number is verified, and an
    # existing account that changes its number must verify the new one.
    # Accounts created while it is false, and admins made by create_admin, are
    # never locked. Turn it on only with a LIVE SMS provider: sandbox messages
    # never reach a phone.
    phone_verification_required: bool = False
    # "esms" (eSMS Africa), or "mock" (development and tests only: messages are
    # kept in memory; refused in production). Unset: SMS is unavailable.
    sms_provider: str | None = None
    # Push notifications to the patient app (app/services/push). "expo" sends
    # through the Expo Push Service; "mock" (development and tests only) keeps
    # them in memory. Unset: nothing is sent, notifications stay in the app.
    push_provider: str | None = None
    # Optional Expo access token ("enhanced security for push" in the Expo
    # dashboard). Server-side only; required once that setting is switched on.
    expo_access_token: SecretStr | None = None
    expo_push_timeout_seconds: float = Field(default=10, gt=0, le=60)
    # A notification not delivered within this many hours (Expo unreachable)
    # is given up: news that old is no longer worth a phone alert.
    push_max_age_hours: int = Field(default=24, ge=1, le=72)
    # Phones (push tokens) kept per patient account; the oldest goes first.
    push_max_devices_per_user: int = Field(default=10, ge=1, le=50)

    # Keyed HMAC for stored codes and client IPs. Server-side only (Render
    # environment), at least 32 characters, never the JWT secret.
    otp_hmac_secret: SecretStr | None = None
    otp_ttl_seconds: int = Field(default=300, ge=60, le=3600)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    otp_resend_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    otp_max_sends_per_phone_per_hour: int = Field(default=5, ge=1)
    otp_max_sends_per_user_per_hour: int = Field(default=5, ge=1)
    otp_max_sends_per_ip_per_hour: int = Field(default=20, ge=1)
    # Wrong codes per account per hour across all of its codes (brute force over
    # several codes); verifying is refused for the rest of the hour after that.
    otp_max_failed_attempts_per_user_per_hour: int = Field(default=15, ge=1)
    # Every SMS code sent by the platform per hour: a ceiling on cost and on SMS
    # pumping from many fresh accounts.
    otp_max_sends_global_per_hour: int = Field(default=300, ge=1)

    # eSMS Africa (https://docs.esmsafrica.io). The mode must match the key:
    # "sandbox" with an esms_test_ key (free, simulated, nothing reaches a phone)
    # or "live" with an esms_live_ key.
    esms_mode: Literal["sandbox", "live"] = "sandbox"
    esms_api_key: SecretStr | None = None
    esms_base_url: str = "https://sms.esmsafrica.io/api"
    # Optional: an approved sender ID (letters, digits, hyphen; up to 11).
    # Unset: eSMS uses the route's default sender where one exists.
    esms_sender_id: str | None = None
    esms_timeout_seconds: float = Field(default=10, gt=0, le=60)
    # Signing secret for eSMS delivery-report webhooks (POST /webhooks/esms/delivery).
    # Unset: the webhook answers 404.
    esms_webhook_secret: SecretStr | None = None

    # How pharmacies and suppliers reach ApexRX about their application (shown
    # on the application status page). Unset: the page shows no contact details.
    support_contact_email: str | None = None
    support_contact_phone: str | None = None

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Never echo submitted values (e.g. the JWT secret) in validation errors.
        hide_input_in_errors=True,
    )

    @field_validator("jwt_secret_key")
    @classmethod
    def _strong_jwt_secret(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("JWT_SECRET_KEY is empty. Set it to a long random value.")
        lowered = value.strip().lower()
        if lowered in KNOWN_PLACEHOLDER_SECRETS or any(marker in lowered for marker in PLACEHOLDER_MARKERS):
            raise ValueError(
                "JWT_SECRET_KEY is a placeholder/example value. Generate a real one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        if len(value) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters long.")
        return value

    @field_validator("phone_allowed_regions")
    @classmethod
    def _upper_regions(cls, value: list[str]) -> list[str]:
        regions = [r.strip().upper() for r in value if r.strip()]
        if not regions:
            raise ValueError("PHONE_ALLOWED_REGIONS must list at least one region, e.g. RW.")
        return regions

    @field_validator("esms_sender_id", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().rstrip("/") or None
        return value

    @field_validator("esms_sender_id")
    @classmethod
    def _sender_id(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Za-z0-9-]{1,11}", value):
            raise ValueError("ESMS_SENDER_ID must be 1-11 letters, digits or hyphens.")
        return value

    @field_validator("esms_base_url", mode="before")
    @classmethod
    def _esms_https(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "https://sms.esmsafrica.io/api"  # blank means the documented default
        if not isinstance(value, str):
            return value
        value = value.strip().rstrip("/")
        if not value.startswith("https://"):
            raise ValueError("ESMS_BASE_URL must start with https://.")
        return value

    @field_validator("otp_hmac_secret")
    @classmethod
    def _strong_otp_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        raw = value.get_secret_value()
        lowered = raw.strip().lower()
        if lowered in KNOWN_PLACEHOLDER_SECRETS or any(marker in lowered for marker in PLACEHOLDER_MARKERS):
            raise ValueError("OTP_HMAC_SECRET is a placeholder value. Generate a real one.")
        if len(raw) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(f"OTP_HMAC_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters long.")
        return value

    @field_validator("email_provider", "sms_provider", "push_provider", mode="before")
    @classmethod
    def _normalize_provider(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() or None
        return value

    @field_validator("frontend_base_url")
    @classmethod
    def _frontend_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value.startswith(("https://", "http://")):
            raise ValueError("FRONTEND_BASE_URL must start with https:// (or http:// for local development).")
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @field_validator("trusted_client_ip_header", mode="before")
    @classmethod
    def _blank_header_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        if isinstance(value, str) and value.strip().lower() == "x-forwarded-for":
            raise ValueError("TRUSTED_CLIENT_IP_HEADER must not be X-Forwarded-For (clients can forge it).")
        return value.strip() if isinstance(value, str) else value

    @field_validator("cors_origins", "allowed_document_mime_types", "phone_allowed_regions", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


settings = Settings()
