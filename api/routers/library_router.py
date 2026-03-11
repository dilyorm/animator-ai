"""Library router — image and SFX private/public libraries."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.config import settings
from api.database import get_db
from api.db_models import ImageAsset, SFXAsset, User
from api.dependencies import get_current_user, get_optional_user

router = APIRouter(prefix="/library", tags=["library"])

# Storage roots (served as static files at /static/library/...)
_IMG_DIR = settings.base_dir / "static" / "library" / "images"
_SFX_DIR = settings.base_dir / "static" / "library" / "sfx"
_IMG_DIR.mkdir(parents=True, exist_ok=True)
_SFX_DIR.mkdir(parents=True, exist_ok=True)

_ALLOWED_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
_ALLOWED_SFX_EXT = {".wav", ".mp3", ".ogg", ".flac"}


# ── Response Models ───────────────────────────────────────────────────────────


class ImageOut(BaseModel):
    id: str
    original_name: str
    url: str
    tags: list[str]
    is_public: bool
    bg_removed: bool
    file_size: int
    created_at: str
    owner_username: str
    is_mine: bool


class SFXOut(BaseModel):
    id: str
    original_name: str
    url: str
    category: str
    duration_ms: int
    tags: list[str]
    is_public: bool
    file_size: int
    created_at: str
    owner_username: str
    is_mine: bool


def _img_to_out(img: ImageAsset, current_user_id: str) -> ImageOut:
    return ImageOut(
        id=img.id,
        original_name=img.original_name,
        url=img.url_path,
        tags=json.loads(img.tags),
        is_public=img.is_public,
        bg_removed=img.bg_removed,
        file_size=img.file_size,
        created_at=img.created_at.isoformat(),
        owner_username=img.owner.username if img.owner else "",
        is_mine=img.user_id == current_user_id,
    )


def _sfx_to_out(sfx: SFXAsset, current_user_id: str) -> SFXOut:
    return SFXOut(
        id=sfx.id,
        original_name=sfx.original_name,
        url=sfx.url_path,
        category=sfx.category,
        duration_ms=sfx.duration_ms,
        tags=json.loads(sfx.tags),
        is_public=sfx.is_public,
        file_size=sfx.file_size,
        created_at=sfx.created_at.isoformat(),
        owner_username=sfx.owner.username if sfx.owner else "",
        is_mine=sfx.user_id == current_user_id,
    )


# ── Image endpoints ───────────────────────────────────────────────────────────


@router.get("/images", response_model=list[ImageOut])
async def list_my_images(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the authenticated user's images."""
    result = await db.execute(
        select(ImageAsset)
        .where(ImageAsset.user_id == current_user.id)
        .order_by(ImageAsset.created_at.desc())
    )
    items = result.scalars().all()
    for i in items:
        await db.refresh(i, ["owner"])
    return [_img_to_out(i, current_user.id) for i in items]


