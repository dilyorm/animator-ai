"""Configuration and settings."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-pro-preview"          # Primary code generation model
    gemini_code_model: str = "gemini-3.1-pro-preview"     # Manim code generation
    gemini_flash_model: str = "gemini-2.5-flash"                # Fast context analysis
    gemini_image_model: str = "gemini-2.5-flash-image"

    # Freesound (for SFX curation only)
    freesound_api_key: str = ""

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Rendering defaults
    output_dir: Path = Path("./output")
    max_retries: int = 3
    default_width: int = 1920
    default_height: int = 1080
    default_fps: int = 30

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Auth
    jwt_secret: str = "change-me-in-production-use-a-long-random-string"

    # Paths
    base_dir: Path = _BASE_DIR
    sfx_dir: Path = _BASE_DIR / "sfx"
    templates_dir: Path = _BASE_DIR / "templates"
    assets_dir: Path = _BASE_DIR / "assets"
    remotion_dir: Path = _BASE_DIR / "remotion-app"
    uploads_dir: Path = _BASE_DIR / "static" / "uploads"

    # Image processing
    remove_bg_enabled: bool = True          # Auto-remove backgrounds from generated images
    remove_bg_threshold: int = 10          # Alpha threshold (0-255) for bg removal edge refinement

    # Cleanup
    video_retention_hours: int = 24

    model_config = SettingsConfigDict(
        env_file=str(_BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()

# Ensure required directories exist
for _d in (
    settings.output_dir,
    settings.assets_dir,
    settings.uploads_dir,
    settings.base_dir / "static" / "library" / "images",
    settings.base_dir / "static" / "library" / "sfx",
):
    _d.mkdir(parents=True, exist_ok=True)
