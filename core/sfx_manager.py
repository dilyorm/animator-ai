"""Sound effects manager — catalog loading, selection, and matching."""

from __future__ import annotations

import json
import logging
import random
import shutil
from pathlib import Path

from pydub import AudioSegment

from api.config import settings
from api.models import (
    AnimationEvent,
    SFXCategory,
    SFXCue,
    SFXEntry,
    SFXIntensity,
    SFXPlacement,
)

logger = logging.getLogger(__name__)

# ── Event → SFX Category mapping ──────────────────────────────────────────────

EVENT_TO_CATEGORY: dict[AnimationEvent, list[SFXCategory]] = {
    AnimationEvent.FLY_IN: [SFXCategory.WHOOSH],
    AnimationEvent.FLY_OUT: [SFXCategory.WHOOSH],
    AnimationEvent.POP_IN: [SFXCategory.POP, SFXCategory.CLICK],
    AnimationEvent.SCALE_UP: [SFXCategory.WHOOSH, SFXCategory.POP],
    AnimationEvent.SCALE_DOWN: [SFXCategory.WHOOSH],
    AnimationEvent.FADE_IN: [SFXCategory.SPARKLE],
    AnimationEvent.FADE_OUT: [SFXCategory.REVERSE],
    AnimationEvent.SLIDE_IN: [SFXCategory.WHOOSH],
    AnimationEvent.SLIDE_OUT: [SFXCategory.WHOOSH, SFXCategory.REVERSE],
    AnimationEvent.SCENE_TRANSITION: [SFXCategory.TRANSITION],
    AnimationEvent.TEXT_REVEAL: [SFXCategory.CLICK, SFXCategory.SPARKLE],
    AnimationEvent.TEXT_TYPEWRITER: [SFXCategory.TYPING],
    AnimationEvent.LOGO_REVEAL: [SFXCategory.RISER, SFXCategory.BOOM, SFXCategory.SPARKLE],
    AnimationEvent.EMPHASIS: [SFXCategory.IMPACT, SFXCategory.BOOM],
    AnimationEvent.BOUNCE: [SFXCategory.POP, SFXCategory.IMPACT],
    AnimationEvent.ROTATE: [SFXCategory.WHOOSH],
    AnimationEvent.MORPH: [SFXCategory.TRANSITION, SFXCategory.SPARKLE],
    AnimationEvent.DRAW: [SFXCategory.CLICK],
    AnimationEvent.PARTICLE_BURST: [SFXCategory.SPARKLE, SFXCategory.POP],
    AnimationEvent.BACKGROUND_LOOP: [SFXCategory.AMBIENT],
}

# ── Intensity ordering for matching ────────────────────────────────────────────

INTENSITY_ORDER = {
    SFXIntensity.LOW: 0,
    SFXIntensity.MEDIUM: 1,
    SFXIntensity.HIGH: 2,
}