@router.get("/images/public", response_model=list[ImageOut])
async def list_public_images(
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """List all publicly shared images."""
    result = await db.execute(
        select(ImageAsset)
        .where(ImageAsset.is_public == True)
        .order_by(ImageAsset.created_at.desc())
    )
    items = result.scalars().all()
    for i in items:
        await db.refresh(i, ["owner"])
    uid = current_user.id if current_user else ""
    return [_img_to_out(i, uid) for i in items]


@router.post("/images/upload", response_model=ImageOut, status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    tags: str = Form(""),
    remove_bg: bool = Form(False),
    is_public: bool = Form(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload an image to the user's private library."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = Path(file.filename).suffix.lower()
    if ext not in _ALLOWED_IMAGE_EXT:
        raise HTTPException(status_code=400, detail=f"Invalid type. Allowed: {_ALLOWED_IMAGE_EXT}")

    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 20MB)")

    uid_prefix = uuid.uuid4().hex[:12]
    stored_name = f"{uid_prefix}_{file.filename}"
    save_path = _IMG_DIR / stored_name
    save_path.write_bytes(data)
    bg_removed = False

    if remove_bg and ext in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            from core.image_generator import ImageGenerator
            gen = ImageGenerator(output_dir=_IMG_DIR)
            nobg = gen._remove_background(save_path)
            if nobg:
                save_path = nobg
                stored_name = save_path.name
                bg_removed = True
        except Exception:
            pass

    url_path = f"/static/library/images/{stored_name}"
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    asset = ImageAsset(
        user_id=current_user.id,
        filename=stored_name,
        original_name=file.filename,
        file_path=str(save_path),
        url_path=url_path,
        tags=json.dumps(tag_list),
        is_public=is_public,
        bg_removed=bg_removed,
        file_size=len(data),
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset, ["owner"])
    return _img_to_out(asset, current_user.id)


@router.post("/images/{image_id}/publish", response_model=ImageOut)
async def toggle_publish_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ImageAsset).where(ImageAsset.id == image_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Image not found")
    if asset.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your image")
    asset.is_public = not asset.is_public
    await db.commit()
    await db.refresh(asset, ["owner"])
    return _img_to_out(asset, current_user.id)


@router.delete("/images/{image_id}", status_code=204)
async def delete_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ImageAsset).where(ImageAsset.id == image_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Image not found")
    if asset.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your image")
    try:
        Path(asset.file_path).unlink(missing_ok=True)
    except Exception:
        pass
    await db.delete(asset)
    await db.commit()


# ── SFX endpoints ─────────────────────────────────────────────────────────────


@router.get("/sfx", response_model=list[SFXOut])
async def list_my_sfx(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(SFXAsset)
        .where(SFXAsset.user_id == current_user.id)
        .order_by(SFXAsset.created_at.desc())
    )
    items = result.scalars().all()
    for i in items:
        await db.refresh(i, ["owner"])
    return [_sfx_to_out(i, current_user.id) for i in items]


@router.get("/sfx/public", response_model=list[SFXOut])
async def list_public_sfx(
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    result = await db.execute(
        select(SFXAsset)
        .where(SFXAsset.is_public == True)
        .order_by(SFXAsset.created_at.desc())
    )
    items = result.scalars().all()
    for i in items:
        await db.refresh(i, ["owner"])
    uid = current_user.id if current_user else ""
    return [_sfx_to_out(i, uid) for i in items]


@router.post("/sfx/upload", response_model=SFXOut, status_code=201)
async def upload_sfx(
    file: UploadFile = File(...),
    category: str = Form("transition"),
    tags: str = Form(""),
    is_public: bool = Form(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = Path(file.filename).suffix.lower()
    if ext not in _ALLOWED_SFX_EXT:
        raise HTTPException(status_code=400, detail=f"Invalid type. Allowed: {_ALLOWED_SFX_EXT}")

    data = await file.read()
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 50MB)")

    uid_prefix = uuid.uuid4().hex[:12]
    stored_name = f"{uid_prefix}_{file.filename}"
    save_path = _SFX_DIR / stored_name
    save_path.write_bytes(data)

    # Get duration via pydub
    duration_ms = 0
    try:
        from pydub import AudioSegment
        seg = AudioSegment.from_file(str(save_path))
        duration_ms = len(seg)
    except Exception:
        pass

    url_path = f"/static/library/sfx/{stored_name}"
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    asset = SFXAsset(
        user_id=current_user.id,
        filename=stored_name,
        original_name=file.filename,
        file_path=str(save_path),
        url_path=url_path,
        category=category,
        duration_ms=duration_ms,
        tags=json.dumps(tag_list),
        is_public=is_public,
        file_size=len(data),
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset, ["owner"])
    return _sfx_to_out(asset, current_user.id)


@router.post("/sfx/{sfx_id}/publish", response_model=SFXOut)
async def toggle_publish_sfx(
    sfx_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(SFXAsset).where(SFXAsset.id == sfx_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="SFX not found")
    if asset.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your SFX")
    asset.is_public = not asset.is_public
    await db.commit()
    await db.refresh(asset, ["owner"])
    return _sfx_to_out(asset, current_user.id)


@router.delete("/sfx/{sfx_id}", status_code=204)
async def delete_sfx(
    sfx_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(SFXAsset).where(SFXAsset.id == sfx_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="SFX not found")
    if asset.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your SFX")
    try:
        Path(asset.file_path).unlink(missing_ok=True)
    except Exception:
        pass
    await db.delete(asset)
    await db.commit()
