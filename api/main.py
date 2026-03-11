"""FastAPI application — main entry point and routes."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.config import settings
from api.database import get_db, init_db
from api.db_models import ImageAsset, Style
from api.dependencies import get_current_user, get_optional_user
from api.db_models import User
from api.job_store import create_job_store
from api.models import (
    GenerateRequest,
    JobResponse,
    JobState,
    JobStatus,
    JobStatusResponse,
    RefineRequest,
    SFXCategory,
    SFXUploadResponse,
    UploadAssetResponse,
)
from api.routers.auth_router import router as auth_router
from api.routers.library_router import router as library_router
from api.routers.styles_router import router as styles_router
from core.pipeline import Pipeline
from core.sfx_manager import SFXManager
from core.image_generator import AssetAnalyzer

# ── Logging ────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── App ────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Animator — AI Motion Design Generator",
    description="Generate professional motion design videos from text prompts",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the static UI
_static_dir = Path(__file__).resolve().parent.parent / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

# ── Lifespan ───────────────────────────────────────────────────────────────────

@app.on_event("startup")
async def on_startup():
    await init_db()
    logger.info("Database initialized")

# ── Routers ────────────────────────────────────────────────────────────────────

app.include_router(auth_router)
app.include_router(styles_router)
app.include_router(library_router)

# ── Shared State ───────────────────────────────────────────────────────────────

job_store = create_job_store()
pipeline = Pipeline()
sfx_manager = SFXManager()

_running_tasks: dict[str, asyncio.Task] = {}


# ── Background Task Runner ────────────────────────────────────────────────────

async def _run_pipeline(job_id: str) -> None:
    """Run the generation pipeline as a background task."""
    job = await job_store.get(job_id)
    if not job:
        logger.error(f"Job {job_id} not found for pipeline execution")
        return

    async def on_update(updated_job: JobState) -> None:
        await job_store.save(updated_job)

    result = await pipeline.run(job, on_update=on_update)
    await job_store.save(result)
    _running_tasks.pop(job_id, None)


# ── Routes ─────────────────────────────────────────────────────────────────────


@app.get("/")
async def root():
    return {
        "service": "Animator — AI Motion Design Generator",
        "status": "running",
        "version": "0.2.0",
    }


@app.get("/ui", include_in_schema=False)
async def ui():
    ui_path = _static_dir / "index.html"
    if not ui_path.exists():
        raise HTTPException(status_code=404, detail="UI not found")
    return FileResponse(str(ui_path))


@app.post("/generate", response_model=JobResponse)
async def generate(
    request: GenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Submit a motion design generation job.

    If authenticated, the user's style preset and library images are applied.
    """
    prompt = request.prompt
    brand_colors = list(request.brand_colors)
    uploaded_assets = list(request.uploaded_assets)

    # ── Apply user style preset ──────────────────────────────────────────────
    if request.style_id and current_user:
        result = await db.execute(select(Style).where(Style.id == request.style_id))
        style_row = result.scalar_one_or_none()
        if style_row and (style_row.user_id == current_user.id or style_row.is_public):
            cfg = json.loads(style_row.config)
            # Merge style colors into brand_colors
            for key in ("primary_color", "secondary_color", "accent_color"):
                val = cfg.get(key, "")
                if val and val not in brand_colors:
                    brand_colors.append(val)
            # Append vibe keywords to prompt
            vibe = cfg.get("vibe_keywords", "").strip()
            if vibe:
                prompt = f"{prompt}. Style: {vibe}"

    # ── Resolve library images ────────────────────────────────────────────────
    if request.library_image_ids and current_user:
        for img_id in request.library_image_ids:
            result = await db.execute(select(ImageAsset).where(ImageAsset.id == img_id))
            img = result.scalar_one_or_none()
            if img and (img.user_id == current_user.id or img.is_public):
                uploaded_assets.append(img.file_path)

    # ── Create and enqueue job ────────────────────────────────────────────────
    job = JobState(
        prompt=prompt,
        duration=request.duration,
        style=request.style,
        aspect_ratio=request.aspect_ratio,
        include_sfx=request.include_sfx,
        uploaded_assets=uploaded_assets,
        brand_colors=brand_colors,
        style_id=request.style_id,
        library_image_ids=request.library_image_ids,
    )
    await job_store.save(job)

    logger.info(
        f"New job {job.job_id}: prompt='{request.prompt[:80]}', "
        f"duration={request.duration}s, style={request.style.value}"
    )

    task = asyncio.create_task(_run_pipeline(job.job_id))
    _running_tasks[job.job_id] = task

    return JobResponse(
        job_id=job.job_id,
        status=JobStatus.QUEUED,
        message="Job submitted. Poll /status/{job_id} for progress.",
    )


@app.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_status(job_id: str):
    job = await job_store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        message=job.message,
        created_at=job.created_at,
        completed_at=job.completed_at,
        error=job.error,
    )


