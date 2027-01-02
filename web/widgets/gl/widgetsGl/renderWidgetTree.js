import { cleanPlayerName, stripNameIcon } from "../../../rs/cs2/SocialSort.js";
import { spriteMaskRows } from "./widgetDrawRules.js";
import { hintArrow, hintArrowTileOffset, isHintArrowBlinkOn } from "../../../game/HintArrow.js";
import { npcActorId } from "../../../game/ecs/NpcEcs.js";
import { INTERACTION_WORLD_ROOT, TileInteractionMode } from "../../../game/InteractionModes.js";
import { playerDeckId } from "../../../render/render/worldEntityPlacement.js";
import { minimapWorlds } from "../minimapWorlds.js";
import { getAppearance } from "../../../rs/config/player/PlayerAppearance.js";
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

// class59.method1346 keeps the last nonzero team from the twelve worn
// slots. The browser bridge supplies item IDs, so use the loaded definitions.
const playerTeams = new WeakMap();
function minimapTeam(player, loader) {
    if (player?.team !== undefined) return player.team;
    if (!player?.equipment || !loader) return 0;
    const cached = playerTeams.get(player);
    if (cached?.equipment === player.equipment && cached.loader === loader) return cached.team;
    let team = 0;
    for (const id of getAppearance(player).equip) {
        if (id >= 0) team = loader.load(id)?.team || team;
    }
    playerTeams.set(player, {equipment: player.equipment, loader, team});
    return team;
}

// Rev243 kc scans X then Y across the whole scene. Merge the worker's
// sorted lists for this view (at most nine squares or one instance).
function drawLandmarks(renderer, view, minimap, textures) {
    const lists = [];
    for (const {x, z} of view.maps) {
        const icons = renderer.getMinimapIcons(x >> 6, z >> 6, view.level);
        if (icons?.length) lists.push({x, z, icons, index: 0});
    }
    for (;;) {
        let next, x, z;
        for (const list of lists) {
            const icon = list.icons[list.index];
            if (!icon) continue;
            const tileX = list.x + icon.localX, tileZ = list.z + icon.localY;
            if (!next || tileX < x || (tileX === x && tileZ < z)) {
                next = list;
                x = tileX;
                z = tileZ;
            }
        }
        if (!next) return;
        const icon = next.icons[next.index++];
        const sprite = textures.peekSpriteById(icon.spriteId);
        if (sprite) minimap.drawLandmark(sprite, x, z, view);
    }
}

function drawMinimapDots(client, view, minimap, textures) {
    const {level, players, npcs, now, playerFraction} = view;
    const frames = [];
    function dot(x, z, frame) {
        const point = minimap.projectMarker(x, z, view);
        if (!point) return;
        const sprite = frames[frame] ??= textures.getByNameToken(`mapdots,${frame}`);
        minimap.queueDot(sprite, point);
    }

    // Collect nested dots in one pass. ly interleaves the ship sprites and
    // their decks, then mb draws the root players over the entire group.
    for (const pile of client.groundItems.pilesByTile.values()) {
        const {tile, worldViewId = -1} = pile[0];
        if (worldViewId < 0) {
            if (tile.level === level) dot(tile.x + 0.5, tile.y + 0.5, 0);
        } else {
            const deck = view.decks?.get(worldViewId);
            // pc transforms the south-west corner for a nested item.
            if (deck && !deck.hidden && tile.level === deck.level) (deck.items ??= []).push(tile);
        }
    }
    for (const npc of npcs.values()) {
        const id = npc.worldViewId ?? -1;
        const deck = id >= 0 ? view.decks?.get(id) : undefined;
        if ((id >= 0 && !deck) || deck?.hidden || npc.level !== (deck?.level ?? level)) continue;
        const type = client.npcEcs.npcTypeLoader?.load(npc.modelType ?? npc.type);
        if (!type?.drawMapDot || !type.isInteractable) continue;
        if (deck) (deck.npcs ??= []).push(npc);
        else {
            const {x, z} = npcCentre(npc, now);
            dot(x, z, 1);
        }
    }

    const loader = client.cs2Types?.objTypeLoader;
    const localTeam = minimapTeam(view.local, loader);
    const context = client.cs2Vm?.context;
    const name = actor => actor.name?.replace(/<[^>]*>/g, "").trim().toLowerCase();
    const friends = new Set();
    for (const row of context?.friendList ?? []) {
        friends.add(cleanPlayerName(row.name));
        if (row.previousName) friends.add(cleanPlayerName(row.previousName));
    }
    const friendsChat = new Set(context?.clanMembers?.map(name));
    const clan = new Set([...(context?.clanSettings?.memberNames ?? []), ...(context?.clanChannel?.userNames ?? [])]
        .map(value => name({name: value})));
    function playerDot(player, deck) {
        const {x, z} = actorPosition(player, now, playerFraction);
        const username = name(player);
        const friendKey = cleanPlayerName(stripNameIcon(player.name ?? ""));
        const frame = friendKey && friends.has(friendKey) ? 3 :
            localTeam && localTeam === minimapTeam(player, loader) ? 4 :
            username && friendsChat.has(username) ? 5 : username && clan.has(username) ? 6 : 2;
        if (deck) {
            const p = deck.project(x + 0.5, z + 0.5);
            dot(p.x, p.z, frame);
        } else dot(x + 0.5, z + 0.5, frame);
    }
    if (view.decks) {
        for (const player of players.values()) {
            const deck = view.decks.get(playerDeckId(client, player));
            if (deck && !deck.hidden && !player.hidden && player.level === deck.level) {
                (deck.players ??= []).push(player);
            }
        }
        for (const deck of view.decks.values()) {
            if (deck.hidden) continue;
            const {x, z, orientation} = deck.entity.position;
            const point = minimap.projectMarker(x / 128, z / 128, view);
            if (point && deck.type.spriteId >= 0) {
                const sprite = textures.peekSpriteById(deck.type.spriteId);
                if (sprite) {
                    minimap.flushDots();
                    minimap.drawShip(sprite, point, orientation);
                }
            }
            for (const tile of deck.items ?? []) {
                const p = deck.project(tile.x, tile.y);
                dot(p.x, p.z, 0);
            }
            for (const npc of deck.npcs ?? []) {
                const p = npcCentre(npc, now, deck);
                dot(p.x, p.z, 1);
            }
            for (const player of deck.players ?? []) playerDot(player, deck);
        }
    }
    for (const player of players.values()) {
        if (player.level === level && !player.hidden && playerDeckId(client, player) === -1) playerDot(player);
    }
    minimap.flushDots();
}

