import { getWorldMapRetainedSquares } from "../../../game/worldMap/WorldMapImageCache.js";
import { getWorldMapFlashTexture } from "./worldMapLabels.js";
import { unpackWorldMapCoord } from "../../../rs/map/WorldMapArea.js";
// IF3 draw order, clipping and supported draw types adapted from TSPS.
import { drawWrappedTextGL } from "../../components/TextRenderer.js";

const intersect = (a, b) => ({
    x0: Math.max(a.x0, b.x0), y0: Math.max(a.y0, b.y0),
    x1: Math.min(a.x1, b.x1), y1: Math.min(a.y1, b.y1),
});

function drawItemIcon(renderer, textures, widget, objTypeLoader, x, y, width, height, alpha, selected) {
    const icon = textures.getItemIconById(widget, objTypeLoader, selected);
    if (!icon) return;
    renderer.drawQuad(icon.texture, x, y, width, height, 0xffffff, alpha);
    const font = icon.showQuantity && textures.getFont(494);
    if (!font) return;
    // TSPS item sprites use a yellow count, white thousands or green millions.
    const count = widget.itemQuantity;
    const [text, color] = count < 100_000 ? [String(count), 0xffff00] :
        count < 10_000_000 ? [`${Math.floor(count / 1000)}K`, 0xffffff] :
        [`${Math.floor(count / 1_000_000)}M`, 0x00ff80];
    let pen = x;
    for (const character of text) {
        const code = character.charCodeAt(0), glyph = font.glyphs[code];
        if (glyph?.texture) {
            const gx = pen + glyph.x, gy = y + 9 - font.ascent + glyph.y;
            renderer.drawQuad(glyph.texture, gx + 1, gy + 1, glyph.frameWidth, glyph.frameHeight, 1, alpha);
            renderer.drawQuad(glyph.texture, gx, gy, glyph.frameWidth, glyph.frameHeight, color, alpha);
        }
        pen += font.advances[code];
    }
}

function drawSprite(renderer, textures, widget, x, y, width, height, alpha) {
    const sprite = textures.getWidgetSpriteById(widget.spriteId ?? -1);
    if (!sprite) return;
    const angle = widget.spriteAngle ? widget.spriteAngle * Math.PI / 32768 : 0;
    if (!widget.spriteTiling) {
        renderer.drawQuad(sprite.texture, x, y, width, height, 0xffffff, alpha, angle, widget.flippedH, widget.flippedV);
        return;
    }
    for (let dy = 0; dy < height; dy += sprite.height) {
        for (let dx = 0; dx < width; dx += sprite.width) {
            renderer.drawQuad(sprite.texture, x + dx, y + dy, sprite.width, sprite.height,
                0xffffff, alpha, angle, widget.flippedH, widget.flippedV);
        }
    }
}

function drawRectangle(renderer, widget, x, y, width, height, alpha) {
    const rgb = widget.color ?? widget.textColor ?? 0;
    if (widget.filled) renderer.drawQuad(null, x, y, width, height, rgb, alpha);
    else {
        renderer.drawQuad(null, x, y, width, 1, rgb, alpha);
        renderer.drawQuad(null, x, y + height - 1, width, 1, rgb, alpha);
        renderer.drawQuad(null, x, y, 1, height, rgb, alpha);
        renderer.drawQuad(null, x + width - 1, y, 1, height, rgb, alpha);
    }
}

