"""Design system — curated palettes, fonts, easing presets, and timing rules."""

from __future__ import annotations

# ── Color Palettes ─────────────────────────────────────────────────────────────

PALETTES: dict[str, dict] = {
    "tech_blue": {
        "name": "Tech Blue",
        "colors": ["#0A0E27", "#1A1A40", "#3A86FF", "#00D4FF", "#FFFFFF"],
        "background": "#0A0E27",
        "primary": "#3A86FF",
        "accent": "#00D4FF",
        "text": "#FFFFFF",
        "mood": "professional, futuristic, clean",
    },
    "corporate_trust": {
        "name": "Corporate Trust",
        "colors": ["#1B2838", "#2C3E50", "#2980B9", "#27AE60", "#ECF0F1"],
        "background": "#1B2838",
        "primary": "#2980B9",
        "accent": "#27AE60",
        "text": "#ECF0F1",
        "mood": "trustworthy, stable, professional",
    },
    "creative_energy": {
        "name": "Creative Energy",
        "colors": ["#1A1A2E", "#E94560", "#FF6B35", "#FFC145", "#F8F8F8"],
        "background": "#1A1A2E",
        "primary": "#E94560",
        "accent": "#FF6B35",
        "text": "#F8F8F8",
        "mood": "energetic, bold, playful",
    },
    "luxury_dark": {
        "name": "Luxury Dark",
        "colors": ["#0D0D0D", "#1A1A1A", "#C9A84C", "#E8D5A3", "#FAFAFA"],
        "background": "#0D0D0D",
        "primary": "#C9A84C",
        "accent": "#E8D5A3",
        "text": "#FAFAFA",
        "mood": "premium, elegant, sophisticated",
    },
    "warm_sunset": {
        "name": "Warm Sunset",
        "colors": ["#2D1B2E", "#8B2252", "#E85D04", "#F48C06", "#FAF3E0"],
        "background": "#2D1B2E",
        "primary": "#E85D04",
        "accent": "#F48C06",
        "text": "#FAF3E0",
        "mood": "warm, inviting, passionate",
    },
    "nature_green": {
        "name": "Nature Green",
        "colors": ["#1A2E1A", "#2D5016", "#52B788", "#95D5B2", "#F0FFF0"],
        "background": "#1A2E1A",
        "primary": "#52B788",
        "accent": "#95D5B2",
        "text": "#F0FFF0",
        "mood": "fresh, natural, calming",
    },
    "neon_cyber": {
        "name": "Neon Cyber",
        "colors": ["#0A0A0A", "#150050", "#FF00FF", "#00FFFF", "#FFFFFF"],
        "background": "#0A0A0A",
        "primary": "#FF00FF",
        "accent": "#00FFFF",
        "text": "#FFFFFF",
        "mood": "edgy, futuristic, vibrant",
    },
    "minimal_mono": {
        "name": "Minimal Mono",
        "colors": ["#FFFFFF", "#F5F5F5", "#333333", "#111111", "#000000"],
        "background": "#FFFFFF",
        "primary": "#111111",
        "accent": "#333333",
        "text": "#111111",
        "mood": "clean, minimal, modern",
    },
    "ocean_depth": {
        "name": "Ocean Depth",
        "colors": ["#0B132B", "#1C2541", "#3A506B", "#5BC0BE", "#FAFAFA"],
        "background": "#0B132B",
        "primary": "#5BC0BE",
        "accent": "#3A506B",
        "text": "#FAFAFA",
        "mood": "deep, calm, professional",
    },
    "vibrant_gradient": {
        "name": "Vibrant Gradient",
        "colors": ["#0F0C29", "#302B63", "#24243E", "#FF416C", "#FF4B2B"],
        "background": "#0F0C29",
        "primary": "#FF416C",
        "accent": "#FF4B2B",
        "text": "#FFFFFF",
        "mood": "dynamic, modern, bold",
    },
}

# ── Font Pairings ──────────────────────────────────────────────────────────────

FONT_PAIRINGS: dict[str, dict] = {
    "modern_clean": {
        "name": "Modern Clean",
        "heading": "Inter",
        "body": "Inter",
        "accent": "Space Grotesk",
        "mood": "clean, modern, tech",
    },
    "elegant_serif": {
        "name": "Elegant Serif",
        "heading": "Playfair Display",
        "body": "Lora",
        "accent": "Inter",
        "mood": "elegant, premium, editorial",
    },
    "bold_geometric": {
        "name": "Bold Geometric",
        "heading": "Montserrat",
        "body": "Open Sans",
        "accent": "Montserrat",
        "mood": "bold, strong, geometric",
    },
    "creative_contrast": {
        "name": "Creative Contrast",
        "heading": "Space Grotesk",
        "body": "DM Sans",
        "accent": "JetBrains Mono",
        "mood": "creative, techy, unique",
    },
    "corporate_pro": {
        "name": "Corporate Pro",
        "heading": "Poppins",
        "body": "Nunito",
        "accent": "Poppins",
        "mood": "professional, trustworthy, clean",
    },
    "editorial_classic": {
        "name": "Editorial Classic",
        "heading": "DM Serif Display",
        "body": "Merriweather",
        "accent": "Inter",
        "mood": "classic, editorial, refined",
    },
}

