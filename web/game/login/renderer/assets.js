import { CacheIndex } from "../../../rs/cache/CacheIndex.js";
import { startTitleFlames } from "./flames.js";
import { BitmapFont } from "../../../rs/font/BitmapFont.js";
import { loadTitleFont } from "./font.js";
import { SpriteLoader, decodeIndexedSprites, spriteImage } from "../../../rs/sprite/SpriteLoader.js";

const TITLE_ART_NAMES = ["titlewide.png", "titlewide.jpg", "title.jpg"];

async function loadCacheTitleBackground(index) {
    const name = TITLE_ART_NAMES.find(candidate => index.getArchiveId(candidate) !== -1);
    if (!name) return;
    const file = (await index.getArchive(index.getArchiveId(name)))?.get(0);
    if (!file) return;
    const type = name.endsWith(".png") ? "image/png" : "image/jpeg";
    const half = await createImageBitmap(new Blob([file], {type}));
    try {
        return mirrorTitleArt(half);
    } finally {
        half.close();
    }
}

function mirrorTitleArt(half) {
    const art = document.createElement("canvas");
    art.className = "title-cache-art";
    art.width = (half.naturalWidth ?? half.width) * 2 - 1;
    art.height = half.naturalHeight ?? half.height;
    const context = art.getContext("2d");
    if (!context) throw new Error("Could not draw the rev 243 title background.");
    context.drawImage(half, 0, 0);
    context.translate(art.width, 0);
    context.scale(-1, 1);
    context.drawImage(half, 0, 0);
    return art;
}

export async function loadTitleBackground(root, manifestRequest) {
    const manifest = await manifestRequest;
    let art;
    if (manifest?.indices?.[10] && manifest.binaryNames) {
        const binary = new CacheIndex(10, manifest.indices[10], undefined, manifest.binaryNames);
        art = await loadCacheTitleBackground(binary);
        if (!art) throw new Error("Rev 243 title art is missing from the binary index.");
    } else {
        const half = new Image();
        half.src = "/title/background";
        await half.decode();
        art = mirrorTitleArt(half);
    }
    root.querySelector(".title-landscape").replaceChildren(art);
    return art;
}

export async function loadFonts(root, cache) {
    if (!cache) return loadTitleFont(root);
    const font = await BitmapFont.tryLoad(cache, 496);
    if (!font) throw new Error("Rev 243 title font is missing.");
    return loadTitleFont(root, font);
}

async function loadSprites(name, index) {
    if (index) {
        const id = index.getArchiveId(name);
        if (id !== -1) return await SpriteLoader.loadIntoIndexedSprites(index, id) ?? [];
        const frames = [];
        for (let i = 0; ; i++) {
            const frameId = index.getArchiveId(name + "," + i);
            if (frameId === -1) return frames;
            const frame = await SpriteLoader.loadIntoIndexedSprite(index, frameId);
            if (!frame) return [];
            frames.push(frame);
        }
    }
    const response = await fetch(`/title/sprite/${name}`);
    if (response.status === 404) return [];
    if (!response.ok) throw new Error("Title sprite unavailable.");
    return decodeIndexedSprites(await response.arrayBuffer());
}

export async function loadTitleLogo(root, index) {
    const [logo] = await loadSprites("logo", index).catch(() => []);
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

export async function loadTitleFlames(root, background, index) {
    const [art, packedRunes, palettes] = await Promise.all([
        background, loadSprites("runes", index), loadFlamePalettes(),
    ]);
    let runes = packedRunes;
    if (!index && !runes.length) {
        const frames = await Promise.all(Array.from({ length: 12 }, (_, frame) => loadSprites(`runes,${frame}`)));
        runes = frames.flat();
    }
    if (!runes.length) throw new Error("Rev 243 title rune sprites are missing.");
    startTitleFlames(root, art, runes, palettes);
}

async function loadCheckboxSprites(root, index) {
    const frames = [0, 2, 4, 6];
    let sprites;
    if (!index) sprites = await Promise.all(frames.map(async frame =>
        (await loadSprites(`options_radio_buttons,${frame}`))[0]));
    if (!sprites || sprites.some(sprite => !sprite)) {
        const packed = await loadSprites("options_radio_buttons", index);
        sprites = frames.map(frame => packed[frame]);
        if (sprites.some(sprite => !sprite)) throw new Error("Rev 243 title checkbox sprites are missing.");
    }
    for (const [index, state] of ["unchecked", "checked", "unchecked-hover", "checked-hover"].entries()) {
        root.style.setProperty(`--title-check-${state}`, `url("${spriteImage(sprites[index])}")`);
    }
    root.classList.add("title-check-sprites");
}

async function loadTitleSprite(root, name, property, index) {
    const [sprite] = await loadSprites(name, index);
    if (!sprite) throw new Error(`Rev 243 title sprite "${name}" is missing.`);
    root.style.setProperty(`--${property}`, `url("${spriteImage(sprite)}")`);
    root.style.setProperty(`--${property}-width`, `${sprite.width}px`);
    root.style.setProperty(`--${property}-height`, `${sprite.height}px`);
    root.classList.add(property);
}

export async function loadTitleSprites(root, index) {
    await Promise.all([
        loadTitleSprite(root, "titlebox", "title-panel-sprite", index),
        loadTitleSprite(root, "titlebutton", "title-button-sprite", index),
        loadCheckboxSprites(root, index),
    ]);
}
