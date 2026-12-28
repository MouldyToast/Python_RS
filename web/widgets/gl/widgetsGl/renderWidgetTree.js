import { spriteMaskRows } from "./widgetDrawRules.js";
import { hintArrow, hintArrowTileOffset, isHintArrowBlinkOn } from "../../../game/HintArrow.js";
import { actorPosition } from "../../../scene_actor.js";
import { createMinimapGeometry } from "../../../game/scene/minimapProjection.js";
import { getWorldMapRetainedSquares } from "../../../game/worldMap/WorldMapImageCache.js";
import { drawWorldMapLabelGL, getWorldMapFlashTexture } from "./worldMapLabels.js";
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

function getMinimapMask(textures, id, widget, x, y, options) {
    if (!(id >= 0)) return;
    const sprite = textures.getWidgetSpriteMaskById(id, options);
    if (!sprite) return;
    const {width, height} = sprite;
    const left = x + Math.round((widget.width - width) / 2);
    const top = y + Math.round((widget.height - height) / 2);
    return {...sprite, x: left, y: top};
}

function containsMinimapPoint(mask, x, y) {
    return mask.contains(Math.floor(x - mask.x), Math.floor(y - mask.y));
}

function drawCompass(renderer, {manager, textures}, widget, x, y) {
    const mask = getMinimapMask(textures, widget.spriteId, widget, x, y);
    if (!manager.isMinimapCompassVisible()) {
        if (!mask) return;
        for (const row of spriteMaskRows(mask.xStarts, mask.xWidths)) {
            renderer.drawQuad(null, mask.x + row.x, mask.y + row.y, row.w, row.h, 0);
        }
        return;
    }
    if (!(manager.compassSpriteId >= 0)) return;
    const compass = textures.getWidgetSpriteById(manager.compassSpriteId);
    if (!compass) return;
    const angle = widget.spriteAngle ?? 0;
    if (!mask) {
        renderer.drawQuad(compass.texture, x, y, widget.width, widget.height, 0xffffff, 1, angle * Math.PI / 32768);
        return;
    }
    const u = (compass.width - mask.width) / (2 * compass.width);
    const v = (compass.height - mask.height) / (2 * compass.height);
    renderer.drawTextureRotatedMasked(compass, mask, mask.x, mask.y, mask.width, mask.height,
        angle, 65536, u, v, 1 - u, 1 - v);
}

function getMinimapDots(client, view) {
    const {level, players, npcEcs, now, playerFraction} = view;
    const localTeam = view.local?.team;
    const dots = [];
    const context = client.cs2Vm?.context;
    const name = actor => actor.name?.replace(/<[^>]*>/g, "").trim().toLowerCase();
    const friends = new Set(context?.friendList?.map(name));
    const friendsChat = new Set(context?.clanMembers?.map(name));
    const clan = new Set([...(context?.clanSettings?.memberNames ?? []), ...(context?.clanChannel?.userNames ?? [])]
        .map(value => name({name: value})));
    for (const player of players.values()) {
        if (player.level !== level || player.hidden) continue;
        const {x, z} = actorPosition(player, now, playerFraction);
        const username = name(player);
        const frame = username && friends.has(username) ? 3 :
            localTeam && localTeam === player.team ? 4 :
            username && friendsChat.has(username) ? 5 : username && clan.has(username) ? 6 : 2;
        dots.push({x: x + 0.5, z: z + 0.5, frame});
    }
    for (const npc of npcEcs.actors.values()) {
        if (npc.level !== level || (npc.worldViewId ?? -1) >= 0) continue;
        const type = npcEcs.npcTypeLoader?.load(npc.type);
        if (!type?.drawMapDot || !type.isInteractable) continue;
        const {x, z} = actorPosition(npc, now);
        const center = (npc.size ?? 1) / 2;
        dots.push({x: x + center, z: z + center, frame: 1});
    }
    for (const {tile} of client.groundItems.getAllStacks()) {
        if (tile.level !== level) continue;
        dots.push({x: tile.x + 0.5, z: tile.y + 0.5, frame: 0});
    }
    return dots;
}

