/**
 * ManifestPlayer — The core engine that reads a JSON VideoManifest
 * and renders the appropriate Smart Components with proper timing.
 *
 * This is the "Video Game Engine" where Gemini just presses the buttons.
 * Zero chance of syntax errors because we control all the rendering.
 */

import React from "react";
import {
  AbsoluteFill,
  Sequence,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
} from "remotion";

import { DynamicText } from "./components/DynamicText";
import { DynamicShape } from "./components/DynamicShape";
import { DynamicImage } from "./components/DynamicImage";
import { ParticleField } from "./components/ParticleField";
import { GradientBackground } from "./components/GradientBackground";
import { CodeBlock } from "./components/CodeBlock";
import { Divider } from "./components/Divider";
import { ProgressBar } from "./components/ProgressBar";
import { getPositionStyle } from "./animations";

// Type definitions matching the Python VideoManifest
type AnimationConfig = {
  enter?: string;
  exit?: string;
  easing?: string;
  enter_duration_frames?: number;
  exit_duration_frames?: number;
  delay_frames?: number;
  loop?: string;
};

type TextStyleConfig = {
  font_size?: number;
  font_weight?: string;
  font_family?: string;
  color?: string;
  text_align?: string;
  letter_spacing?: number;
  line_height?: number;
  text_transform?: string;
  max_width?: number | null;
};

type ShapeStyleConfig = {
  kind?: string;
  width?: number;
  height?: number;
  fill?: string;
  stroke?: string;
  stroke_width?: number;
  border_radius?: number;
  opacity?: number;
  shadow?: string;
  blur?: number;
  gradient?: string;
};

type ImageStyleConfig = {
  src?: string;
  width?: number;
  height?: number;
  object_fit?: string;
  border_radius?: number;
  shadow?: string;
  border?: string;
  opacity?: number;
};

type ManifestElement = {
  id?: string;
  type: string;
  content?: string;
  position?: string;
  x?: number;
  y?: number;
  z_index?: number;
  start_frame?: number;
  duration_frames?: number;
  animation?: AnimationConfig;
  text_style?: TextStyleConfig;
  shape_style?: ShapeStyleConfig;
  image_style?: ImageStyleConfig;
  opacity?: number;
  scale?: number;
  rotation?: number;
  extra?: Record<string, any>;
};

type ManifestScene = {
  id: string;
  duration_frames: number;
  background?: string;
  elements?: ManifestElement[];
  transition_in?: string;
  transition_out?: string;
};

type ManifestTheme = {
  background?: string;
  primary?: string;
  secondary?: string;
  accent?: string;
  text_color?: string;
  text_muted?: string;
  heading_font?: string;
  body_font?: string;
  accent_font?: string;
};

export type VideoManifestInput = {
  version?: string;
  title?: string;
  width?: number;
  height?: number;
  fps?: number;
  theme?: ManifestTheme;
  scenes?: ManifestScene[];
  generated_images?: string[];
};

// ── Scene Renderer ────────────────────────────────────────────────────────

const SceneRenderer: React.FC<{
  scene: ManifestScene;
  theme: ManifestTheme;
}> = ({ scene, theme }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const bg = scene.background || theme.background || "#0A0E27";

  // Scene-level transition (fade in/out)
  const fadeIn = scene.transition_in === "fade"
    ? interpolate(frame, [0, 15], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 1;

  const fadeOutStart = scene.duration_frames - 15;
  const fadeOut = scene.transition_out === "fade"
    ? interpolate(frame, [fadeOutStart, scene.duration_frames], [1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 1;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bg.includes("gradient") ? undefined : bg,
        background: bg.includes("gradient") ? bg : undefined,
        opacity: fadeIn * fadeOut,
      }}
    >
      {(scene.elements || []).map((el, i) => (
        <ElementRenderer key={el.id || `el-${i}`} element={el} theme={theme} />
      ))}
    </AbsoluteFill>
  );
};

// ── Element Renderer ──────────────────────────────────────────────────────

