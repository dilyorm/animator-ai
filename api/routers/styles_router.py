"""Styles router — CRUD for user motion design style presets."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.database import get_db
from api.db_models import Style, User
from api.dependencies import get_current_user

router = APIRouter(prefix="/styles", tags=["styles"])


# ── Models ────────────────────────────────────────────────────────────────────


class StyleConfig(BaseModel):
    primary_color: str = "#6366F1"
    secondary_color: str = "#8B5CF6"
    accent_color: str = "#F59E0B"
    background_color: str = "#0F172A"
    animation_speed: str = "normal"   # slow | normal | fast
    vibe_keywords: str = ""           # e.g. "sleek, corporate, blue"
    font_style: str = "modern"        # modern | elegant | bold | minimal


class StyleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    config: StyleConfig = Field(default_factory=StyleConfig)
    is_public: bool = False


class StyleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=80)
    description: Optional[str] = None
    config: Optional[StyleConfig] = None
    is_public: Optional[bool] = None


class StyleOut(BaseModel):
    id: str
    name: str
    description: str
    config: dict
    is_public: bool
    created_at: str
    owner_username: str
    is_mine: bool


def _to_out(style: Style, current_user_id: str) -> StyleOut:
    return StyleOut(
        id=style.id,
        name=style.name,
        description=style.description,
        config=json.loads(style.config),
        is_public=style.is_public,
        created_at=style.created_at.isoformat(),
        owner_username=style.owner.username if style.owner else "",
        is_mine=style.user_id == current_user_id,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.get("", response_model=list[StyleOut])
async def list_styles(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the user's own styles plus all public styles."""
    result = await db.execute(
        select(Style)
        .where(or_(Style.user_id == current_user.id, Style.is_public == True))
        .order_by(Style.created_at.desc())
    )
    styles = result.scalars().all()
    # Eagerly load owners to avoid lazy-load issues
    for s in styles:
        await db.refresh(s, ["owner"])
    return [_to_out(s, current_user.id) for s in styles]


@router.post("", response_model=StyleOut, status_code=201)
async def create_style(
    body: StyleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    style = Style(
        user_id=current_user.id,
        name=body.name,
        description=body.description,
        config=json.dumps(body.config.model_dump()),
        is_public=body.is_public,
    )
    db.add(style)
    await db.commit()
    await db.refresh(style, ["owner"])
    return _to_out(style, current_user.id)


@router.put("/{style_id}", response_model=StyleOut)
async def update_style(
    style_id: str,
    body: StyleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Style).where(Style.id == style_id))
    style = result.scalar_one_or_none()
    if not style:
        raise HTTPException(status_code=404, detail="Style not found")
    if style.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your style")

    if body.name is not None:
        style.name = body.name
    if body.description is not None:
        style.description = body.description
    if body.config is not None:
        style.config = json.dumps(body.config.model_dump())
    if body.is_public is not None:
        style.is_public = body.is_public

    await db.commit()
    await db.refresh(style, ["owner"])
    return _to_out(style, current_user.id)


@router.delete("/{style_id}", status_code=204)
async def delete_style(
    style_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Style).where(Style.id == style_id))
    style = result.scalar_one_or_none()
    if not style:
        raise HTTPException(status_code=404, detail="Style not found")
    if style.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your style")
    await db.delete(style)
    await db.commit()


@router.post("/{style_id}/publish", response_model=StyleOut)
async def toggle_publish_style(
    style_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Toggle public/private visibility."""
    result = await db.execute(select(Style).where(Style.id == style_id))
    style = result.scalar_one_or_none()
    if not style:
        raise HTTPException(status_code=404, detail="Style not found")
    if style.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your style")
    style.is_public = not style.is_public
    await db.commit()
    await db.refresh(style, ["owner"])
    return _to_out(style, current_user.id)