function getHintArrowTarget(client, view) {
    if (hintArrow.type === 2) {
        const [subX, subY] = hintArrowTileOffset(hintArrow.position);
        return {x: hintArrow.x + subX / 128, z: hintArrow.y + subY / 128};
    }
    if (hintArrow.type === 4) {
        const entity = client.worldViewManager?.getWorldEntity(hintArrow.worldEntityIndex);
        if (entity?.hasPosition) return {x: (entity.position.x | 0) / 128, z: (entity.position.z | 0) / 128};
        return;
    }
    if (hintArrow.type === 1) {
        const npc = client.npcEcs?.actors.get(hintArrow.npcId);
        if (!npc) return;
        const {x, z} = actorPosition(npc, view.now);
        const center = (npc.size ?? 1) / 2;
        return {x: x + center, z: z + center};
    }
    if (hintArrow.type === 3) {
        if (view.local?.id === hintArrow.playerId) return view;
        const player = view.players?.get(hintArrow.playerId);
        if (!player) return;
        const {x, z} = actorPosition(player, view.now, view.playerFraction);
        return {x: x + 0.5, z: z + 0.5};
    }
}

function drawHintArrow(textures, minimapRenderer, client, view, mask, zoom, now) {
    if (hintArrow.type === 0 || !isHintArrowBlinkOn(now)) return;
    const target = getHintArrowTarget(client, view);
    if (!target) return;
    const dx = (target.x - view.x) * 4, dy = (view.z - target.z) * 4;
    const point = minimapRenderer.relativeToScreen(dx, dy);
    const {centerX, centerY} = minimapRenderer;
    if ((dx * dx + dy * dy) * zoom * zoom > 4225) {
        const edge = textures.getByNameToken("mapedge,0");
        const angle = Math.atan2(point.x - centerX, centerY - point.y);
        const radius = mask.width / 2 - 25;
        minimapRenderer.drawOverlay(edge, centerX + Math.sin(angle) * radius,
            centerY - Math.cos(angle) * radius - 10, undefined, undefined, angle, 15, 15);
    } else {
        const marker = textures.getByNameToken("mapmarker,1");
        if (marker) minimapRenderer.drawOverlay(marker, point.x, point.y, marker.width, marker.height, 0,
            Math.floor(marker.width / 2), Math.floor(marker.height / 2));
    }
}

