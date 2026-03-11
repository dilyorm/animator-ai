/**
 * Divider — Animated horizontal line / separator.
 */

import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { computeEnter, computeExit } from "../animations";

export type DividerProps = {
  width?: number;
  thickness?: number;
  color?: string;
  gradient?: string;
  borderRadius?: number;

  enterAnim?: string;
  exitAnim?: string;
  easing?: string;
  enterDuration?: number;
  exitDuration?: number;
  delayFrames?: number;
  startFrame?: number;
  durationFrames?: number;
};

export const Divider: React.FC<DividerProps> = ({
  width = 200,
  thickness = 3,
  color = "#3A86FF",
  gradient = "",
  borderRadius = 3,
  enterAnim = "scale_in",
  exitAnim = "fade_out",
  easing = "spring",
  enterDuration = 15,
  exitDuration = 15,
  delayFrames = 0,
  startFrame = 0,
  durationFrames = 60,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const absStart = startFrame + delayFrames;
  const absEnd = startFrame + durationFrames;
  const exitStart = absEnd - exitDuration;

  if (frame < absStart || frame >= absEnd + 5) return null;

  const enter = computeEnter(enterAnim, {
    frame, fps, startFrame: absStart, durationFrames: enterDuration, easing,
  });

  const exit = frame >= exitStart
    ? computeExit(exitAnim, { frame, fps, startFrame: exitStart, durationFrames: exitDuration, easing })
    : { opacity: 1, translateX: 0, translateY: 0, scale: 1, rotate: 0, blur: 0 };

  // For scale_in on a divider, animate width instead of scale
  const widthProgress = enterAnim === "scale_in"
    ? interpolate(frame - absStart, [0, enterDuration], [0, 1], {
        extrapolateLeft: "clamp", extrapolateRight: "clamp",
      })
    : 1;

  const opacity = enter.opacity * exit.opacity;

  return (
    <div
      style={{
        width: width * widthProgress,
        height: thickness,
        background: gradient || color,
        borderRadius,
        opacity,
        transform: `translateY(${enter.translateY + exit.translateY}px)`,
      }}
    />
  );
};
