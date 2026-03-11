/**
 * ProgressBar — Animated progress/loading bar component.
 */

import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { computeEnter, computeExit, SHADOWS } from "../animations";

export type ProgressBarProps = {
  progress?: number;  // 0-100
  width?: number;
  height?: number;
  bgColor?: string;
  fillColor?: string;
  gradient?: string;
  borderRadius?: number;
  shadow?: string;
  animated?: boolean;

  enterAnim?: string;
  exitAnim?: string;
  easing?: string;
  enterDuration?: number;
  exitDuration?: number;
  delayFrames?: number;
  startFrame?: number;
  durationFrames?: number;
};

export const ProgressBar: React.FC<ProgressBarProps> = ({
  progress = 75,
  width = 500,
  height = 12,
  bgColor = "rgba(255,255,255,0.1)",
  fillColor = "#3A86FF",
  gradient = "",
  borderRadius = 6,
  shadow = "none",
  animated = true,
  enterAnim = "slide_left",
  exitAnim = "fade_out",
  easing = "spring",
  enterDuration = 20,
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

  const opacity = enter.opacity * exit.opacity;

  // Animate the fill
  const fillProgress = animated
    ? interpolate(frame - absStart, [0, enterDuration + 20], [0, progress], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : progress;

  const resolvedShadow = SHADOWS[shadow] || "none";

  return (
    <div
      style={{
        width,
        height,
        background: bgColor,
        borderRadius,
        overflow: "hidden",
        opacity,
        transform: `translate(${enter.translateX + exit.translateX}px, ${enter.translateY + exit.translateY}px)`,
        boxShadow: resolvedShadow !== "none" ? resolvedShadow : undefined,
      }}
    >
      <div
        style={{
          width: `${fillProgress}%`,
          height: "100%",
          background: gradient || fillColor,
          borderRadius,
          transition: "none",
        }}
      />
    </div>
  );
};
