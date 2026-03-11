/**
 * DynamicImage — Professional image component with animations,
 * shadows, rounded corners, and border styling.
 * Handles user-uploaded images, AI-generated images, and static assets.
 */

import React from "react";
import { useCurrentFrame, useVideoConfig, staticFile } from "remotion";
import { computeEnter, computeExit, computeLoop, SHADOWS } from "../animations";

export type DynamicImageProps = {
  src: string;
  width?: number;
  height?: number;
  objectFit?: string;
  borderRadius?: number;
  shadow?: string;
  border?: string;
  baseOpacity?: number;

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

export const DynamicImage: React.FC<DynamicImageProps> = ({
  src,
  width = 400,
  height = 400,
  objectFit = "cover",
  borderRadius = 0,
  shadow = "none",
  border = "",
  baseOpacity = 1,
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
  const blur = enter.blur;

  if (frame < absStart || frame >= absEnd + 5) return null;

  const resolvedShadow = SHADOWS[shadow] || "none";

  return (
    <div
      style={{
        width,
        height,
        borderRadius,
        overflow: "hidden",
        boxShadow: resolvedShadow !== "none" ? resolvedShadow : undefined,
        border: border || undefined,
        opacity,
        transform: `translate(${translateX}px, ${translateY}px) scale(${scale}) rotate(${rotate}deg)`,
        filter: blur > 0 ? `blur(${blur}px)` : undefined,
      }}
    >
      <img
        src={src}
        style={{
          width: "100%",
          height: "100%",
          objectFit: objectFit as React.CSSProperties["objectFit"],
          display: "block",
        }}
      />
    </div>
  );
};