function drawMinimap(renderer, {manager, textures, minimapRenderer, client, now}, widget, x, y, clip) {
    const view = client.renderer?.minimapView;
    const spriteOptions = {
        borderType: widget.borderType | 0, shadowColor: (widget.graphicShadow ?? widget.shadowColor) | 0,
        flipH: Boolean(widget.horizontalFlip || widget.flippedH),
        flipV: Boolean(widget.verticalFlip || widget.flippedV),
    };
    const mask = getMinimapMask(textures, widget.spriteId, widget, x, y, spriteOptions);
    if (!mask) return;
    if (!view || !manager.isMinimapMapVisible()) {
        renderer.setMask(mask);
        renderer.drawQuad(null, mask.x, mask.y, mask.width, mask.height, 0);
        renderer.setMask();
        return;
    }
    const clickMask = widget.spriteId2 >= 0 && widget.spriteId2 !== widget.spriteId
        ? getMinimapMask(textures, widget.spriteId2, widget, x, y, spriteOptions) : mask;
    if (!clickMask) return;
    const {x: worldX, z: worldY, level, angle, maps, hidden} = view;
    const zoom = (client.minimapZoom ?? 4) / 4;
    minimapRenderer.begin(mask, angle, zoom);
    const {centerX, centerY} = minimapRenderer;
    const project = (relX, relY) => minimapRenderer.relativeToScreen(relX, relY);
    client.minimapGeometry = createMinimapGeometry({plane: level, scale: 1, worldX, worldY,
        centerX, centerY, project, contains: (px, py) => containsMinimapPoint(mask, px, py)});

    // Include every square the mask can reveal without refetching on rotation.
    const radius = zoom < 1 ? mask.radius / (4 * zoom) : 0;
    for (const map of maps) {
        const size = map.size ?? 64;
        const mx = map.x >> 6, my = map.z >> 6;
        const url = client.getMinimapImageUrl(mx, my, level);
        if (!url) continue;
        let texture;
        if (radius) {
            const dx = Math.max(map.x - worldX, worldX - map.x - size, 0);
            const dy = Math.max(map.z - worldY, worldY - map.z - size, 0);
            if (dx * dx + dy * dy <= radius * radius) {
                const scaled = client.getZoomedMinimapImageUrl(mx, my, level, url);
                if (scaled) texture = textures.getTextureFromUrl(scaled);
            }
        }
        // Keep the normal image visible through worker generation and image decode.
        texture ??= textures.getTextureFromUrl(url);
        if (!texture) continue;
        minimapRenderer.drawTile(texture, (map.x - worldX) * 4, (worldY - map.z - size) * 4, size * 4);
    }

    for (const map of maps) {
        for (const icon of map.minimapIcons?.[level] ?? []) {
            const point = project((map.x + icon.localX + 0.5 - worldX) * 4,
                (worldY - map.z - icon.localY - 0.5) * 4);
            minimapRenderer.drawOverlay(textures.getWidgetSpriteById(icon.spriteId), point.x, point.y);
        }
    }
    for (const dot of getMinimapDots(client, view)) {
        minimapRenderer.queueDot(textures.getByNameToken(`mapdots,${dot.frame}`),
            (dot.x - worldX) * 4, (worldY - dot.z) * 4);
    }
    minimapRenderer.flushDots();
    if (!hidden) renderer.drawQuad(null, centerX - 1.5, centerY - 1.5, 3, 3);

    drawHintArrow(textures, minimapRenderer, client, view, mask, zoom, now);

    const destination = client.clientState.destination;
    if (destination && (destination.level ?? level) === level) {
        if (Math.floor(worldX) === destination.x && Math.floor(worldY) === destination.y) {
            client.clientState.destination = undefined;
        } else {
            const flag = textures.getByNameToken("mapmarker,0");
            if (flag) {
                const point = project((destination.x + 0.5 - worldX) * 4, (worldY - destination.y - 0.5) * 4);
                minimapRenderer.drawOverlay(flag, point.x, point.y, flag.width, flag.height, 0,
                    Math.floor(flag.width / 2), Math.floor(flag.height / 2));
            }
        }
    }
    renderer.setMask();

    if (!clickMask || !manager.isMinimapClickable()) return;
    const clickCenterX = clickMask.x + clickMask.width / 2;
    const clickCenterY = clickMask.y + clickMask.height / 2;
    const cos = Math.cos(angle), sin = Math.sin(angle);
    const contains = (px, py) => px >= clip.x0 && px < clip.x1 && py >= clip.y0 && py < clip.y1 &&
        containsMinimapPoint(clickMask, px, py);
    minimapRenderer.clickGeometry = {
        centerX: clickCenterX, centerY: clickCenterY, contains,
        tileAt(px, py) {
            if (!contains(px, py)) return;
            const dx = px - clickCenterX, dy = py - clickCenterY;
            return {x: Math.floor(worldX + (dx * cos + dy * sin) / (4 * zoom)),
                y: Math.floor(worldY - (-dx * sin + dy * cos) / (4 * zoom))};
        },
    };
}