export function renderWidgetTreeGL(renderer, root, options) {
    const {manager, textures, models, hitRects} = options;

    function draw(widget, parentX, parentY, parentClip, dragging = false) {
        if (widget.hidden) return;
        const {width, height} = widget;
        const x = parentX + widget.x, y = parentY + widget.y;
        const clip = intersect(parentClip, {x0: x, y0: y, x1: x + width, y1: y + height});
        if (clip.x1 <= clip.x0 || clip.y1 <= clip.y0) return;
        if (!dragging) {
            hitRects.push({widget, x, y, ...clip});
            if (options.drag?.widget === widget) return;
        }
        renderer.clip(clip);
        const alpha = dragging && widget.dragRenderBehaviour !== 1
            ? 0.5 : (255 - (widget.transparency ?? widget.opacity ?? 0)) / 255;
        if (widget.contentType === 1400 || widget.contentType === 1401) {
            if (options.worldMap) drawWorldMap(options.worldMap, renderer, textures, widget, x, y);
            return;
        }
        if (widget.contentType === 1338 || widget.contentType === 1339) {
            options.drawMinimap?.(widget, x, y);
            return;
        }
        switch (widget.type) {
            case 0: {
                const childX = x - (widget.scrollX ?? 0), childY = y - (widget.scrollY ?? 0);
                for (const child of manager.getStaticChildrenByParentUid(widget.uid)) draw(child, childX, childY, clip);
                for (const child of widget.children ?? []) if (child) draw(child, childX, childY, clip);
                const mounted = manager.interfaceParents.get(widget.uid);
                if (mounted) {
                    for (const root of manager.getAllGroupRoots(mounted.group)) draw(root, childX, childY, clip);
                }
                break;
            }
            case 3:
                drawRectangle(renderer, widget, x, y, width, height, alpha);
                break;
            case 4: {
                const font = widget.text && textures.getFont(widget.fontId);
                if (font) {
                    const macros = manager.textMacros;
                    const text = macros?.size ? widget.text.replace(/@([^@]+)@/g, (tag, key) => macros.get(key) ?? tag) : widget.text;
                    drawWrappedTextGL(renderer, font, text === widget.text ? widget : {...widget, text}, x, y, width, height);
                }
                break;
            }
            case 5:
                if (widget.itemId >= 0 && options.objTypeLoader) {
                    const selection = options.selectedItem;
                    const selected = selection?.widget === widget.parentUid &&
                        selection.slot === widget.childIndex && selection.itemId === widget.itemId;
                    drawItemIcon(renderer, textures, widget, options.objTypeLoader, x, y, width, height, alpha, selected);
                } else {
                    drawSprite(renderer, textures, widget, x, y, width, height, alpha);
                }
                break;
            case 6: {
                const itemModel = widget.itemId >= 0 ? options.objTypeLoader?.load(widget.itemId)?.model : undefined;
                const image = models.renderToCanvasExtents(widget, itemModel ?? widget.modelId ?? -1);
                if (image) {
                    renderer.clip(parentClip);
                    renderer.drawQuad(image.texture, x + (width >> 1) + image.x, y + (height >> 1) + image.y,
                        image.width, image.height);
                }
                break;
            }
        }
    }
    draw(root, options.origin?.x ?? 0, options.origin?.y ?? 0, options.clip);
    const drag = options.drag;
    if (drag) draw(drag.widget, drag.x - drag.widget.x, drag.y - drag.widget.y, options.clip, true);
}

function drawWorldMapIcons(worldMap, renderer, textures, x, y, width, height, scale) {
    const state = worldMap.worldMapState;
    if (!state.elementsEnabled) return;
    const left = state.displayX - width / (2 * scale), right = state.displayX + width / (2 * scale);
    const bottom = state.displayY - height / (2 * scale), top = state.displayY + height / (2 * scale);
    const plane = state.currentArea.origin.plane;
    for (let mx = Math.floor(left / 64); mx <= Math.floor(right / 64); mx++) {
        for (let my = Math.floor(bottom / 64); my <= Math.floor(top / 64); my++) {
            for (const icon of state.getIconsForTile(mx, my, plane)) {
                const element = worldMap.mapElementTypeLoader?.load(icon.element);
                if (!element?.worldMapVisible || !state.isCategoryEnabled(element.category) ||
                    !state.isElementEnabled(icon.element)) continue;
                const point = unpackWorldMapCoord(state.getIconDisplayCoord(icon));
                const px = x + width / 2 + (point.x + 0.5 - state.displayX) * scale;
                const py = y + height / 2 - (point.y + 0.5 - state.displayY) * scale;
                if (state.shouldFlashIcon(icon)) {
                    const flash = getWorldMapFlashTexture(renderer);
                    if (flash) renderer.drawQuad(flash, px - 15, py - 15, 30, 30);
                }
                const sprite = textures.getWidgetSpriteById(element.spriteId);
                if (!sprite) continue;
                const offsetX = [sprite.width / 2, 0, sprite.width][element.horizontalAlignment];
                const offsetY = [sprite.height / 2, sprite.height, 0][element.verticalAlignment];
                renderer.drawQuad(sprite.texture, px - offsetX, py - offsetY, sprite.width, sprite.height);
            }
        }
    }
}

