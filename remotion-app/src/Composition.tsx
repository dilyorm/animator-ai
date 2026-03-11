import { Series, AbsoluteFill } from "remotion";
import { TitleCard } from "./components/TitleCard";
import { Scene } from "./types";
import React from 'react';

export const MainComposition: React.FC<{ scenes: Scene[] }> = ({ scenes = [] }) => {
    // Fallback for empty scenes to prevent crash during development
    if (!scenes || scenes.length === 0) {
        return (
            <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center', backgroundColor: 'black', color: 'white', fontSize: 50 }}>
                No Scenes Loaded
            </AbsoluteFill>
        );
    }

    return (
        <Series>
            {scenes.map((scene, index) => (
                <Series.Sequence key={index} durationInFrames={scene.duration}>
                    {scene.type === "TitleCard" && <TitleCard {...(scene.props as any)} />}
                </Series.Sequence>
            ))}
        </Series>
    );
};