const ElementRenderer: React.FC<{
  element: ManifestElement;
  theme: ManifestTheme;
}> = ({ element, theme }) => {
  const anim = element.animation || {};
  const pos = element.position || "center";

  // Common animation props
  const commonAnim = {
    enterAnim: anim.enter || "fade_in",
    exitAnim: anim.exit || "fade_out",
    easing: anim.easing || "spring",
    enterDuration: anim.enter_duration_frames || 20,
    exitDuration: anim.exit_duration_frames || 15,
    delayFrames: anim.delay_frames || 0,
    loopAnim: anim.loop || "none",
    startFrame: element.start_frame || 0,
    durationFrames: element.duration_frames || 60,
  };

  const posStyle = getPositionStyle(pos, element.x || 0, element.y || 0);

  const wrapper = (child: React.ReactNode) => (
    <AbsoluteFill
      style={{
        ...posStyle,
        zIndex: element.z_index || 0,
      }}
    >
      {child}
    </AbsoluteFill>
  );

  switch (element.type) {
    case "text": {
      const ts = element.text_style || {};
      return wrapper(
        <DynamicText
          content={element.content || ""}
          fontSize={ts.font_size || 48}
          fontWeight={ts.font_weight || "bold"}
          fontFamily={ts.font_family || theme.heading_font || "Inter"}
          color={ts.color || theme.text_color || "#FFFFFF"}
          textAlign={ts.text_align || "center"}
          letterSpacing={ts.letter_spacing || 0}
          lineHeight={ts.line_height || 1.2}
          textTransform={ts.text_transform || "none"}
          maxWidth={ts.max_width || null}
          {...commonAnim}
        />
      );
    }

    case "image": {
      const is = element.image_style || {};
      const src = is.src || element.content || "";
      return wrapper(
        <DynamicImage
          src={src}
          width={is.width || 400}
          height={is.height || 400}
          objectFit={is.object_fit || "cover"}
          borderRadius={is.border_radius || 0}
          shadow={is.shadow || "none"}
          border={is.border || ""}
          baseOpacity={is.opacity || 1}
          {...commonAnim}
        />
      );
    }

    case "shape": {
      const ss = element.shape_style || {};
      return wrapper(
        <DynamicShape
          kind={ss.kind || "circle"}
          width={ss.width || 200}
          height={ss.height || 200}
          fill={ss.fill || theme.primary || "#3A86FF"}
          stroke={ss.stroke || ""}
          strokeWidth={ss.stroke_width || 0}
          borderRadius={ss.border_radius || 0}
          opacity={ss.opacity || 1}
          shadow={ss.shadow || "none"}
          gradient={ss.gradient || ""}
          blur={ss.blur || 0}
          {...commonAnim}
        />
      );
    }

    case "particle_field": {
      const extra = element.extra || {};
      return (
        <ParticleField
          count={extra.count || 30}
          color={extra.color || theme.secondary || "#FFFFFF"}
          maxSize={extra.max_size || 6}
          minSize={extra.min_size || 2}
          speed={extra.speed || 1}
          opacity={element.opacity || 0.3}
          startFrame={element.start_frame || 0}
          durationFrames={element.duration_frames || 300}
        />
      );
    }

    case "gradient_bg": {
      const extra = element.extra || {};
      return (
        <GradientBackground
          colors={extra.colors || [theme.background || "#0A0E27", theme.primary || "#3A86FF"]}
          angle={extra.angle || 135}
          animate={extra.animate !== false}
          speed={extra.speed || 0.3}
          startFrame={element.start_frame || 0}
          durationFrames={element.duration_frames || 300}
        />
      );
    }

    case "code_block": {
      const extra = element.extra || {};
      return wrapper(
        <CodeBlock
          code={element.content || ""}
          language={extra.language || "typescript"}
          fontSize={extra.font_size || 24}
          bgColor={extra.bg_color || "#1E1E2E"}
          textColor={extra.text_color || "#CDD6F4"}
          accentColor={extra.accent_color || theme.accent || "#89B4FA"}
          shadow={extra.shadow || "lg"}
          borderRadius={extra.border_radius || 16}
          maxWidth={extra.max_width || 800}
          typewriterSpeed={extra.typewriter_speed || 1.5}
          {...commonAnim}
        />
      );
    }

    case "divider": {
      const extra = element.extra || {};
      return wrapper(
        <Divider
          width={extra.width || 200}
          thickness={extra.thickness || 3}
          color={extra.color || theme.accent || "#3A86FF"}
          gradient={extra.gradient || ""}
          borderRadius={extra.border_radius || 3}
          {...commonAnim}
        />
      );
    }

    case "progress_bar": {
      const extra = element.extra || {};
      return wrapper(
        <ProgressBar
          progress={extra.progress || 75}
          width={extra.width || 500}
          height={extra.height || 12}
          bgColor={extra.bg_color || "rgba(255,255,255,0.1)"}
          fillColor={extra.fill_color || theme.primary || "#3A86FF"}
          gradient={extra.gradient || ""}
          borderRadius={extra.border_radius || 6}
          shadow={extra.shadow || "none"}
          animated={extra.animated !== false}
          {...commonAnim}
        />
      );
    }

    default:
      return null;
  }
};

// ── Main Player ───────────────────────────────────────────────────────────

export const ManifestPlayer: React.FC<{ manifest: VideoManifestInput }> = ({
  manifest,
}) => {
  const theme = manifest.theme || {};
  const scenes = manifest.scenes || [];

  if (scenes.length === 0) {
    return (
      <AbsoluteFill
        style={{
          backgroundColor: "#0A0E27",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          color: "#FFFFFF",
          fontSize: 40,
          fontFamily: "Inter, sans-serif",
        }}
      >
        No scenes in manifest
      </AbsoluteFill>
    );
  }

  // Calculate scene start frames
  let accumulatedFrames = 0;
  const sceneTimings = scenes.map((scene) => {
    const start = accumulatedFrames;
    accumulatedFrames += scene.duration_frames;
    return { scene, start, duration: scene.duration_frames };
  });

  return (
    <AbsoluteFill style={{ backgroundColor: theme.background || "#0A0E27" }}>
      {sceneTimings.map(({ scene, start, duration }, i) => (
        <Sequence key={scene.id || `scene-${i}`} from={start} durationInFrames={duration}>
          <SceneRenderer scene={scene} theme={theme} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
