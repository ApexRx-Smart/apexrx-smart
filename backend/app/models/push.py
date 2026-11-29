"""Push notifications to the patient app: the registered phones and the
delivery outbox. See migration e2a8c5f1b9d4 and app/services/push."""

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at_column, identity_pk


class PushDevice(Base):
    __tablename__ = "push_device"

    push_device_id: Mapped[int] = identity_pk()
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("app_user.user_id"), nullable=False)
    token: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(String(10), nullable=False)
    locale: Mapped[str] = mapped_column(String(5), nullable=False, server_default=text("'en'"))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = created_at_column()


class PushDelivery(Base):
    __tablename__ = "push_delivery"

    notification_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("notification.notification_id"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'pending'"))
    attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    accepted: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    last_error: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = created_at_column()
