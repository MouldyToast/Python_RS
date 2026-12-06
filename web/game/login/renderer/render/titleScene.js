import { isMobileMode } from "../../../../common/utils/DeviceUtil.js";
import { LOGIN_LAYOUT } from "../constants.js";
import { getLogicalFirePositions, getTitleArtScene, getTitleBackgroundLayout, getWelcomeLayout } from "../layout/geometry.js";
import { updateLayout } from "../layout/updateLayout.js";

export function attachResizeObserver(root) {
    const art = root.querySelector(".title-landscape");
    const { TITLEBOX_FALLBACK_WIDTH, TITLEBOX_FALLBACK_HEIGHT } = LOGIN_LAYOUT;
    const set = (name, value) => root.style.setProperty(name, value);
    let width;
    let height;
    let background;

    function draw() {
        if (!width || !height) return;
        const boxWidth = Number.parseFloat(root.style.getPropertyValue("--title-panel-sprite-width"))
            || TITLEBOX_FALLBACK_WIDTH;
        const boxHeight = Number.parseFloat(root.style.getPropertyValue("--title-panel-sprite-height"))
            || TITLEBOX_FALLBACK_HEIGHT;
        const layout = updateLayout(width, height, { isMobile: isMobileMode, boxWidth, boxHeight });
        set("--title-content-x", `${layout.contentOriginX}px`);
        set("--title-content-y", `${layout.contentOriginY}px`);
        set("--title-content-scale", layout.contentScale);
        const welcome = getWelcomeLayout(boxWidth, boxHeight);
        set("--welcome-x", `${welcome.centerX}px`);
        set("--welcome-title-y", `${welcome.titleY}px`);
        set("--welcome-button-y", `${welcome.buttonY}px`);
        set("--welcome-button-spacing", `${welcome.buttonSpacing}px`);

        const content = { x: layout.contentOriginX, y: layout.contentOriginY, scale: layout.contentScale };
        let scene = content;
        if (background) {
            const placement = getTitleBackgroundLayout(layout, background);
            background.style.transform = `translate(${placement.x}px, ${placement.y}px) scale(${placement.scale})`;
            scene = getTitleArtScene(placement, background.width);
        }
        set("--title-art-x", `${scene.x}px`);
        set("--title-art-y", `${scene.y}px`);
        set("--title-art-scale", scene.scale);
        const fire = getLogicalFirePositions(scene);
        art.style.setProperty("--title-fire-transform", `translate(${fire.leftX}px, ${fire.y}px) scale(${fire.scale})`);
    }

    const observer = new ResizeObserver(([entry]) => {
        ({ width, height } = entry.contentRect);
        draw();
    });
    observer.observe(root);
    return {
        draw,
        setBackground(image) {
            background = image;
            draw();
        },
    };
}
