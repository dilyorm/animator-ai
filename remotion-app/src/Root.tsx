import React from "react";
import { Composition, getInputProps } from "remotion";
import { MainComposition } from "./Composition";
import { ManifestPlayer, VideoManifestInput } from "./ManifestPlayer";
import { VideoSchema, Scene } from "./types";

export const RemotionRoot: React.FC = () => {
    const inputProps = getInputProps();

    // ── New Manifest-based rendering (primary path) ──────────────────────
    // If inputProps contains a "manifest" key, use the new ManifestPlayer
    if (inputProps.manifest) {
        const manifest = inputProps.manifest as VideoManifestInput;
        const scenes = manifest.scenes || [];
        const totalFrames = scenes.reduce((a, s) => a + (s.duration_frames || 90), 0) || 1;

        return (
            <>
                <Composition
                    id="ManifestVideo"
                    component={ManifestPlayer}
                    durationInFrames={totalFrames}
                    fps={manifest.fps || 30}
                    width={manifest.width || 1920}
                    height={manifest.height || 1080}
                    defaultProps={{ manifest }}
                />
            </>
        );
    }

    // ── Legacy path (backward compatibility) ─────────────────────────────
    const defaultScenes: Scene[] = [
        { type: "TitleCard", duration: 90, props: { title: "Preview Mode", color: "#3A86FF", subtitle: "Waiting for Input..." } }
    ];

    const scenes = inputProps.scenes || defaultScenes;

    return (
        <>
            {/* New manifest composition — used when rendering via ManifestPlayer */}
            <Composition
                id="ManifestVideo"
                component={ManifestPlayer}
                durationInFrames={300}
                fps={30}
                width={1920}
                height={1080}
                defaultProps={{
                    manifest: {
                        theme: { background: "#0A0E27", text_color: "#FFFFFF", heading_font: "Inter" },
                        scenes: [{
                            id: "preview",
                            duration_frames: 300,
                            background: "#0A0E27",
                            elements: [{
                                type: "text",
                                content: "Animator — Manifest Preview",
                                position: "center",
                                start_frame: 0,
                                duration_frames: 300,
                                animation: { enter: "slide_up", easing: "spring" },
                                text_style: { font_size: 64, font_weight: "bold", color: "#FFFFFF" },
                            }],
                        }],
                    }
                }}
            />

            {/* Legacy composition — for backward compatibility */}
            <Composition
                id="AgenticVideo"
                component={MainComposition}
                durationInFrames={scenes.reduce((a: number, b: Scene) => a + b.duration, 0) || 1}
                fps={30}
                width={1920}
                height={1080}
                defaultProps={{
                    scenes: defaultScenes
                }}
            />
        </>
    );
};
