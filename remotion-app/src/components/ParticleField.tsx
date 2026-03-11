/**
 * ParticleField — Ambient animated particle background.
 * Creates floating dots/circles for visual depth. Used as background overlay.
 */

import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";

export type ParticleFieldProps = {
  count?: number;
  color?: string;
  maxSize?: number;
  minSize?: number;
  speed?: number;
  opacity?: number;
  startFrame?: number;
  durationFrames?: number;
};

type Particle = {
  x: number;
  y: number;
  size: number;
  speedX: number;
  speedY: number;
  delay: number;
  opacity: number;
};

// Seeded pseudo-random for deterministic renders
function seededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807 + 0) % 2147483647;
    return s / 2147483647;
  };
}

export const ParticleField: React.FC<ParticleFieldProps> = ({
  count = 30,
  color = "#FFFFFF",
  maxSize = 6,
  minSize = 2,
  speed = 1,
  opacity: baseOpacity = 0.3,
  startFrame = 0,
  durationFrames = 300,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  // Generate particles deterministically
  const particles = useMemo<Particle[]>(() => {
    const rng = seededRandom(42);
    return Array.from({ length: count }, () => ({
      x: rng() * width,
      y: rng() * height,
      size: minSize + rng() * (maxSize - minSize),
      speedX: (rng() - 0.5) * speed * 0.5,
      speedY: (rng() - 0.5) * speed * 0.3 - speed * 0.2, // slight upward drift
      delay: rng() * 30,
      opacity: 0.3 + rng() * 0.7,
    }));
  }, [count, width, height, maxSize, minSize, speed]);

  const absEnd = startFrame + durationFrames;
  if (frame < startFrame || frame > absEnd) return null;

  const localFrame = frame - startFrame;

  // Fade in the particle field
  const fieldOpacity = interpolate(localFrame, [0, 30], [0, baseOpacity], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Fade out near the end
  const fadeOutStart = durationFrames - 30;
  const fadeOut = localFrame > fadeOutStart
    ? interpolate(localFrame, [fadeOutStart, durationFrames], [1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 1;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {particles.map((p, i) => {
        const t = (localFrame - p.delay) / fps;
        if (t < 0) return null;

        const px = (p.x + p.speedX * t * 60) % width;
        const py = (p.y + p.speedY * t * 60 + height) % height;
        const pulsate = 0.8 + Math.sin(t * 2 + i) * 0.2;

        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: px,
              top: py,
              width: p.size * pulsate,
              height: p.size * pulsate,
              borderRadius: "50%",
              backgroundColor: color,
              opacity: p.opacity * fieldOpacity * fadeOut,
              transition: "none",
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};
