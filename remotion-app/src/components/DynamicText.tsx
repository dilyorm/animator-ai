/**
 * DynamicText — Professional text component with built-in animations.
 * Supports typewriter, all enter/exit animations, and branded typography.
 */

import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadPoppins } from "@remotion/google-fonts/Poppins";
import { loadFont as loadMontserrat } from "@remotion/google-fonts/Montserrat";
import { loadFont as loadPlayfairDisplay } from "@remotion/google-fonts/PlayfairDisplay";
import { loadFont as loadSpaceGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import { computeEnter, computeExit, computeLoop, SHADOWS } from "../animations";

// Pre-load all curated fonts
const FONTS: Record<string, string> = {
  Inter: loadInter().fontFamily,
  Poppins: loadPoppins().fontFamily,
  Montserrat: loadMontserrat().fontFamily,
  "Playfair Display": loadPlayfairDisplay().fontFamily,
  "Space Grotesk": loadSpaceGrotesk().fontFamily,
};

export type DynamicTextProps = {
  content: string;
  fontSize?: number;
  fontWeight?: string;
  fontFamily?: string;
  color?: string;
  textAlign?: string;
  letterSpacing?: number;
  lineHeight?: number;
  textTransform?: string;
  maxWidth?: number | null;
  shadow?: string;

  // Animation
  enterAnim?: string;
  exitAnim?: string;
  loopAnim?: string;
  easing?: string;
  enterDuration?: number;
  exitDuration?: number;
  delayFrames?: number;

  // Timing (in parent-relative frames)
  startFrame?: number;
  durationFrames?: number;
};

export const DynamicText: React.FC<DynamicTextProps> = ({
  content = "Hello World",
  fontSize = 48,
  fontWeight = "bold",
  fontFamily = "Inter",
  color = "#FFFFFF",
  textAlign = "center",
  letterSpacing = 0,
  lineHeight = 1.2,
  textTransform = "none",
  maxWidth = null,
  shadow = "none",
  enterAnim = "slide_up",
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

  // Typewriter special case
  const isTypewriter = enterAnim === "typewriter";
  const visibleChars = isTypewriter
    ? Math.floor(
        interpolate(frame, [absStart, absStart + enterDuration], [0, content.length], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      )
    : content.length;

  // Enter animation
  const enter = computeEnter(enterAnim, {
    frame,
    fps,
    startFrame: absStart,
    durationFrames: enterDuration,
    easing,
  });

  // Exit animation
  const exit = frame >= exitStart
    ? computeExit(exitAnim, {
        frame,
        fps,
        startFrame: exitStart,
        durationFrames: exitDuration,
        easing,
      })
    : { opacity: 1, translateX: 0, translateY: 0, scale: 1, rotate: 0, blur: 0 };

  // Loop animation
  const loop = loopAnim !== "none"
    ? computeLoop(loopAnim, frame - absStart, fps)
    : { translateY: 0, scale: 1, rotate: 0, opacity: 1 };

  // Combine all animation values
  const opacity = enter.opacity * exit.opacity * loop.opacity;
  const translateX = enter.translateX + exit.translateX;
  const translateY = enter.translateY + exit.translateY + loop.translateY;
  const scale = enter.scale * exit.scale * loop.scale;
  const rotate = enter.rotate + exit.rotate + loop.rotate;
  const blur = enter.blur;

  // Resolve font family
  const resolvedFont = FONTS[fontFamily] || FONTS.Inter;
  const resolvedShadow = SHADOWS[shadow] || shadow || "none";

  // Don't render before start
  if (frame < absStart) return null;
  // Don't render after exit completes
  if (frame >= absEnd + 5) return null;

  const displayText = isTypewriter ? content.slice(0, visibleChars) : content;

  return (
    <div
      style={{
        opacity,
        transform: `translate(${translateX}px, ${translateY}px) scale(${scale}) rotate(${rotate}deg)`,
        filter: blur > 0 ? `blur(${blur}px)` : "none",
        fontSize,
        fontWeight: fontWeight as any,
        fontFamily: resolvedFont,
        color,
        textAlign: textAlign as any,
        letterSpacing,
        lineHeight,
        textTransform: textTransform as any,
        maxWidth: maxWidth ? maxWidth : "90%",
        textShadow: resolvedShadow !== "none" ? resolvedShadow : undefined,
        wordBreak: "break-word",
        whiteSpace: "pre-wrap",
      }}
    >
      {displayText}
      {isTypewriter && visibleChars < content.length && (
        <span
          style={{
            opacity: Math.sin(frame * 0.3) > 0 ? 1 : 0,
            transition: "opacity 0.1s",
          }}
        >
          |
        </span>
      )}
    </div>
  );
};