export function renderWidgetTreeGL(renderer, root, options) {
    const {manager, textures, models, hitRects} = options;

    let drag;
    function draw(widget, parentX, parentY, parentClip, dragging = false) {
        if (widget.hidden) return;
        if (options.hitsOnly && !widget.isLayoutValid) manager.ensureLayout(widget);
        const {width, height} = widget;
        const x = parentX + widget.x, y = parentY + widget.y;
        const clip = intersect(parentClip, {x0: x, y0: y, x1: x + width, y1: y + height});
        if (clip.x1 <= clip.x0 || clip.y1 <= clip.y0) return;
        const drawClip = options.damage ? intersect(clip, options.damage) : clip;
        const paint = drawClip.x1 > drawClip.x0 && drawClip.y1 > drawClip.y0;
        if (!dragging && (!options.damage || options.refreshHits)) {
            if (!options.hitsOnly) widget.rootIndex = root.rootIndex;
            hitRects.push({widget, x, y, ...clip});
            if (options.drag?.widget === widget) {
                drag = options.drag;
                return;
            }
        }
        // A changed root also replaces the hit list, including undamaged siblings.
        if (!paint && !options.refreshHits) return;
        if (paint && !options.hitsOnly) renderer.clip(drawClip);
        else if (widget.type !== 0 || widget.contentType === 1338 || widget.contentType === 1339 ||
            widget.contentType === 1400 || widget.contentType === 1401) return;
        const alpha = dragging && widget.dragRenderBehaviour !== 1
            ? 0.5 : (255 - (widget.transparency ?? widget.opacity ?? 0)) / 255;
        if (widget.contentType === 1400 || widget.contentType === 1401) {
            if (options.worldMap) drawWorldMap(options.worldMap, renderer, textures, widget, x, y);
            return;
        }
        if (widget.contentType === 1338 && options.minimapRenderer) {
            drawMinimap(renderer, options, widget, x, y, clip);
            return;
        }
        if (widget.contentType === 1339 && options.minimapRenderer) {
            drawCompass(renderer, options, widget, x, y);
            return;
        }
        switch (widget.type) {
            case 0: {
                if (options.widgetOverlayAnchors?.has(widget.uid)) options.widgetOverlayAnchorDrawn?.();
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
                const image = widget.isNpcChathead || widget.isPlayerChathead
                    ? models.renderModelCanvas(widget)
                    : models.renderToCanvasExtents(widget, itemModel ?? widget.modelId ?? -1);
                if (image) {
                    renderer.clip(options.damage ? intersect(parentClip, options.damage) : parentClip);
                    renderer.drawModelTexture(image, x + (width >> 1), y + (height >> 1));
                }
                break;
            }
        }
    }
    draw(root, options.origin?.x ?? 0, options.origin?.y ?? 0, options.clip);
    if (drag) draw(drag.widget, drag.x - drag.widget.x, drag.y - drag.widget.y, options.clip, true);
}

function drawWorldMapIcons(worldMap, renderer, textures, squares, projectX, projectY, scale) {
    const state = worldMap.worldMapState;
    if (!state.elementsEnabled) return;
    const labels = [];
    for (const {mapX, mapY, level} of squares) {
        for (const icon of worldMap.getWorldMapIcons(mapX, mapY, level)) {
            const {elementId, category, spriteId} = icon;
            if (icon.worldMapVisible === false || !state.isElementEnabled(elementId) ||
                (category >= 0 && !state.isCategoryEnabled(category))) continue;
            const px = projectX(icon.displayX + 0.5), py = projectY(icon.displayY + 0.5);
            if (state.shouldFlashIcon({element: elementId, category})) {
                const flash = getWorldMapFlashTexture(renderer);
                if (flash) renderer.drawQuad(flash, px - 15, py - 15, 30, 30);
            }
            const sprite = textures.getWidgetSpriteById(spriteId);
            if (sprite) {
                const offsetX = [sprite.width / 2, 0, sprite.width][icon.horizontalAlignment ?? 0];
                const offsetY = [sprite.height / 2, sprite.height, 0][icon.verticalAlignment ?? 0];
                renderer.drawQuad(sprite.texture, px - offsetX, py - offsetY, sprite.width, sprite.height);
            }
            const textSize = icon.textSize ?? 0;
            if (icon.name && scale >= (textSize === 0 ? 3 : textSize === 1 ? 2 : 0)) {
                labels.push({icon, px, py});
            }
        }
    }
    for (const {icon, px, py} of labels) drawWorldMapLabelGL(renderer, textures, icon, px, py);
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
        const visible = getWorldMapRetainedSquares(bounds, displayX, displayY, width, height, scale, level, 64);
        if (imageCache) {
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
        drawWorldMapIcons(worldMap, renderer, textures, visible, projectX, projectY, scale);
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
