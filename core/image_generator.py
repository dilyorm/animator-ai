"""Image Generator — AI image generation via Gemini for animation assets.

When the animation needs images (logos, illustrations, backgrounds),
this module generates them using Gemini's image generation capabilities
and saves them as assets for the rendering pipeline.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from io import BytesIO

from api.config import settings
from core.gemini_client import get_client

logger = logging.getLogger(__name__)


class ImageGenerator:
    """Generates images using Gemini for use in animations."""

    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir / "generated_images"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate(
        self,
        prompt: str,
        style: str = "modern",
        width: int = 1024,
        height: int = 1024,
        background: str = "transparent",
        remove_bg: bool = False,
    ) -> Path | None:
        """Generate an image using Gemini and save it locally.

        Args:
            prompt: Description of the desired image.
            style: Visual style hint (modern, minimal, bold, etc.).
            width: Desired width (may not be exact).
            height: Desired height (may not be exact).
            background: Background preference (transparent, white, dark).
            remove_bg: If True, remove the background using rembg after generation.

        Returns:
            Path to the saved image, or None if generation failed.
        """
        try:
            client = get_client()

            enhanced_prompt = (
                f"Generate a clean, professional {style} style illustration: {prompt}. "
                f"The image should be suitable for a motion graphics video. "
                f"Clean edges, high contrast, {background} background if possible. "
                f"No text unless specifically requested. Minimal, elegant design."
            )

            response = client.models.generate_content(
                model=settings.gemini_image_model,
                contents=enhanced_prompt,
                config={
                    "response_modalities": ["TEXT", "IMAGE"],
                },
            )

            # Extract image from response
            if response.candidates and response.candidates[0].content:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, "inline_data") and part.inline_data:
                        image_data = part.inline_data.data
                        mime_type = part.inline_data.mime_type or "image/png"

                        # Determine extension
                        ext = ".png"
                        if "jpeg" in mime_type or "jpg" in mime_type:
                            ext = ".jpg"
                        elif "webp" in mime_type:
                            ext = ".webp"

                        # Save (resolve to absolute so ImageMobject paths work
                        # when Manim renders from a different temp directory)
                        img_id = str(uuid.uuid4())[:8]
                        img_path = (self.output_dir / f"gen_{img_id}{ext}").resolve()
                        img_path.write_bytes(image_data)

                        logger.info(f"Generated image: {img_path} ({len(image_data)} bytes)")

                        # Background removal via rembg (always saved as PNG for alpha support)
                        if remove_bg or settings.remove_bg_enabled:
                            try:
                                bg_removed = self._remove_background(img_path)
                                if bg_removed:
                                    img_path = bg_removed
                            except Exception as e:
                                logger.warning(f"Background removal failed, keeping original: {e}")

                        # Optimize with Pillow if available
                        try:
                            optimized = self._optimize_image(img_path, width, height)
                            if optimized:
                                return optimized
                        except Exception as e:
                            logger.warning(f"Image optimization failed, using raw: {e}")

                        return img_path

            logger.warning("No image data in Gemini response")
            return None

        except Exception as e:
            logger.error(f"Image generation failed: {e}")
            return None

    async def generate_for_manifest(
        self,
        descriptions: list[str],
        style: str = "modern",
        remove_bg: bool = True,
    ) -> list[str]:
        """Generate multiple images for a manifest.

        Args:
            descriptions: List of image descriptions.
            style: Visual style.
            remove_bg: Remove backgrounds from generated images (default True).

        Returns:
            List of file paths (as strings) for successfully generated images.
        """
        paths: list[str] = []
        for desc in descriptions:
            path = await self.generate(prompt=desc, style=style, remove_bg=remove_bg)
            if path:
                paths.append(str(path))
            else:
                paths.append("")  # Placeholder for failed generations
        return paths

    def _remove_background(self, image_path: Path) -> Path | None:
        """Remove the background from an image using rembg.

        Returns:
            Path to the background-free PNG, or None if rembg is unavailable.
        """
        try:
            from rembg import remove as rembg_remove
            from PIL import Image

            with Image.open(image_path) as img:
                result = rembg_remove(img)

            nobg_path = image_path.with_suffix("").with_name(
                image_path.stem + "_nobg.png"
            )
            result.save(nobg_path, "PNG")
            logger.info(f"Background removed: {nobg_path}")
            return nobg_path

        except ImportError:
            logger.debug("rembg not installed, skipping background removal")
            return None
        except Exception as e:
            logger.warning(f"Background removal error: {e}")
            return None

    def _optimize_image(
        self,
        image_path: Path,
        target_width: int = 1024,
        target_height: int = 1024,
    ) -> Path | None:
        """Optimize an image: resize if too large, compress for rendering performance."""
        try:
            from PIL import Image

            img = Image.open(image_path)

            # Don't upscale, only downscale
            if img.width > target_width * 1.5 or img.height > target_height * 1.5:
                img.thumbnail((target_width, target_height), Image.Resampling.LANCZOS)

                optimized_path = image_path.with_suffix(".opt.png")
                img.save(optimized_path, "PNG", optimize=True)
                logger.info(
                    f"Optimized image: {img.width}x{img.height}, "
                    f"{optimized_path.stat().st_size} bytes"
                )
                return optimized_path

            return image_path

        except ImportError:
            logger.debug("Pillow not installed, skipping image optimization")
            return None
        except Exception as e:
            logger.warning(f"Image optimization error: {e}")
            return None


class AssetAnalyzer:
    """Analyze uploaded images for auto-theming."""

    @staticmethod
    def extract_dominant_colors(image_path: str | Path, num_colors: int = 5) -> list[str]:
        """Extract dominant colors from an image for auto-theming.

        Returns a list of hex color strings.
        """
        try:
            from PIL import Image

            img = Image.open(image_path)
            img = img.convert("RGB")
            img.thumbnail((150, 150))  # Small for fast processing

            # Simple color quantization
            pixels = list(img.getdata())
            if not pixels:
                return ["#3A86FF"]

            # Use PIL's quantize method for color extraction
            quantized = img.quantize(colors=num_colors, method=Image.Quantize.MEDIANCUT)
            palette = quantized.getpalette()

            if not palette:
                return ["#3A86FF"]

            colors = []
            for i in range(0, min(num_colors * 3, len(palette)), 3):
                r, g, b = palette[i], palette[i + 1], palette[i + 2]
                hex_color = f"#{r:02X}{g:02X}{b:02X}"
                colors.append(hex_color)

            logger.info(f"Extracted colors from {image_path}: {colors}")
            return colors if colors else ["#3A86FF"]

        except ImportError:
            logger.debug("Pillow not installed, returning default color")
            return ["#3A86FF"]
        except Exception as e:
            logger.warning(f"Color extraction failed: {e}")
            return ["#3A86FF"]

    @staticmethod
    def get_auto_theme(colors: list[str]) -> dict:
        """Generate a theme from extracted colors.

        Takes dominant colors and produces a coherent palette for the manifest.
        """
        if not colors:
            return {
                "primary": "#3A86FF",
                "secondary": "#00D4FF",
                "accent": "#E94560",
                "background": "#0A0E27",
                "text_color": "#FFFFFF",
            }

        primary = colors[0]

        # Determine if the primary color is light or dark
        r, g, b = int(primary[1:3], 16), int(primary[3:5], 16), int(primary[5:7], 16)
        luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255

        if luminance > 0.5:
            # Light primary — use dark background
            background = "#0A0E27"
            text_color = "#FFFFFF"
        else:
            # Dark primary — also use dark background (looks better for video)
            background = "#0A0E27"
            text_color = "#FFFFFF"

        secondary = colors[1] if len(colors) > 1 else _lighten_color(primary, 0.3)
        accent = colors[2] if len(colors) > 2 else _complement_color(primary)

        return {
            "primary": primary,
            "secondary": secondary,
            "accent": accent,
            "background": background,
            "text_color": text_color,
        }


def _lighten_color(hex_color: str, factor: float = 0.3) -> str:
    """Lighten a hex color by a factor."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    r = min(255, int(r + (255 - r) * factor))
    g = min(255, int(g + (255 - g) * factor))
    b = min(255, int(b + (255 - b) * factor))
    return f"#{r:02X}{g:02X}{b:02X}"


def _complement_color(hex_color: str) -> str:
    """Get a complementary color."""
    r = 255 - int(hex_color[1:3], 16)
    g = 255 - int(hex_color[3:5], 16)
    b = 255 - int(hex_color[5:7], 16)
    return f"#{r:02X}{g:02X}{b:02X}"
