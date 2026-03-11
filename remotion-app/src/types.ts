import { z } from "zod";

// ── Legacy types (kept for backward compatibility) ─────────────────────

export const SceneSchema = z.object({
    type: z.enum(["TitleCard", "ImageSlide"]),
    duration: z.number(),
    props: z.record(z.any()),
});

export const VideoSchema = z.object({
    fps: z.number(),
    scenes: z.array(SceneSchema),
});

export type Scene = z.infer<typeof SceneSchema>;

// ── New Manifest types ─────────────────────────────────────────────────

export type AnimationConfig = {
    enter?: string;
    exit?: string;
    easing?: string;
    enter_duration_frames?: number;
    exit_duration_frames?: number;
    delay_frames?: number;
    loop?: string;
};

export type ManifestElement = {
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
    text_style?: Record<string, any>;
    shape_style?: Record<string, any>;
    image_style?: Record<string, any>;
    opacity?: number;
    scale?: number;
    rotation?: number;
    extra?: Record<string, any>;
};

export type ManifestScene = {
    id: string;
    duration_frames: number;
    background?: string;
    elements?: ManifestElement[];
    transition_in?: string;
    transition_out?: string;
};

export type ManifestTheme = {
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

export type VideoManifest = {
    version?: string;
    title?: string;
    width?: number;
    height?: number;
    fps?: number;
    theme?: ManifestTheme;
    scenes?: ManifestScene[];
    generated_images?: string[];
};
