"""Database tables. See docs/schema.sql for the equivalent PostgreSQL DDL."""
from datetime import date, datetime, timezone

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

TYPES = ("lost", "found")
CATEGORIES = ("electronics", "documents", "keys", "bags", "clothing", "accessories", "books", "other")
ITEM_STATUSES = ("active", "resolved")
CLAIM_STATUSES = ("pending", "approved", "rejected", "withdrawn")
ROLES = ("user", "admin")


def utcnow():
    return datetime.now(timezone.utc)


def _in(column, values):
    return f"{column} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    items: Mapped[list["Item"]] = relationship(back_populates="owner")


class Location(Base):
    """Campus places students pick from, so filtering by location is exact."""
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint(_in("type", TYPES), name="ck_items_type"),
        CheckConstraint(_in("category", CATEGORIES), name="ck_items_category"),
        CheckConstraint(_in("status", ITEM_STATUSES), name="ck_items_status"),
        CheckConstraint("type = 'found' OR secret_detail IS NULL", name="ck_items_secret_only_found"),
        Index("ix_items_status_type", "status", "type"),
        Index("ix_items_category", "category"),
        Index("ix_items_date", "date"),
        Index("ix_items_owner", "owner_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), nullable=False)
    location_detail: Mapped[str | None] = mapped_column(String(120))
    date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")
    secret_detail: Mapped[str | None] = mapped_column(String(200))
    verification_prompt: Mapped[str | None] = mapped_column(String(200))
    photo_path: Mapped[str | None] = mapped_column(String(255))
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User] = relationship(back_populates="items")
    location: Mapped[Location] = relationship()
    claims: Mapped[list["Claim"]] = relationship(back_populates="item", cascade="all, delete-orphan",
                                                 passive_deletes=True)


class Claim(Base):
    """An owner's request to get a found item back. The finder approves or rejects it."""
    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint(_in("status", CLAIM_STATUSES), name="ck_claims_status"),
        Index("ix_claims_item", "item_id"),
        Index("ix_claims_claimant", "claimant_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False)
    claimant_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    verification_answer: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    item: Mapped[Item] = relationship(back_populates="claims")
    claimant: Mapped[User] = relationship()


class Match(Base):
    """An AI-suggested pairing of a lost item with a found item."""
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("lost_item_id", "found_item_id", name="uq_matches_pair"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_matches_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lost_item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    found_item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)  # "gemini" or "fallback"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    lost_item: Mapped[Item] = relationship(foreign_keys=[lost_item_id])
    found_item: Mapped[Item] = relationship(foreign_keys=[found_item_id])


class Alert(Base):
    """Every alert the monitor raised, and whether Telegram accepted it."""
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(10), nullable=False)  # ALERT, WARNING, INFO
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    delivered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
