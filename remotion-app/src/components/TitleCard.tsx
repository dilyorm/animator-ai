import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";

const { fontFamily } = loadFont();

export const TitleCard: React.FC<{ title: string; subtitle?: string; color: string }> = ({
    title, subtitle, color
}) => {
    const frame = useCurrentFrame();
    const { fps } = useVideoConfig();

    // Modern "Spring" animation (pop-in effect)
    const scale = spring({
        frame,
        fps,
        config: { damping: 200 },
    });

    // Slide up effect for subtitle
    const opacity = interpolate(frame, [0, 20], [0, 1]);
    const translateY = interpolate(frame, [0, 20], [50, 0]);

    return (
        <AbsoluteFill style={{ backgroundColor: 'white', justifyContent: 'center', alignItems: 'center' }}>
            <h1 style={{
                fontFamily,
                fontSize: 100,
                color,
                transform: `scale(${scale})`,
                margin: 0
            }}>
                {title}
            </h1>
            {subtitle && (
                <h2 style={{
                    fontFamily,
                    fontSize: 40,
                    color: '#333',
                    opacity,
                    transform: `translateY(${translateY}px)`
                }}>
                    {subtitle}
                </h2>
            )}
        </AbsoluteFill>
    );
};
