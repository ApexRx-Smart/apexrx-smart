"""push notifications to the patient app

* push_device: the phones a patient account receives push notifications on,
  one row per Expo push token. A token belongs to one account at a time: when
  another account registers it (the phone changed hands), it moves to that
  account and only receives what happens from then on (created_at is reset).
  Rows go when the patient signs out on that phone, when Expo reports the
  token as no longer registered, or with the account (ON DELETE CASCADE).
* push_delivery: one row per patient notification that was considered for a
  push (the outbox). Claimed rows are locked while they are sent, so two
  senders never send the same notification; ``attempts`` bounds the retries
  when the Expo Push Service is unreachable.

Rows hold ids, a token, a platform and a language only, never patient or
medicine details. Nothing existing changes, and notifications already in the
database are never pushed (only those created after a phone registered).

Revision ID: e2a8c5f1b9d4
Revises: d5f1b8c3a7e2
Create Date: 2026-11-29 10:00:00
"""

from typing import Sequence, Union

from alembic import op

revision: str = "e2a8c5f1b9d4"
down_revision: Union[str, Sequence[str], None] = "d5f1b8c3a7e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE push_device (
            push_device_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            user_id        BIGINT NOT NULL REFERENCES app_user (user_id) ON DELETE CASCADE,
            token          VARCHAR(255) NOT NULL,
            platform       VARCHAR(10) NOT NULL,
            locale         VARCHAR(5) NOT NULL DEFAULT 'en',
            created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_push_device_token UNIQUE (token),
            CONSTRAINT push_device_platform_check CHECK (platform IN ('ios', 'android')),
            CONSTRAINT push_device_locale_check CHECK (locale IN ('en', 'fr', 'rw')),
            CONSTRAINT push_device_token_check CHECK (token ~ '^Expo(nent)?PushToken\\[[A-Za-z0-9_-]{10,200}\\]$')
        );
        CREATE INDEX idx_push_device_user ON push_device (user_id, created_at);

        CREATE TABLE push_delivery (
            notification_id BIGINT PRIMARY KEY REFERENCES notification (notification_id) ON DELETE CASCADE,
            status          VARCHAR(12) NOT NULL DEFAULT 'pending',
            attempts        SMALLINT NOT NULL DEFAULT 0,
            accepted        SMALLINT NOT NULL DEFAULT 0,
            last_error      VARCHAR(40),
            created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT push_delivery_status_check
                CHECK (status IN ('pending', 'sent', 'no_device', 'failed', 'given_up'))
        );
        CREATE INDEX idx_push_delivery_pending ON push_delivery (notification_id) WHERE status = 'pending';

        -- Finding patient notifications not considered yet (recent ones only).
        CREATE INDEX idx_notification_patient_created ON notification (created_at)
            WHERE recipient_user_id IS NOT NULL;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX IF EXISTS idx_notification_patient_created;
        DROP TABLE IF EXISTS push_delivery;
        DROP TABLE IF EXISTS push_device;
        """
    )
