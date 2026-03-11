/**
 * DynamicShape — Professional shape component with built-in animations.
 * Circles, rectangles, gradients, blobs, rings, etc.
 */

import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { computeEnter, computeExit, computeLoop, SHADOWS } from "../animations";

export type DynamicShapeProps = {
  kind?: string;       // circle, rectangle, rounded_rect, ring, blob, line, triangle, star
  width?: number;
  height?: number;
  fill?: string;
  stroke?: string;
  strokeWidth?: number;
  borderRadius?: number;
  opacity?: number;
  shadow?: string;
  gradient?: string;    // CSS gradient string
  blur?: number;

  // Animation
  enterAnim?: string;
  exitAnim?: string;
  loopAnim?: string;
  easing?: string;
  enterDuration?: number;
  exitDuration?: number;
  delayFrames?: number;
  startFrame?: number;
  durationFrames?: number;
};

export const DynamicShape: React.FC<DynamicShapeProps> = ({
  kind = "circle",
  width = 200,
  height = 200,
  fill = "#3A86FF",
  stroke = "",
  strokeWidth = 0,
  borderRadius = 0,
  opacity: baseOpacity = 1,
  shadow = "none",
  gradient = "",
  blur: baseBlur = 0,
  enterAnim = "scale_in",
  exitAnim = "fade_out",
  loopAnim = "none",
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

  const enter = computeEnter(enterAnim, {
    frame, fps, startFrame: absStart, durationFrames: enterDuration, easing,
  });

  const exit = frame >= exitStart
    ? computeExit(exitAnim, { frame, fps, startFrame: exitStart, durationFrames: exitDuration, easing })
    : { opacity: 1, translateX: 0, translateY: 0, scale: 1, rotate: 0, blur: 0 };

  const loop = loopAnim !== "none"
    ? computeLoop(loopAnim, frame - absStart, fps)
    : { translateY: 0, scale: 1, rotate: 0, opacity: 1 };

  const opacity = enter.opacity * exit.opacity * loop.opacity * baseOpacity;
  const translateX = enter.translateX + exit.translateX;
  const translateY = enter.translateY + exit.translateY + loop.translateY;
  const scale = enter.scale * exit.scale * loop.scale;
  const rotate = enter.rotate + exit.rotate + loop.rotate;
  const animBlur = enter.blur + baseBlur;

  if (frame < absStart || frame >= absEnd + 5) return null;

  const resolvedShadow = SHADOWS[shadow] || shadow || "none";

  // Compute shape-specific styles
  let shapeStyle: React.CSSProperties = {
    width,
    height,
    background: gradient || fill,
    border: stroke ? `${strokeWidth}px solid ${stroke}` : "none",
    boxShadow: resolvedShadow !== "none" ? resolvedShadow : undefined,
  };

  switch (kind) {
    case "circle":
      shapeStyle.borderRadius = "50%";
      break;
    case "rounded_rect":
      shapeStyle.borderRadius = borderRadius || 16;
      break;
    case "ring":
      shapeStyle.borderRadius = "50%";
      shapeStyle.background = "transparent";
      shapeStyle.border = `${strokeWidth || 4}px solid ${stroke || fill}`;
      break;
    case "blob": {
      // Organic blob shape
      const r1 = 40 + Math.sin(frame * 0.02) * 10;
      const r2 = 50 + Math.cos(frame * 0.03) * 10;
      const r3 = 45 + Math.sin(frame * 0.025) * 8;
      const r4 = 55 + Math.cos(frame * 0.015) * 12;
      shapeStyle.borderRadius = `${r1}% ${100 - r1}% ${r2}% ${100 - r2}% / ${r3}% ${r4}% ${100 - r4}% ${100 - r3}%`;
      break;
    }
    case "triangle":
      shapeStyle.width = 0;
      shapeStyle.height = 0;
      shapeStyle.background = "transparent";
      shapeStyle.borderLeft = `${width / 2}px solid transparent`;
      shapeStyle.borderRight = `${width / 2}px solid transparent`;
      shapeStyle.borderBottom = `${height}px solid ${fill}`;
      break;
    case "line":
      shapeStyle.height = strokeWidth || 3;
      shapeStyle.background = fill;
      shapeStyle.borderRadius = strokeWidth || 3;
      break;
    case "star":
      shapeStyle.clipPath = "polygon(50% 0%, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%)";
      break;
    case "arrow":
      shapeStyle.clipPath = "polygon(0% 20%, 60% 20%, 60% 0%, 100% 50%, 60% 100%, 60% 80%, 0% 80%)";
      break;
    default: // rectangle
      shapeStyle.borderRadius = borderRadius;
      break;
  }

  return (
    <div
      style={{
        ...shapeStyle,
        opacity,
        transform: `translate(${translateX}px, ${translateY}px) scale(${scale}) rotate(${rotate}deg)`,
        filter: animBlur > 0 ? `blur(${animBlur}px)` : undefined,
      }}
    />
  );
};
