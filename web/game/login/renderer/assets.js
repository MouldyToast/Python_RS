import { CacheIndex } from "../../../rs/cache/CacheIndex.js";
import { startTitleFlames } from "./flames.js";
import { BitmapFont } from "../../../rs/font/BitmapFont.js";
import { loadTitleFont } from "./font.js";
import { SpriteLoader, spriteImage } from "../../../rs/sprite/SpriteLoader.js";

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
    art.width = half.width * 2 - 1;
    art.height = half.height;
    const context = art.getContext("2d");
    if (!context) throw new Error("Could not draw the rev 243 title background.");
    context.drawImage(half, 0, 0);
    context.translate(art.width, 0);
    context.scale(-1, 1);
    context.drawImage(half, 0, 0);
    return art;
}

export async function loadTitleBackground(root, manifest, fetchGroup) {
    if (!manifest?.indices?.[10] || !manifest.binaryNames) {
        throw new Error("The cache's binary index is required for the title screen.");
    }
    const binary = new CacheIndex(10, manifest.indices[10], undefined, manifest.binaryNames, fetchGroup);
    const art = await loadCacheTitleBackground(binary);
    if (!art) throw new Error("Rev 243 title art is missing from the binary index.");
    root.querySelector(".title-landscape").replaceChildren(art);
    return art;
}

export async function loadFonts(root, cache) {
    const ids = [496, 494, 495];
    const fonts = await Promise.all(ids.map(id => BitmapFont.tryLoad(cache, id)));
    if (!fonts[0]) throw new Error("Rev 243 title font is missing.");
    await loadTitleFont(root, fonts[0]);
    return new Map(ids.flatMap((id, index) => fonts[index] ? [[id, fonts[index]]] : []));
}

async function loadSprites(name, index) {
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

export async function loadTitleMuteSprites(index) {
    return (await loadSprites("title_mute", index)).map(spriteImage);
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

export async function loadTitleFlames(root, background, index, palettes) {
    const runes = await loadSprites("runes", index);
    if (!runes.length) throw new Error("Rev 243 title rune sprites are missing.");
    startTitleFlames(root, background, runes, palettes);
}

async function loadCheckboxSprites(root, index) {
    const frames = await loadSprites("options_radio_buttons", index);
    const sprites = [0, 2, 4, 6].map(frame => frames[frame]);
    if (sprites.some(sprite => !sprite)) throw new Error("Rev 243 title checkbox sprites are missing.");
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
