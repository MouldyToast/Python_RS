import { startTitleFlames } from "./flames.js";
import { decodeIndexedSprites, spriteImage } from "../../../rs/sprite/SpriteLoader.js";

export async function loadTitleBackground(root) {
    const image = new Image();
    image.className = "title-cache-art";
    image.alt = "";
    image.src = "/title/background";
    try {
        await image.decode();
    } catch {
        return;
    }
    // The binary index contains the left half, including the shared center column.
    const art = document.createElement("canvas");
    art.className = image.className;
    art.width = image.naturalWidth * 2 - 1;
    art.height = image.naturalHeight;
    const context = art.getContext("2d");
    if (!context) return;
    context.drawImage(image, 0, 0);
    context.translate(art.width, 0);
    context.scale(-1, 1);
    context.drawImage(image, 0, 0);
    root.querySelector(".title-landscape").replaceChildren(art);
    return art;
}

async function loadSprites(name) {
    const response = await fetch(`/title/sprite/${name}`);
    if (response.status === 404) return [];
    if (!response.ok) throw new Error("Title sprite unavailable.");
    return decodeIndexedSprites(await response.arrayBuffer());
}

export async function loadTitleFlames(root, background) {
    const art = await background;
    if (!art) return;
    let runes = await loadSprites("runes");
    if (!runes.length) {
        const frames = await Promise.all(Array.from({ length: 12 }, (_, frame) => loadSprites(`runes,${frame}`)));
        runes = frames.flat();
    }
    startTitleFlames(root, art, runes);
}

async function loadCheckboxSprites(root) {
    const frames = [0, 2, 4, 6];
    let sprites = await Promise.all(frames.map(async frame =>
        (await loadSprites(`options_radio_buttons,${frame}`))[0]));
    if (sprites.some(sprite => !sprite)) {
        const packed = await loadSprites("options_radio_buttons");
        sprites = frames.map(frame => packed[frame]);
        if (sprites.some(sprite => !sprite)) return;
    }
    for (const [index, state] of ["unchecked", "checked", "unchecked-hover", "checked-hover"].entries()) {
        root.style.setProperty(`--title-check-${state}`, `url("${spriteImage(sprites[index])}")`);
    }
    root.classList.add("title-check-sprites");
}

async function loadTitleSprite(root, name, property) {
    const [sprite] = await loadSprites(name);
    if (!sprite) return;
    root.style.setProperty(`--${property}`, `url("${spriteImage(sprite)}")`);
    root.style.setProperty(`--${property}-width`, `${sprite.width}px`);
    root.style.setProperty(`--${property}-height`, `${sprite.height}px`);
    root.classList.add(property);
}

export async function loadTitleSprites(root) {
    await Promise.allSettled([
        loadTitleSprite(root, "titlebox", "title-panel-sprite"),
        loadTitleSprite(root, "titlebutton", "title-button-sprite"),
        loadCheckboxSprites(root),
    ]);
}