function npcCentre(npc, now, deck) {
    const {x, z} = actorPosition(npc, now);
    const center = (npc.size ?? 1) / 2;
    return deck ? deck.project(x + center, z + center, true) : {x: x + center, z: z + center};
}

function getHintArrowTarget(client, view) {
    if (hintArrow.type === 2) {
        const [subX, subY] = hintArrowTileOffset(hintArrow.position);
        const x = hintArrow.x + subX / 128, z = hintArrow.y + subY / 128;
        const deck = client.worldViewManager?.findWorldViewAt?.(hintArrow.x, hintArrow.y);
        return deck ? view.decks?.get(deck.id)?.project(x, z) : {x, z};
    }
    if (hintArrow.type === 4) {
        const entity = client.worldViewManager?.getWorldEntity(hintArrow.worldEntityIndex);
        if (entity?.hasPosition && (!view.decks || view.decks.has(hintArrow.worldEntityIndex))) return {x: (entity.position.x | 0) / 128, z: (entity.position.z | 0) / 128};
        return;
    }
    if (hintArrow.type === 1) {
        // ti follows the packet actor even if its current form suppresses its dot.
        const npc = client.npcEcs.actors.get(hintArrow.npcId);
        if (npc) return npcCentre(npc, view.now);
        for (const deck of view.decks?.values() ?? []) {
            const actor = client.npcEcs.actors.get(npcActorId(hintArrow.npcId, deck.view.id));
            if (actor) return npcCentre(actor, view.now, deck);
        }
    }
    if (hintArrow.type === 3) {
        if ((view.local?.serverId ?? view.local?.id) === hintArrow.playerId) {
            return playerDeckId(client, view.local) >= 0 ? view.rider : view;
        }
        const player = view.players?.get(hintArrow.playerId);
        if (!player) return;
        const {x, z} = actorPosition(player, view.now, view.playerFraction);
        const id = playerDeckId(client, player);
        return id === -1 ? {x: x + 0.5, z: z + 0.5} : view.decks?.get(id)?.project(x + 0.5, z + 0.5);
    }
}

function drawHintArrow(textures, minimap, client, view, now) {
    if (!hintArrow.type || !isHintArrowBlinkOn(now)) return;
    const target = getHintArrowTarget(client, view);
    if (!target) return;
    // jl selects the edge arrow strictly between 65 and 300 pixels.
    // At 300 the normal marker path also culls the target.
    const point = minimap.projectMarker(target.x, target.z, view, 300 * 300 - 1);
    if (!point) return;
    if (point.distanceSquared > 65 * 65) minimap.drawEdgeArrow(textures.getByNameToken("mapedge,0"), point);
    else minimap.drawMarker(textures.getByNameToken("mapmarker,1"), point);
}

