# Animator - AI Motion Design Generator

AI-powered REST API that generates professional motion design videos from text prompts.

## Features

- **Text-to-motion-design**: Describe what you want, get a rendered MP4
- **Dual rendering engine**: Remotion (web-modern aesthetics) + Manim (geometric/abstract)
- **Auto sound effects**: Bundled CC0 SFX library with intelligent selection
- **Professional quality**: 1080p 30fps, curated design system, animation best practices
- **Extensible SFX**: Add your own sound effects to the library

## Quick Start

```bash
# 1. Copy env file and add your Gemini API key
cp .env.example .env

# 2. Run with Docker
docker-compose up

# 3. Generate a motion design
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Modern logo reveal for TechCorp with blue gradient"}'
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/generate` | POST | Submit a generation job |
| `/status/{job_id}` | GET | Check job progress |
| `/download/{job_id}` | GET | Download rendered MP4 |
| `/refine/{job_id}` | POST | Refine with feedback |
| `/sfx/catalog` | GET | Browse SFX library |
| `/sfx/upload` | POST | Upload custom SFX |

## Architecture

```
User Prompt
  → Gemini 2.5 Pro (analyze & classify)
  → Scene Plan (JSON)
  → Gemini 2.5 Pro (generate animation code)
  → Renderer (Remotion or Manim)
  → SFX Manager (select & mix sounds)
  → FFmpeg (mux video + audio)
  → MP4 output
```

## Tech Stack

- **API**: FastAPI + Uvicorn
- **AI**: Google Gemini 2.5 Pro
- **Rendering**: Remotion (React) + Manim (Python)
- **Audio**: pydub + FFmpeg + bundled SFX library
- **Queue**: Celery + Redis
- **Deploy**: Docker Compose