function drawWorldMap(worldMap, renderer, textures, widget, x, y) {
    const state = worldMap.worldMapState;
    const area = state.currentArea;
    const {width, height} = widget;
    if (!area) return;
    renderer.drawQuad(null, x, y, width, height, area.backgroundColor);
    const overview = widget.contentType === 1401;
    if (!overview) state.setDisplaySize(width, height);
    const texture = worldMap.getWorldMapCompositeTexture(renderer);
    const bounds = area.getBounds();
    const {minX, maxX, minY, maxY} = bounds;
    const spanX = maxX + 1 - minX, spanY = maxY + 1 - minY;
    const scale = state.getZoomScale();
    if (!overview) {
        const displayX = state.displayX | 0, displayY = state.displayY | 0;
        const projectX = tileX => x + width / 2 + (tileX - displayX) * scale;
        const projectY = tileY => y + height / 2 - (tileY - displayY) * scale;
        const imageCache = worldMap.imageCache;
        const targetScale = state.getTargetZoomScale();
        const level = area.origin.plane;
        const retained = imageCache && getWorldMapRetainedSquares(bounds, displayX, displayY, width, height, targetScale, level);
        const pendingLimit = imageCache?.retainWorldMapImageTiles(area, retained, scale, targetScale);
        if (texture) renderer.drawQuad(texture, projectX(minX), projectY(maxY + 1), spanX * scale, spanY * scale);
        if (imageCache) {
            const visible = getWorldMapRetainedSquares(bounds, displayX, displayY, width, height, scale, level, 64);
            const farthest = visible.at(-1)?.distance ?? 0;
            for (const square of visible) {
                const tile = imageCache.getWorldMapImageSource(area, square, scale, farthest - square.distance);
                if (!tile) continue;
                if (!tile.texture) {
                    const pixels = new Uint8ClampedArray(tile.pixels.buffer, tile.pixels.byteOffset, tile.pixels.byteLength);
                    tile.texture = renderer.texture(new ImageData(pixels, tile.width, tile.height), true);
                    tile.gl = renderer.gl;
                    delete tile.pixels;
                }
                renderer.drawQuad(tile.texture, projectX(square.mapX * 64), projectY(square.mapY * 64 + 64),
                    64 * scale, 64 * scale);
            }
            if (targetScale === scale) imageCache.prefetchWorldMapImageTiles(area, visible, scale, pendingLimit);
        }
        drawWorldMapIcons(worldMap, renderer, textures, x, y, width, height, scale);
        return;
    }

    if (!texture) return;
    renderer.drawQuad(texture, x, y, width, height);
    const boxWidth = state.displayWidth / spanX * width, boxHeight = state.displayHeight / spanY * height;
    const left = x + (state.displayX - minX) / spanX * width - boxWidth / 2;
    const top = y + (maxY + 1 - state.displayY) / spanY * height - boxHeight / 2;
    renderer.drawQuad(null, left, top, boxWidth, 1, 0xff0000);
    renderer.drawQuad(null, left, top + boxHeight - 1, boxWidth, 1, 0xff0000);
    renderer.drawQuad(null, left, top, 1, boxHeight, 0xff0000);
    renderer.drawQuad(null, left + boxWidth - 1, top, 1, boxHeight, 0xff0000);
}