@app.get("/download/{job_id}")
async def download(job_id: str):
    job = await job_store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.COMPLETE:
        raise HTTPException(status_code=400, detail=f"Job not complete (status: {job.status.value})")
    output_path = Path(job.output_path)
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Output file not found")
    return FileResponse(path=str(output_path), media_type="video/mp4", filename=f"animator_{job_id}.mp4")


@app.post("/refine/{job_id}", response_model=JobResponse)
async def refine(job_id: str, request: RefineRequest):
    original_job = await job_store.get(job_id)
    if not original_job:
        raise HTTPException(status_code=404, detail="Original job not found")
    if original_job.status != JobStatus.COMPLETE:
        raise HTTPException(status_code=400, detail="Can only refine completed jobs")

    new_job = JobState(
        prompt=original_job.prompt,
        duration=original_job.duration,
        style=original_job.style,
        aspect_ratio=original_job.aspect_ratio,
        include_sfx=original_job.include_sfx,
        previous_code=original_job.generated_code,
        refinement_feedback=request.feedback,
        scene_plan=original_job.scene_plan,
    )
    await job_store.save(new_job)
    logger.info(f"Refining job {job_id} → {new_job.job_id}: '{request.feedback[:80]}'")
    task = asyncio.create_task(_run_pipeline(new_job.job_id))
    _running_tasks[new_job.job_id] = task
    return JobResponse(
        job_id=new_job.job_id,
        status=JobStatus.QUEUED,
        message="Refinement job submitted.",
    )


@app.get("/sfx/catalog")
async def get_sfx_catalog():
    entries = sfx_manager.catalog
    return {
        "total": len(entries),
        "sounds": [
            {
                "id": e.id,
                "category": e.category.value,
                "tags": e.tags,
                "duration_ms": e.duration_ms,
                "intensity": e.intensity.value,
                "description": e.description,
                "license": e.license,
                "source": e.source,
            }
            for e in entries
        ],
    }


@app.post("/upload-asset", response_model=UploadAssetResponse)
async def upload_asset(
    file: UploadFile = File(...),
    remove_bg: bool = Form(False),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    allowed_extensions = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}")

    file_data = await file.read()
    if len(file_data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 20MB)")

    uploads_dir = settings.uploads_dir
    uploads_dir.mkdir(parents=True, exist_ok=True)
    import uuid as _uuid
    safe_name = f"{_uuid.uuid4().hex[:8]}_{file.filename}"
    save_path = uploads_dir / safe_name
    save_path.write_bytes(file_data)

    if remove_bg:
        try:
            from core.image_generator import ImageGenerator as _IG
            _gen = _IG(output_dir=uploads_dir)
            nobg = _gen._remove_background(save_path)
            if nobg:
                save_path = nobg
        except Exception as e:
            logger.warning(f"Background removal skipped for {file.filename}: {e}")

    extracted_colors: list[str] = []
    suggested_theme: dict[str, str] = {}
    try:
        analyzer = AssetAnalyzer()
        extracted_colors = analyzer.extract_dominant_colors(save_path, num_colors=5)
        theme = analyzer.get_auto_theme(extracted_colors)
        suggested_theme = {
            "primary": theme["primary"],
            "secondary": theme["secondary"],
            "accent": theme["accent"],
            "background": theme["background"],
            "text": theme.get("text_color", "#FFFFFF"),
        }
    except Exception as e:
        logger.warning(f"Color extraction failed for {file.filename}: {e}")

    return UploadAssetResponse(
        filename=file.filename,
        path=str(save_path),
        extracted_colors=extracted_colors,
        suggested_theme=suggested_theme,
    )


@app.post("/sfx/upload", response_model=SFXUploadResponse)
async def upload_sfx(
    file: UploadFile = File(...),
    category: SFXCategory = Form(...),
    tags: str = Form(""),
    description: str = Form(""),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    allowed_extensions = {".wav", ".mp3", ".ogg", ".flac"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}")

    file_data = await file.read()
    if len(file_data) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 50MB)")

    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    entry = sfx_manager.add_custom_sfx(
        file_data=file_data,
        filename=file.filename,
        category=category,
        tags=tag_list,
        description=description,
    )
    return SFXUploadResponse(id=entry.id, filename=file.filename, category=entry.category, duration_ms=entry.duration_ms)


@app.get("/debug/{job_id}")
async def debug_job(job_id: str):
    job = await job_store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JSONResponse({
        "job_id": job.job_id,
        "status": job.status.value,
        "prompt": job.prompt,
        "generated_code": job.generated_code or "",
        "error": job.error or "",
    })


@app.get("/jobs")
async def list_jobs(limit: int = 20):
    jobs = await job_store.list_jobs(limit=limit)
    return {
        "total": len(jobs),
        "jobs": [
            {
                "job_id": j.job_id,
                "status": j.status.value,
                "prompt": j.prompt[:100],
                "style": j.style.value,
                "created_at": j.created_at.isoformat() if j.created_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in jobs
        ],
    }


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host=settings.api_host, port=settings.api_port, reload=True)
