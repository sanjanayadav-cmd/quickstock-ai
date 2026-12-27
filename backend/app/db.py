"""SQLAlchemy database setup and ORM models (SQLite locally, Neon Postgres in prod)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import DateTime, Float, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import settings


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    DEMO = "DEMO"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=UserRole.MANAGER.value)
    default_store_id: Mapped[str] = mapped_column(String(20), nullable=False, default="STR01")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class OrderEvent(Base):
    __tablename__ = "order_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    item_id: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    revenue_inr: Mapped[float] = mapped_column(Float, nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="walk_in")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True, nullable=False
    )


class UsageCounter(Base):
    """Privacy-friendly aggregate counters (ZERO personal data, IPs, emails, or cookies)."""

    __tablename__ = "usage_counters"

    metric_name: Mapped[str] = mapped_column(String(40), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


def increment_usage_counter(db: Session, metric_name: str, amount: int = 1) -> int:
    allowed = {"visits", "demo_logins", "copilot_questions", "csv_uploads"}
    if metric_name not in allowed:
        raise ValueError(f"Unsupported metric: {metric_name}")
    row = db.get(UsageCounter, metric_name)
    if row is None:
        row = UsageCounter(
            metric_name=metric_name,
            count=max(0, amount),
            updated_at=datetime.now(timezone.utc),
        )
        db.add(row)
    else:
        row.count += max(0, amount)
        row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return row.count


def get_usage_counters(db: Session) -> dict[str, int]:
    defaults = {"visits": 0, "demo_logins": 0, "copilot_questions": 0, "csv_uploads": 0}
    rows = db.scalars(select(UsageCounter)).all()
    for r in rows:
        defaults[r.metric_name] = int(r.count)
    return defaults


def _normalize_db_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        from pathlib import Path

        default_db = (Path(__file__).resolve().parents[1] / "quickstock.db").as_posix()
        return f"sqlite:///{default_db}"
    # Neon / Render sometimes provide postgres:// or plain postgresql://
    # Normalize explicitly to postgresql+psycopg:// for psycopg v3 (SQLAlchemy 2.0 & 2.1 compatible)
    if cleaned.startswith("postgres://"):
        return cleaned.replace("postgres://", "postgresql+psycopg://", 1)
    if cleaned.startswith("postgresql://"):
        return cleaned.replace("postgresql://", "postgresql+psycopg://", 1)
    return cleaned


_db_url = _normalize_db_url(settings.database_url)
_connect_args = {"check_same_thread": False} if _db_url.startswith("sqlite") else {}
engine = create_engine(_db_url, connect_args=_connect_args, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """Create tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_default_users(db: Session) -> None:
    """Idempotently ensure demo & admin accounts exist for zero-friction onboarding."""
    from app.security import hash_password

    defaults = [
        ("demo@quickstock.ai", "Demo Store Manager", "demo-readonly-pass-2026", UserRole.DEMO.value, "STR01"),
        ("manager@quickstock.ai", "Asha Kirana Manager", "Manager@QuickStock2026", UserRole.MANAGER.value, "STR01"),
        ("admin@quickstock.ai", "QuickStock Admin", "Admin@QuickStock2026", UserRole.ADMIN.value, "STR02"),
    ]
    changed = False
    for email, name, raw_pw, role, store_id in defaults:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is None:
            db.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(raw_pw),
                    role=role,
                    default_store_id=store_id,
                )
            )
            changed = True
    if changed:
        db.commit()