function drawDestination(client, view, minimap, textures, destination) {
    const {x, y, level, worldViewId} = destination;
    const worlds = client.worldViewManager;
    const deck = worldViewId >= 0 ? worlds?.getWorldView(worldViewId) : worlds?.findWorldViewAt?.(x, y);
    if (worldViewId >= 0 && !deck) return;
    if (level !== undefined && level !== (deck ? view.decks?.get(deck.id)?.level : view.level)) return;
    const actor = deck ? actorPosition(view.local, view.now, view.playerFraction) : undefined;
    if (Math.floor(actor ? actor.x + 0.5 : view.x) === x && Math.floor(actor ? actor.z + 0.5 : view.z) === y) {
        client.clientState.destination = undefined;
        return;
    }
    // SET_MAP_FLAG stores build-local tiles. pm always draws these relative
    // to the root origin, even when the walk target belongs to a deck.
    if (deck && (!worlds.rootBase || !view.decks?.has(deck.id) || x === deck.baseX)) return;
    const dx = deck ? x - deck.baseX + worlds.rootBase[0] : x;
    const dz = deck ? y - deck.baseY + worlds.rootBase[1] : y;
    const point = minimap.projectMarker(dx + 0.5, dz + 0.5, view);
    if (point) minimap.drawMarker(textures.getByNameToken("mapmarker,0"), point);
}

function drawHelm(client, minimap, textures, now) {
    if (client.interactionModes?.tileMode(INTERACTION_WORLD_ROOT) !== TileInteractionMode.Heading) return;
    const pointer = client.widgetPointer;
    if (pointer && containsMinimapPoint(minimap.mask, pointer.x, pointer.y)) {
        const dx = Math.floor(pointer.x) - minimap.markerX, dy = Math.floor(pointer.y) - minimap.markerY;
        const direction = Math.round(Math.atan2(dy, dx) / 0.0030679615) - 512 - (minimap.yaw >> 3);
        minimap.drawHeading(textures.getByNameToken("mapmarker,2"), ((direction + 64) & 2047) >> 7);
    }
    const sent = client.clientState.helmHeading;
    if (sent && now < sent.until && sent.entity === client.worldViewManager.getWorldEntity(sent.id)) {
        minimap.drawHeading(textures.getByNameToken("mapmarker,3"), sent.heading);
    }
}

function drawMinimap(renderer, {manager, textures, minimapRenderer, client, now}, widget, x, y, clip) {
    minimapRenderer.clickGeometry = client.minimapGeometry = undefined;
    const scene = client.renderer?.minimapView;
    const spriteOptions = {
        borderType: widget.borderType | 0, shadowColor: (widget.graphicShadow ?? widget.shadowColor) | 0,
        flipH: Boolean(widget.horizontalFlip || widget.flippedH),
        flipV: Boolean(widget.verticalFlip || widget.flippedV),
    };
    const mask = getMinimapMask(textures, widget.spriteId, widget, x, y, spriteOptions);
    if (!mask) return;
    if (!scene || !manager.isMinimapMapVisible()) {
        renderer.setMask(mask);
        renderer.drawQuad(null, mask.x, mask.y, mask.width, mask.height, 0);
        renderer.setMask();
        return;
    }
    const clickMask = widget.spriteId2 >= 0 && widget.spriteId2 !== widget.spriteId
        ? getMinimapMask(textures, widget.spriteId2, widget, x, y, spriteOptions) : mask;
    const view = minimapWorlds(client, scene);
    const {x: worldX, z: worldY, level, angle, maps, hidden} = view;
    const zoom = (client.minimapZoom ?? 4) / 4;
    minimapRenderer.begin(mask, angle, zoom);
    client.minimapGeometry = createMinimapGeometry(view, minimapRenderer, widget, x, y, client.clientState);

    for (const map of maps) {
        const size = map.size ?? 64;
        const dx = map.x - worldX, dy = worldY - map.z - size;
        if (!minimapRenderer.visible(dx, dy, size)) continue;
        const floor = client.getMinimapFloor(map.x >> 6, map.z >> 6, level);
        if (floor) minimapRenderer.queueLayer(floor, map);
    }
    minimapRenderer.flushLayers(view, client.mapScenes);

    drawLandmarks(client.renderer, view, minimapRenderer, textures);
    drawMinimapDots(client, view, minimapRenderer, textures);
    drawHintArrow(textures, minimapRenderer, client, view, now);

    const destination = client.clientState.destination;
    if (destination) drawDestination(client, view, minimapRenderer, textures, destination);
    drawHelm(client, minimapRenderer, textures, now);
    if (!hidden) {
        const rider = view.rider;
        minimapRenderer.drawLocalPlayer(rider && minimapRenderer.projectMarker(rider.x, rider.z, view, Infinity));
    }
    renderer.setMask();

    if (!clickMask || !manager.isMinimapClickable()) return;
    minimapRenderer.clickGeometry = client.minimapGeometry.clicks(clickMask, clip);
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
