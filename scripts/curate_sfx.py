"""SFX Library Curator — downloads CC0 sounds from Freesound to populate the bundled library.

Usage:
    python scripts/curate_sfx.py --api-key YOUR_FREESOUND_API_KEY

This script only needs to be run once to populate the sfx/ directory.
After running, the WAV files are committed/bundled with the project.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import httpx

# Category definitions: (folder_name, search_queries, target_count)
CATEGORIES = [
    ("whooshes", ["whoosh", "swoosh", "fly-by"], 5),
    ("impacts", ["impact hit", "slam sound effect"], 3),
    ("transitions", ["transition swoosh", "swipe sound"], 3),
    ("risers", ["riser tension build", "cinematic riser"], 3),
    ("clicks", ["ui click", "button click soft"], 3),
    ("booms", ["boom cinematic", "sub drop bass"], 2),
    ("sparkles", ["sparkle shimmer", "magic chime twinkle"], 3),
    ("pops", ["pop bubble", "plop sound"], 3),
    ("ambient", ["ambient pad soft", "ambient drone"], 3),
    ("notifications", ["notification ding", "alert chime"], 2),
    ("typing", ["keyboard typing", "keystroke mechanical"], 2),
    ("reverse", ["reverse cymbal", "reverse swoosh"], 2),
]

FREESOUND_API = "https://freesound.org/apiv2"


def search_sounds(query: str, api_key: str, max_results: int = 10) -> list[dict]:
    """Search Freesound for CC0-licensed sounds."""
    params = {
        "query": query,
        "filter": "license:Creative Commons 0",
        "fields": "id,name,duration,tags,description,previews,download",
        "sort": "rating_desc",
        "page_size": max_results,
        "token": api_key,
    }

    try:
        resp = httpx.get(f"{FREESOUND_API}/search/text/", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data.get("results", [])
    except Exception as e:
        print(f"  Search failed for '{query}': {e}")
        return []


def download_sound(sound_id: int, dest_path: Path, api_key: str) -> bool:
    """Download a sound from Freesound."""
    try:
        # Get download URL
        resp = httpx.get(
            f"{FREESOUND_API}/sounds/{sound_id}/download/",
            params={"token": api_key},
            follow_redirects=True,
            timeout=60,
        )
        resp.raise_for_status()

        dest_path.write_bytes(resp.content)
        return True
    except Exception as e:
        print(f"  Download failed for sound {sound_id}: {e}")
        return False


def curate_library(api_key: str, sfx_dir: Path) -> None:
    """Download and organize the SFX library."""
    catalog_entries = []
    total_downloaded = 0

    for folder, queries, target_count in CATEGORIES:
        folder_path = sfx_dir / folder
        folder_path.mkdir(parents=True, exist_ok=True)

        print(f"\n{'='*60}")
        print(f"Category: {folder} (target: {target_count} sounds)")
        print(f"{'='*60}")

        downloaded = 0
        for query in queries:
            if downloaded >= target_count:
                break

            print(f"  Searching: '{query}'...")
            sounds = search_sounds(query, api_key, max_results=5)

            for sound in sounds:
                if downloaded >= target_count:
                    break

                sound_id = sound["id"]
                duration = sound.get("duration", 0)

                # Skip very long sounds (>10s for SFX, >30s for ambient)
                max_dur = 30 if folder == "ambient" else 10
                if duration > max_dur:
                    continue

                # Skip very short sounds (<0.05s)
                if duration < 0.05:
                    continue

                # Generate filename
                safe_name = f"{folder[:-1]}_{query.split()[0]}_{downloaded + 1:02d}"
                dest_file = folder_path / f"{safe_name}.wav"

                if dest_file.exists():
                    print(f"  Skipping {safe_name} (already exists)")
                    downloaded += 1
                    continue

                print(f"  Downloading: {sound['name'][:50]} ({duration:.1f}s)...")
                if download_sound(sound_id, dest_file, api_key):
                    downloaded += 1
                    total_downloaded += 1

                    # Build catalog entry
                    tags = sound.get("tags", [])[:8]
                    catalog_entries.append({
                        "id": safe_name,
                        "file": f"{folder}/{safe_name}.wav",
                        "category": folder.rstrip("s") if folder.endswith("s") else folder,
                        "tags": tags,
                        "duration_ms": int(duration * 1000),
                        "intensity": _guess_intensity(tags, folder),
                        "energy": _guess_energy(tags, folder),
                        "license": "CC0",
                        "source": "freesound",
                        "source_id": str(sound_id),
                        "description": sound.get("description", "")[:100],
                    })

                    # Rate limit
                    time.sleep(0.5)

        print(f"  → Downloaded {downloaded}/{target_count} for {folder}")

    # Write catalog
    catalog = {
        "version": "1.0.0",
        "description": "CC0 sound effects curated from Freesound.org",
        "sounds": catalog_entries,
    }

    catalog_path = sfx_dir / "catalog.json"
    with open(catalog_path, "w") as f:
        json.dump(catalog, f, indent=2)

    print(f"\n{'='*60}")
    print(f"Done! Downloaded {total_downloaded} sounds")
    print(f"Catalog written to {catalog_path}")
    print(f"{'='*60}")


def _guess_intensity(tags: list[str], folder: str) -> str:
    """Guess intensity from tags."""
    high_words = {"heavy", "loud", "strong", "hard", "big", "deep", "epic"}
    low_words = {"soft", "subtle", "gentle", "quiet", "light", "small"}

    tag_set = set(t.lower() for t in tags)
    if tag_set & high_words:
        return "high"
    if tag_set & low_words:
        return "low"
    return "medium"


def _guess_energy(tags: list[str], folder: str) -> str:
    """Guess energy direction."""
    if folder in ("risers", "reverse"):
        return "rising"
    if folder == "ambient":
        return "sustained"
    if folder == "booms":
        return "falling"
    return "neutral"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Curate SFX library from Freesound")
    parser.add_argument("--api-key", required=True, help="Freesound API key")
    parser.add_argument(
        "--sfx-dir",
        default=str(Path(__file__).parent.parent / "sfx"),
        help="SFX directory path",
    )
    args = parser.parse_args()

    curate_library(args.api_key, Path(args.sfx_dir))
