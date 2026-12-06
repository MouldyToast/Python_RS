import { LOGIN_LAYOUT } from "../constants.js";

function viewportDimension(value, fallback) {
    return Number.isFinite(value) && value > 0 ? Math.max(1, Math.round(value)) : fallback;
}

export function updateLayout(width, height, { isMobile, boxWidth, boxHeight }) {
    const { SCENE_WIDTH, SCENE_HEIGHT, TITLEBOX_Y, BOTTOM_CONTROLS_RESERVE } = LOGIN_LAYOUT;
    const viewportWidth = viewportDimension(width, SCENE_WIDTH);
    const viewportHeight = viewportDimension(height, SCENE_HEIGHT);
    const padding = 8;
    const bottomPadding = isMobile ? BOTTOM_CONTROLS_RESERVE : padding;
    const availableWidth = Math.max(1, viewportWidth - 2 * padding);
    const availableHeight = Math.max(1, viewportHeight - padding - bottomPadding);
    // The DOM uses CSS pixels for layout and native hit testing. The browser handles presentation.
    let contentScale = Math.min(1, availableWidth / SCENE_WIDTH, availableHeight / SCENE_HEIGHT);
    let originY;
    if (isMobile) {
        const titleboxFit = Math.min(availableWidth / (boxWidth + 32), availableHeight / (boxHeight + 72));
        if (titleboxFit > contentScale) contentScale = Math.min(titleboxFit, contentScale * 1.28);
        const centerY = viewportHeight / 2 - (TITLEBOX_Y + boxHeight / 2) * contentScale;
        const minY = padding - TITLEBOX_Y * contentScale;
        const maxY = viewportHeight - bottomPadding - (TITLEBOX_Y + boxHeight) * contentScale;
        originY = maxY < minY ? (minY + maxY) / 2 : Math.max(minY, Math.min(centerY, maxY));
    } else {
        originY = padding + Math.max(0, (availableHeight - SCENE_HEIGHT * contentScale) / 2);
    }
    return {
        width: viewportWidth,
        height: viewportHeight,
        contentScale,
        contentOriginX: Math.floor((viewportWidth - SCENE_WIDTH * contentScale) / 2),
        contentOriginY: Math.floor(originY),
    };
}
