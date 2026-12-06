import { LOGIN_LAYOUT } from "../constants.js";

const { SCENE_WIDTH, SCENE_HEIGHT, LOGIN_BOX_X, TITLEBOX_Y, TITLE_ART_MAX_GROWTH } = LOGIN_LAYOUT;

export function getTitleBackgroundLayout(layout, art) {
    const { contentOriginX, contentOriginY, contentScale } = layout;
    const centerX = contentOriginX + SCENE_WIDTH * contentScale / 2;
    const centerY = contentOriginY + SCENE_HEIGHT * contentScale / 2;
    const fit = Math.min(
        2 * Math.min(centerX, layout.width - centerX) / art.width,
        2 * Math.min(centerY, layout.height - centerY) / art.height,
    );
    if (fit < contentScale) {
        const sceneX = (art.width - SCENE_WIDTH) / 2;
        return { x: contentOriginX - sceneX * contentScale, y: contentOriginY, scale: contentScale };
    }
    const scale = Math.min(contentScale * TITLE_ART_MAX_GROWTH, fit);
    return { x: centerX - art.width * scale / 2, y: centerY - art.height * scale / 2, scale };
}

export function getTitleArtScene(background, artWidth) {
    const cropX = Math.max(0, Math.floor((artWidth - SCENE_WIDTH) / 2));
    return { x: background.x + cropX * background.scale, y: background.y, scale: background.scale };
}

export function getLogicalFirePositions(scene) {
    return {
        leftX: scene.x - 22 * scene.scale,
        rightX: scene.x + (SCENE_WIDTH - 128 + 22) * scene.scale,
        y: scene.y,
        scale: scene.scale,
    };
}

export function getWelcomeLayout(width, height) {
    return {
        centerX: LOGIN_BOX_X + Math.floor(width / 2),
        titleY: TITLEBOX_Y + Math.round(height * 0.405),
        buttonY: TITLEBOX_Y + Math.round(height * 0.605),
        buttonSpacing: Math.max(60, Math.round(width * 0.222)),
    };
}
