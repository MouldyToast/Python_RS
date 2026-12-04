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
    root.querySelector(".title-landscape").replaceChildren(image);
}

async function loadSprites(name) {
    const response = await fetch(`/title/sprite/${name}`);
    if (response.status === 404) return [];
    if (!response.ok) throw new Error("Title sprite unavailable.");
    return decodeIndexedSprites(await response.arrayBuffer());
}

async function loadCheckboxSprites(root) {
    const frames = [0, 2, 4, 6];
    const packed = await loadSprites("options_radio_buttons");
    const sprites = packed.length ? frames.map(frame => packed[frame])
        : await Promise.all(frames.map(async frame => (await loadSprites(`options_radio_buttons,${frame}`))[0]));
    if (sprites.some(sprite => !sprite)) return;
    for (const [index, state] of ["unchecked", "checked", "unchecked-hover", "checked-hover"].entries()) {
        root.style.setProperty(`--title-check-${state}`, `url("${spriteImage(sprites[index])}")`);
    }
    root.classList.add("title-check-sprites");
}

async function loadTitleSprite(root, name, property) {
    const [sprite] = await loadSprites(name);
    if (!sprite) return;
    root.style.setProperty(`--${property}`, `url("${spriteImage(sprite)}")`);
    root.classList.add(property);
}

export async function loadTitleSprites(root) {
    await Promise.allSettled([
        loadTitleSprite(root, "titlebox", "title-panel-sprite"),
        loadTitleSprite(root, "titlebutton", "title-button-sprite"),
        loadCheckboxSprites(root),
    ]);
}
