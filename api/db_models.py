"""SQLAlchemy ORM models for users, styles, and media libraries."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base


def _new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_new_id)
    email: Mapped[str | None] = mapped_column(String, unique=True, index=True, nullable=True)
    username: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    styles: Mapped[list[Style]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    images: Mapped[list[ImageAsset]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    sfx_assets: Mapped[list[SFXAsset]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Style(Base):
    """User-created motion design style preset."""

    __tablename__ = "styles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_new_id)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    # JSON: {primary, secondary, accent, background, animation_speed, vibe_keywords, font_style}
    config: Mapped[str] = mapped_column(Text, default="{}")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    owner: Mapped[User] = relationship(back_populates="styles")


class ImageAsset(Base):
    """User-uploaded image in the private or public library."""

    __tablename__ = "image_assets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_new_id)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String, nullable=False)       # stored name on disk
    original_name: Mapped[str] = mapped_column(String, nullable=False)  # original upload name
    file_path: Mapped[str] = mapped_column(String, nullable=False)      # absolute path
    url_path: Mapped[str] = mapped_column(String, nullable=False)       # /static/library/images/...
    tags: Mapped[str] = mapped_column(Text, default="[]")               # JSON array of strings
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    bg_removed: Mapped[bool] = mapped_column(Boolean, default=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    owner: Mapped[User] = relationship(back_populates="images")


class SFXAsset(Base):
    """User-uploaded sound effect in the private or public library."""

    __tablename__ = "sfx_assets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_new_id)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    original_name: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    url_path: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, default="transition")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    tags: Mapped[str] = mapped_column(Text, default="[]")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    owner: Mapped[User] = relationship(back_populates="sfx_assets")