# ── Easing Presets ─────────────────────────────────────────────────────────────

EASING_PRESETS: dict[str, dict] = {
    "smooth": {
        "name": "Smooth",
        "css": "cubic-bezier(0.4, 0, 0.2, 1)",
        "description": "Standard Material Design easing — smooth acceleration and deceleration",
    },
    "ease_out": {
        "name": "Ease Out",
        "css": "cubic-bezier(0, 0, 0.2, 1)",
        "description": "Quick start, gentle landing — best for entrances",
    },
    "ease_in": {
        "name": "Ease In",
        "css": "cubic-bezier(0.4, 0, 1, 1)",
        "description": "Gentle start, fast finish — best for exits",
    },
    "spring": {
        "name": "Spring",
        "remotion": {"damping": 10, "mass": 0.5, "stiffness": 100},
        "description": "Spring physics — natural overshoot and settle",
    },
    "spring_gentle": {
        "name": "Spring Gentle",
        "remotion": {"damping": 15, "mass": 0.8, "stiffness": 80},
        "description": "Gentle spring — subtle overshoot for elegant motion",
    },
    "bounce": {
        "name": "Bounce",
        "remotion": {"damping": 8, "mass": 0.3, "stiffness": 150},
        "description": "Bouncy spring — playful, energetic feel",
    },
    "overshoot": {
        "name": "Overshoot",
        "css": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "description": "Overshoots target then settles — anticipation principle",
    },
    "sharp": {
        "name": "Sharp",
        "css": "cubic-bezier(0.4, 0, 0.6, 1)",
        "description": "Quick and precise — for UI elements",
    },
}

# ── Timing Rules ───────────────────────────────────────────────────────────────

TIMING_RULES = {
    "min_animation_duration_s": 0.3,
    "max_animation_duration_s": 2.0,
    "breathing_room_s": 0.5,  # Pause between sequential elements
    "stagger_interval_s": 0.1,  # Delay between staggered elements (0.08–0.15)
    "min_video_duration_s": 3.0,
    "max_video_duration_s": 60.0,
    "scene_transition_duration_s": 0.5,
    "text_reveal_per_char_s": 0.04,  # For character-by-character reveals
    "logo_reveal_ramp_s": 1.5,  # Build-up before logo appears
}

# ── Style → Palette/Font mapping ──────────────────────────────────────────────

STYLE_DEFAULTS: dict[str, dict] = {
    "modern": {
        "palette": "tech_blue",
        "fonts": "modern_clean",
        "easing": "spring",
    },
    "minimal": {
        "palette": "minimal_mono",
        "fonts": "modern_clean",
        "easing": "smooth",
    },
    "bold": {
        "palette": "creative_energy",
        "fonts": "bold_geometric",
        "easing": "overshoot",
    },
    "elegant": {
        "palette": "luxury_dark",
        "fonts": "elegant_serif",
        "easing": "spring_gentle",
    },
    "neon": {
        "palette": "neon_cyber",
        "fonts": "creative_contrast",
        "easing": "bounce",
    },
    "corporate": {
        "palette": "corporate_trust",
        "fonts": "corporate_pro",
        "easing": "smooth",
    },
}


def get_design_context(style: str = "modern") -> str:
    """Build a design system context string for LLM prompts."""
    defaults = STYLE_DEFAULTS.get(style, STYLE_DEFAULTS["modern"])
    palette = PALETTES[defaults["palette"]]
    fonts = FONT_PAIRINGS[defaults["fonts"]]
    easing = EASING_PRESETS[defaults["easing"]]

    return f"""
DESIGN SYSTEM:

Color Palette — {palette['name']}:
  Background: {palette['background']}
  Primary: {palette['primary']}
  Accent: {palette['accent']}
  Text: {palette['text']}
  Full palette: {', '.join(palette['colors'])}
  Mood: {palette['mood']}

Typography:
  Heading font: {fonts['heading']}
  Body font: {fonts['body']}
  Accent font: {fonts['accent']}
  Style: {fonts['mood']}

Easing — {easing['name']}:
  {easing['description']}
  {"CSS: " + easing.get('css', '') if 'css' in easing else ''}
  {"Remotion spring: " + str(easing.get('remotion', '')) if 'remotion' in easing else ''}

Timing Rules:
  - Minimum animation duration: {TIMING_RULES['min_animation_duration_s']}s
  - Breathing room between elements: {TIMING_RULES['breathing_room_s']}s
  - Stagger interval: {TIMING_RULES['stagger_interval_s']}s
  - Scene transition: {TIMING_RULES['scene_transition_duration_s']}s
  - NEVER use linear easing for UI/motion design elements
  - Always add anticipation (slight pullback) before major movements
  - Follow-through: elements should slightly overshoot then settle
  - Stagger grouped elements for visual rhythm
"""


def get_all_palettes_summary() -> str:
    """Get a summary of all available palettes for LLM context."""
    lines = ["Available Color Palettes:"]
    for key, p in PALETTES.items():
        lines.append(f"  - {key}: {p['name']} ({p['mood']}) — {', '.join(p['colors'])}")
    return "\n".join(lines)
