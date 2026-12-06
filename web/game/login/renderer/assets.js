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
        throw new Error("Could not load the rev 243 title background.");
    }
    // The binary index contains the left half, including the shared center column.
    const art = document.createElement("canvas");
    art.className = image.className;
    art.width = image.naturalWidth * 2 - 1;
    art.height = image.naturalHeight;
    const context = art.getContext("2d");
    if (!context) throw new Error("Could not draw the rev 243 title background.");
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

export async function loadTitleLogo(root) {
    const [logo] = await loadSprites("logo").catch(() => []);
    if (!logo) return;
    const image = document.createElement("img");
    image.alt = "";
    image.src = spriteImage(logo);
    const container = root.querySelector("#login-title");
    container.append(image);
    container.hidden = false;
}

export function decodeFlamePalettes(buffer) {
    const bytes = new Uint8Array(buffer);
    let offset = 0;
    while (offset < bytes.length) {
        const opcode = bytes[offset++];
        if (opcode === 0) return;
        if (opcode === 1) {
            offset += 3;
        } else if (opcode === 2 || opcode === 6) {
            const count = opcode === 6 ? 12 : 11;
            for (let i = 0; i < count && offset < bytes.length; i++) {
                offset += bytes[offset] & 128 ? 4 : 2;
            }
        } else if (opcode === 3 && offset + 45 <= bytes.length) {
            return Array.from({ length: 3 }, () => Array.from({ length: 5 }, () =>
                (bytes[offset++] << 16) | (bytes[offset++] << 8) | bytes[offset++]));
        } else {
            return;
        }
    }
}

async function loadFlamePalettes() {
    const response = await fetch("/title/graphics-defaults");
    if (response.ok) return decodeFlamePalettes(await response.arrayBuffer());
}

export async function loadTitleFlames(root, background) {
    const [art, packedRunes, palettes] = await Promise.all([
        background, loadSprites("runes"), loadFlamePalettes(),
    ]);
    let runes = packedRunes;
    if (!runes.length) {
        const frames = await Promise.all(Array.from({ length: 12 }, (_, frame) => loadSprites(`runes,${frame}`)));
        runes = frames.flat();
    }
    if (!runes.length) throw new Error("Rev 243 title rune sprites are missing.");
    startTitleFlames(root, art, runes, palettes);
}

async function loadCheckboxSprites(root) {
    const frames = [0, 2, 4, 6];
    let sprites = await Promise.all(frames.map(async frame =>
        (await loadSprites(`options_radio_buttons,${frame}`))[0]));
    if (sprites.some(sprite => !sprite)) {
        const packed = await loadSprites("options_radio_buttons");
        sprites = frames.map(frame => packed[frame]);
        if (sprites.some(sprite => !sprite)) throw new Error("Rev 243 title checkbox sprites are missing.");
    }
    for (const [index, state] of ["unchecked", "checked", "unchecked-hover", "checked-hover"].entries()) {
        root.style.setProperty(`--title-check-${state}`, `url("${spriteImage(sprites[index])}")`);
    }
    root.classList.add("title-check-sprites");
}

async function loadTitleSprite(root, name, property) {
    const [sprite] = await loadSprites(name);
    if (!sprite) throw new Error(`Rev 243 title sprite "${name}" is missing.`);
    root.style.setProperty(`--${property}`, `url("${spriteImage(sprite)}")`);
    root.style.setProperty(`--${property}-width`, `${sprite.width}px`);
    root.style.setProperty(`--${property}-height`, `${sprite.height}px`);
    root.classList.add(property);
}

export async function loadTitleSprites(root) {
    await Promise.all([
        loadTitleSprite(root, "titlebox", "title-panel-sprite"),
        loadTitleSprite(root, "titlebutton", "title-button-sprite"),
        loadCheckboxSprites(root),
    ]);
}