class SFXManager:
    """Manages the sound effects library: loading, searching, selecting."""

    def __init__(self, sfx_dir: Path | None = None):
        self.sfx_dir = sfx_dir or settings.sfx_dir
        self.catalog: list[SFXEntry] = []
        self._load_catalogs()

    def _load_catalogs(self) -> None:
        """Load both bundled and custom catalogs."""
        # Load bundled catalog
        catalog_path = self.sfx_dir / "catalog.json"
        if catalog_path.exists():
            with open(catalog_path) as f:
                data = json.load(f)
            for entry in data.get("sounds", []):
                try:
                    self.catalog.append(SFXEntry(**entry))
                except Exception as e:
                    logger.warning(f"Skipping invalid SFX entry: {e}")

        # Load custom catalog
        custom_path = self.sfx_dir / "custom" / "custom_catalog.json"
        if custom_path.exists():
            with open(custom_path) as f:
                data = json.load(f)
            for entry in data.get("sounds", []):
                try:
                    self.catalog.append(SFXEntry(**entry))
                except Exception as e:
                    logger.warning(f"Skipping invalid custom SFX entry: {e}")

        logger.info(f"Loaded {len(self.catalog)} sound effects")

    def get_by_id(self, sfx_id: str) -> SFXEntry | None:
        """Get a specific SFX entry by ID."""
        for entry in self.catalog:
            if entry.id == sfx_id:
                return entry
        return None

    def search(
        self,
        category: SFXCategory | None = None,
        intensity: SFXIntensity | None = None,
        tags: list[str] | None = None,
        max_duration_ms: int | None = None,
    ) -> list[SFXEntry]:
        """Search the catalog with filters."""
        results = self.catalog

        if category:
            results = [e for e in results if e.category == category]

        if intensity:
            results = [e for e in results if e.intensity == intensity]

        if tags:
            tag_set = set(t.lower() for t in tags)
            results = [e for e in results if tag_set & set(t.lower() for t in e.tags)]

        if max_duration_ms:
            results = [e for e in results if e.duration_ms <= max_duration_ms]

        return results

    def select_for_event(
        self,
        event: AnimationEvent,
        intensity: SFXIntensity = SFXIntensity.MEDIUM,
    ) -> SFXEntry | None:
        """Select the best SFX for an animation event using tag-based matching."""
        categories = EVENT_TO_CATEGORY.get(event, [])
        if not categories:
            logger.warning(f"No SFX category mapping for event: {event}")
            return None

        # Search across mapped categories, prefer exact intensity match
        candidates: list[SFXEntry] = []
        for cat in categories:
            exact = self.search(category=cat, intensity=intensity)
            if exact:
                candidates.extend(exact)

        # Fallback: any intensity in the category
        if not candidates:
            for cat in categories:
                fallback = self.search(category=cat)
                if fallback:
                    # Sort by intensity proximity
                    target = INTENSITY_ORDER[intensity]
                    fallback.sort(
                        key=lambda e: abs(INTENSITY_ORDER[e.intensity] - target)
                    )
                    candidates.extend(fallback)

        if not candidates:
            logger.warning(f"No SFX found for event: {event}")
            return None

        # Pick randomly from top candidates for variation
        top = candidates[: min(3, len(candidates))]
        return random.choice(top)

    def select_for_cues(self, cues: list[SFXCue]) -> list[SFXPlacement]:
        """Select and place SFX for a list of animation cues."""
        placements: list[SFXPlacement] = []
        used_ids: set[str] = set()

        for cue in cues:
            entry = self.select_for_event(cue.event, cue.intensity)
            if not entry:
                continue

            # Avoid repeating the same SFX consecutively if alternatives exist
            if entry.id in used_ids:
                alt_categories = EVENT_TO_CATEGORY.get(cue.event, [])
                for cat in alt_categories:
                    alts = [
                        e
                        for e in self.search(category=cat)
                        if e.id not in used_ids
                    ]
                    if alts:
                        entry = random.choice(alts)
                        break

            used_ids.add(entry.id)

            # Calculate timing offset
            # Whooshes: start 50ms before visual
            # Impacts: align to exact timestamp
            # Risers: start earlier to build up
            offset_ms = 0
            if entry.category == SFXCategory.WHOOSH:
                offset_ms = -50
            elif entry.category == SFXCategory.RISER:
                offset_ms = -int(entry.duration_ms * 0.8)  # Start riser early

            start_ms = max(0, int(cue.timestamp_s * 1000) + offset_ms)

            # Volume based on intensity and whether it's background
            volume = 0.8
            if cue.event == AnimationEvent.BACKGROUND_LOOP:
                volume = 0.3
            elif cue.intensity == SFXIntensity.LOW:
                volume = 0.5
            elif cue.intensity == SFXIntensity.HIGH:
                volume = 1.0

            placements.append(
                SFXPlacement(
                    sfx_id=entry.id,
                    file=entry.file,
                    start_ms=start_ms,
                    volume=volume,
                    fade_in_ms=30 if entry.category != SFXCategory.IMPACT else 0,
                    fade_out_ms=50,
                )
            )

        return placements

    def get_full_path(self, relative_file: str) -> Path:
        """Get the absolute path for an SFX file."""
        return self.sfx_dir / relative_file

    def add_custom_sfx(
        self,
        file_data: bytes,
        filename: str,
        category: SFXCategory,
        tags: list[str],
        description: str = "",
    ) -> SFXEntry:
        """Add a user-uploaded sound effect to the custom catalog."""
        custom_dir = self.sfx_dir / "custom"
        custom_dir.mkdir(parents=True, exist_ok=True)

        # Save file
        safe_name = filename.replace(" ", "_").lower()
        dest_path = custom_dir / safe_name
        with open(dest_path, "wb") as f:
            f.write(file_data)

        # Get duration via pydub
        try:
            audio = AudioSegment.from_file(dest_path)
            duration_ms = len(audio)
        except Exception:
            duration_ms = 0

        # Create entry
        sfx_id = f"custom_{Path(safe_name).stem}"
        entry = SFXEntry(
            id=sfx_id,
            file=f"custom/{safe_name}",
            category=category,
            tags=tags,
            duration_ms=duration_ms,
            intensity=SFXIntensity.MEDIUM,
            energy="neutral",
            license="custom",
            source="user_upload",
            description=description,
        )

        # Add to catalog
        self.catalog.append(entry)

        # Persist to custom_catalog.json
        custom_catalog_path = custom_dir / "custom_catalog.json"
        if custom_catalog_path.exists():
            with open(custom_catalog_path) as f:
                data = json.load(f)
        else:
            data = {"version": "1.0.0", "description": "User-uploaded custom sound effects", "sounds": []}

        data["sounds"].append(entry.model_dump())
        with open(custom_catalog_path, "w") as f:
            json.dump(data, f, indent=2)

        logger.info(f"Added custom SFX: {sfx_id}")
        return entry

    def get_catalog_summary(self) -> str:
        """Get a text summary of the catalog for LLM context."""
        lines = ["Available Sound Effects Library:"]
        by_category: dict[str, list[SFXEntry]] = {}
        for entry in self.catalog:
            cat = entry.category.value
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(entry)

        for cat, entries in sorted(by_category.items()):
            lines.append(f"\n{cat.upper()} ({len(entries)} sounds):")
            for e in entries:
                lines.append(
                    f"  - {e.id}: {e.description} "
                    f"[{e.intensity.value}, {e.duration_ms}ms, tags: {', '.join(e.tags)}]"
                )

        return "\n".join(lines)
