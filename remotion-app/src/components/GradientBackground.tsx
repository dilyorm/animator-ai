/**
 * GradientBackground — Animated gradient backgrounds.
 * Subtle color shifts for premium visual feel.
 */

import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate } from "remotion";

export type GradientBackgroundProps = {
  colors?: string[];
  angle?: number;
  animate?: boolean;
  speed?: number;
  startFrame?: number;
  durationFrames?: number;
};

export const GradientBackground: React.FC<GradientBackgroundProps> = ({
  colors = ["#0A0E27", "#1A1A40", "#0A0E27"],
  angle = 135,
  animate = true,
  speed = 0.3,
  startFrame = 0,
  durationFrames = 300,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const localFrame = frame - startFrame;
  const t = localFrame / fps;

  // Animate gradient position
  const position = animate ? Math.sin(t * speed) * 30 + 50 : 50;

  // Build gradient CSS
  const gradientStops = colors
    .map((c, i) => {
      const pos = (i / (colors.length - 1)) * 100;
      const shift = animate ? Math.sin(t * speed + i) * 10 : 0;
      return `${c} ${pos + shift}%`;
    })
    .join(", ");

  const gradient = `linear-gradient(${angle}deg, ${gradientStops})`;

  // Fade in
  const opacity = interpolate(localFrame, [0, 20], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        background: gradient,
        opacity,
      }}
    />
  );
};
