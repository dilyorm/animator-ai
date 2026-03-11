/**
 * Shared animation utilities for all Remotion components.
 * These are the "Apple/Stripe quality" easing and interpolation helpers
 * that every component uses — hardcoded for professional motion.
 */

import {
  interpolate,
  spring,
  Easing,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// ── Easing Presets ──────────────────────────────────────────────────────────

export const EASINGS = {
  ease_out: Easing.bezier(0, 0, 0.2, 1),
  ease_in_out: Easing.bezier(0.4, 0, 0.2, 1),
  overshoot: Easing.bezier(0.34, 1.56, 0.64, 1),
  sharp: Easing.bezier(0.4, 0, 0.6, 1),
  smooth: Easing.bezier(0.25, 1, 0.5, 1),
} as const;

export type EasingKey = keyof typeof EASINGS;

export const SPRING_CONFIGS = {
  spring: { damping: 10, mass: 0.5, stiffness: 100 },
  spring_gentle: { damping: 15, mass: 0.8, stiffness: 80 },
  bounce: { damping: 8, mass: 0.3, stiffness: 150 },
} as const;

export type SpringKey = keyof typeof SPRING_CONFIGS;

// ── Shadow Presets ──────────────────────────────────────────────────────────

export const SHADOWS: Record<string, string> = {
  none: "none",
  sm: "0 1px 3px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.08)",
  md: "0 4px 12px rgba(0,0,0,0.15), 0 2px 4px rgba(0,0,0,0.1)",
  lg: "0 10px 30px rgba(0,0,0,0.2), 0 4px 8px rgba(0,0,0,0.1)",
  xl: "0 20px 60px rgba(0,0,0,0.3), 0 8px 16px rgba(0,0,0,0.15)",
  glow: "0 0 40px rgba(99,102,241,0.4), 0 0 80px rgba(99,102,241,0.2)",
};

// ── Animation Factories ─────────────────────────────────────────────────────

type AnimOpts = {
  frame: number;
  fps: number;
  startFrame: number;
  durationFrames: number;
  easing: string;
};

function getEasing(easing: string): ((t: number) => number) | undefined {
  if (easing in EASINGS) return EASINGS[easing as EasingKey];
  return EASINGS.smooth;
}

function getSpring(frame: number, fps: number, startFrame: number, easing: string): number {
  const cfg = easing in SPRING_CONFIGS
    ? SPRING_CONFIGS[easing as SpringKey]
    : SPRING_CONFIGS.spring;
  return spring({
    frame: frame - startFrame,
    fps,
    config: cfg,
  });
}

function isSpring(easing: string): boolean {
  return easing in SPRING_CONFIGS;
}

/**
 * Compute enter animation values: opacity, translateX, translateY, scale, rotate, blur.
 */
export function computeEnter(
  animType: string,
  opts: AnimOpts
): {
  opacity: number;
  translateX: number;
  translateY: number;
  scale: number;
  rotate: number;
  blur: number;
} {
  const { frame, fps, startFrame, durationFrames, easing } = opts;
  const localFrame = frame - startFrame;
  const end = startFrame + durationFrames;

  const defaults = { opacity: 1, translateX: 0, translateY: 0, scale: 1, rotate: 0, blur: 0 };

  if (frame < startFrame) {
    // Before animation starts — fully hidden
    switch (animType) {
      case "fade_in": return { ...defaults, opacity: 0 };
      case "slide_up": return { ...defaults, opacity: 0, translateY: 80 };
      case "slide_down": return { ...defaults, opacity: 0, translateY: -80 };
      case "slide_left": return { ...defaults, opacity: 0, translateX: 120 };
      case "slide_right": return { ...defaults, opacity: 0, translateX: -120 };
      case "scale_in": return { ...defaults, opacity: 0, scale: 0.3 };
      case "pop_in": return { ...defaults, opacity: 0, scale: 0 };
      case "spin_in": return { ...defaults, opacity: 0, scale: 0.5, rotate: -180 };
      case "bounce_in": return { ...defaults, opacity: 0, scale: 0.3 };
      case "blur_in": return { ...defaults, opacity: 0, blur: 20 };
      case "flip_in": return { ...defaults, opacity: 0, rotate: -90 };
      case "grow_from_center": return { ...defaults, opacity: 0, scale: 0 };
      case "wipe_in": return { ...defaults, opacity: 0 };
      case "typewriter": return { ...defaults, opacity: 0 };
      case "draw_stroke": return { ...defaults, opacity: 0 };
      default: return { ...defaults, opacity: 0 };
    }
  }

  if (frame >= end) return defaults; // Animation done

  // During animation
  let p: number;
  if (isSpring(easing)) {
    p = getSpring(frame, fps, startFrame, easing);
  } else {
    const easingFn = getEasing(easing);
    p = interpolate(localFrame, [0, durationFrames], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: easingFn,
    });
  }

  switch (animType) {
    case "fade_in":
      return { ...defaults, opacity: p };
    case "slide_up":
      return { ...defaults, opacity: p, translateY: (1 - p) * 80 };
    case "slide_down":
      return { ...defaults, opacity: p, translateY: (1 - p) * -80 };
    case "slide_left":
      return { ...defaults, opacity: p, translateX: (1 - p) * 120 };
    case "slide_right":
      return { ...defaults, opacity: p, translateX: (1 - p) * -120 };
    case "scale_in":
      return { ...defaults, opacity: p, scale: 0.3 + p * 0.7 };
    case "pop_in": {
      // Anticipation: slight squish then pop
      const overshoot = isSpring(easing)
        ? p
        : interpolate(localFrame, [0, durationFrames * 0.6, durationFrames], [0, 1.15, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
      return { ...defaults, opacity: Math.min(p * 2, 1), scale: overshoot };
    }
    case "spin_in":
      return { ...defaults, opacity: p, scale: 0.5 + p * 0.5, rotate: (1 - p) * -180 };
    case "bounce_in": {
      const bScale = isSpring(easing)
        ? p
        : interpolate(localFrame, [0, durationFrames * 0.5, durationFrames * 0.75, durationFrames], [0.3, 1.1, 0.95, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
      return { ...defaults, opacity: Math.min(p * 2, 1), scale: bScale };
    }
    case "blur_in":
      return { ...defaults, opacity: p, blur: (1 - p) * 20 };
    case "flip_in":
      return { ...defaults, opacity: p, rotate: (1 - p) * -90 };
    case "grow_from_center":
      return { ...defaults, opacity: p, scale: p };
    case "wipe_in":
      return { ...defaults, opacity: p };
    case "typewriter":
      return { ...defaults, opacity: 1 }; // handled by component
    case "draw_stroke":
      return { ...defaults, opacity: 1 }; // handled by component
    default:
      return { ...defaults, opacity: p };
  }
}

/**
 * Compute exit animation values.
 */
export function computeExit(
  animType: string,
  opts: AnimOpts
): {
  opacity: number;
  translateX: number;
  translateY: number;
  scale: number;
  rotate: number;
  blur: number;
} {
  const { frame, fps, startFrame, durationFrames, easing } = opts;
  const localFrame = frame - startFrame;
  const end = startFrame + durationFrames;
  const defaults = { opacity: 1, translateX: 0, translateY: 0, scale: 1, rotate: 0, blur: 0 };

  if (frame < startFrame) return defaults; // Before exit starts
  if (frame >= end) {
    // Fully exited
    return { opacity: 0, translateX: 0, translateY: 0, scale: 0.8, rotate: 0, blur: 0 };
  }

  let p: number;
  if (isSpring(easing)) {
    p = getSpring(frame, fps, startFrame, easing);
  } else {
    const easingFn = getEasing(easing);
    p = interpolate(localFrame, [0, durationFrames], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: easingFn,
    });
  }

  switch (animType) {
    case "fade_out":
      return { ...defaults, opacity: 1 - p };
    case "slide_out_up":
      return { ...defaults, opacity: 1 - p, translateY: p * -80 };
    case "slide_out_down":
      return { ...defaults, opacity: 1 - p, translateY: p * 80 };
    case "slide_out_left":
      return { ...defaults, opacity: 1 - p, translateX: p * -120 };
    case "slide_out_right":
      return { ...defaults, opacity: 1 - p, translateX: p * 120 };
    case "scale_out":
      return { ...defaults, opacity: 1 - p, scale: 1 - p * 0.5 };
    case "spin_out":
      return { ...defaults, opacity: 1 - p, scale: 1 - p * 0.5, rotate: p * 180 };
    default:
      return { ...defaults, opacity: 1 - p };
  }
}

/**
 * Compute loop/sustained animation values.
 */
export function computeLoop(
  animType: string,
  frame: number,
  fps: number
): {
  translateY: number;
  scale: number;
  rotate: number;
  opacity: number;
} {
  const defaults = { translateY: 0, scale: 1, rotate: 0, opacity: 1 };
  const t = frame / fps; // time in seconds

  switch (animType) {
    case "float":
      return { ...defaults, translateY: Math.sin(t * 2) * 8 };
    case "pulse":
      return { ...defaults, scale: 1 + Math.sin(t * 3) * 0.05 };
    case "rotate_slow":
      return { ...defaults, rotate: (frame * 0.5) % 360 };
    case "shimmer":
      return { ...defaults, opacity: 0.85 + Math.sin(t * 4) * 0.15 };
    case "breathe":
      return { ...defaults, scale: 1 + Math.sin(t * 1.5) * 0.03 };
    default:
      return defaults;
  }
}

/**
 * Get a position style object from a preset position name.
 */
export function getPositionStyle(
  position: string,
  customX: number = 0,
  customY: number = 0
): React.CSSProperties {
  switch (position) {
    case "center":
      return { display: "flex", justifyContent: "center", alignItems: "center" };
    case "top_center":
      return { display: "flex", justifyContent: "center", alignItems: "flex-start", paddingTop: "8%" };
    case "bottom_center":
      return { display: "flex", justifyContent: "center", alignItems: "flex-end", paddingBottom: "8%" };
    case "left_center":
      return { display: "flex", justifyContent: "flex-start", alignItems: "center", paddingLeft: "8%" };
    case "right_center":
      return { display: "flex", justifyContent: "flex-end", alignItems: "center", paddingRight: "8%" };
    case "top_left":
      return { display: "flex", justifyContent: "flex-start", alignItems: "flex-start", padding: "8%" };
    case "top_right":
      return { display: "flex", justifyContent: "flex-end", alignItems: "flex-start", padding: "8%" };
    case "bottom_left":
      return { display: "flex", justifyContent: "flex-start", alignItems: "flex-end", padding: "8%" };
    case "bottom_right":
      return { display: "flex", justifyContent: "flex-end", alignItems: "flex-end", padding: "8%" };
    case "custom":
      return {
        position: "absolute" as const,
        left: customX,
        top: customY,
      };
    default:
      return { display: "flex", justifyContent: "center", alignItems: "center" };
  }
}
