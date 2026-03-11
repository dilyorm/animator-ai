/**
 * CodeBlock — Animated code display component.
 * Shows code with syntax-highlighted styling and typewriter animation.
 */

import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { computeEnter, computeExit, SHADOWS } from "../animations";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";

const { fontFamily: monoFont } = loadJetBrainsMono();

export type CodeBlockProps = {
  code: string;
  language?: string;
  fontSize?: number;
  bgColor?: string;
  textColor?: string;
  accentColor?: string;
  shadow?: string;
  borderRadius?: number;
  maxWidth?: number;

  // Animation
  enterAnim?: string;
  exitAnim?: string;
  easing?: string;
  enterDuration?: number;
  exitDuration?: number;
  delayFrames?: number;
  startFrame?: number;
  durationFrames?: number;
  typewriterSpeed?: number; // chars per frame
};

export const CodeBlock: React.FC<CodeBlockProps> = ({
  code = "console.log('Hello');",
  language = "javascript",
  fontSize = 24,
  bgColor = "#1E1E2E",
  textColor = "#CDD6F4",
  accentColor = "#89B4FA",
  shadow = "lg",
  borderRadius = 16,
  maxWidth = 800,
  enterAnim = "slide_up",
  exitAnim = "fade_out",
  easing = "spring",
  enterDuration = 20,
  exitDuration = 15,
  delayFrames = 0,
  startFrame = 0,
  durationFrames = 90,
  typewriterSpeed = 1.5,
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
  const translateX = enter.translateX + exit.translateX;
  const translateY = enter.translateY + exit.translateY;
  const scale = enter.scale * exit.scale;

  // Typewriter effect: reveal characters over time
  const localFrame = frame - absStart;
  const typedChars = Math.floor(localFrame * typewriterSpeed);
  const displayCode = code.slice(0, Math.min(typedChars, code.length));

  const resolvedShadow = SHADOWS[shadow] || "none";

  // Simple syntax coloring: keywords in accent, strings in green, comments dim
  const coloredLines = displayCode.split("\n").map((line, i) => {
    let colored = line;
    // Basic keyword highlighting
    const keywords = ["const", "let", "var", "function", "return", "if", "else", "for",
      "while", "import", "from", "export", "class", "def", "self", "async", "await",
      "print", "True", "False", "None"];
    keywords.forEach(kw => {
      colored = colored.replace(
        new RegExp(`\\b(${kw})\\b`, "g"),
        `<kw>${kw}</kw>`
      );
    });
    return colored;
  });

  return (
    <div
      style={{
        opacity,
        transform: `translate(${translateX}px, ${translateY}px) scale(${scale})`,
        maxWidth,
        width: "100%",
      }}
    >
      {/* Window chrome */}
      <div
        style={{
          background: bgColor,
          borderRadius,
          boxShadow: resolvedShadow !== "none" ? resolvedShadow : undefined,
          overflow: "hidden",
          border: "1px solid rgba(255,255,255,0.08)",
        }}
      >
        {/* Title bar */}
        <div style={{
          display: "flex",
          alignItems: "center",
          gap: 8,
          padding: "12px 16px",
          background: "rgba(0,0,0,0.3)",
        }}>
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#FF5F57" }} />
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#FEBC2E" }} />
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#28C840" }} />
          <span style={{
            marginLeft: 12,
            fontSize: 13,
            color: "rgba(255,255,255,0.4)",
            fontFamily: monoFont,
          }}>
            {language}
          </span>
        </div>

        {/* Code area */}
        <pre style={{
          margin: 0,
          padding: "20px 24px",
          fontFamily: monoFont,
          fontSize,
          lineHeight: 1.6,
          color: textColor,
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
        }}>
          {displayCode}
          {typedChars < code.length && (
            <span style={{
              opacity: Math.sin(frame * 0.3) > 0 ? 1 : 0,
              color: accentColor,
            }}>▌</span>
          )}
        </pre>
      </div>
    </div>
  );
};
