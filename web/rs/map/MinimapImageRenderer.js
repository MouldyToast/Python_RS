/*
 * Copyright (c) 2023, dennisdev
 * Copyright (c) 2022, Abex
 * Copyright (c) 2022, Mark
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 * 1. Redistributions of source code must retain the above copyright notice, this
 *    list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright notice,
 *    this list of conditions and the following disclaimer in the documentation
 *    and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
 * ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
 * WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
 * DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
 * ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
 * (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
 * LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
 * ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
 * (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
 * SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
 */
import {adjustHslLight, HSL_RGB_MAP} from "../util/ColorUtil.js";
import {TILE_FLAG_BRIDGE, TILE_FLAG_VIS_BELOW} from "../../game/scene/TileRenderFlags.js";
import {Scene} from "../scene/Scene.js";
import {OverlayFloorType} from "../config/floortype/OverlayFloorType.js";

const minimapRgb = hsl => hsl == null ? 0 : HSL_RGB_MAP[adjustHslLight(hsl, 96)];

// Low three bytes in the widget's RGBA upload order.
const bgr = rgb => ((rgb & 255) << 16) | (rgb & 0xff00) | (rgb >>> 16 & 255);

export function minimapBridgeOffset(planes, tile) {
    return Number(!!(planes[1]?.renderFlags?.[tile] & TILE_FLAG_BRIDGE));
}

// client.ob tests the low 24 bits of the deck. Every resolved palette
// entry is nonzero, including black. Only a solid overlay replaces the base.
function linkedVisible(deck, tile) {
    const overlay = deck.overlays?.[tile];
    if (!overlay || overlay[2]) return deck.colors?.[tile] == null;
    const [primary, texture, , , secondary] = overlay;
    return secondary == null && texture == null && (primary == null || primary === 0xff00ff);
}

// client.si visits the linked, current and promoted slots independently.
// Flags stay on the display plane when a bridge shifts the column.
function visible(planes, level, tile, layer) {
    if (layer === -1) return level === 0 && linkedVisible(planes[1], tile);
    if (layer === 0) return !(planes[level].renderFlags?.[tile] & 0x18);
    return layer === 1 && (planes[level + 1]?.renderFlags?.[tile] & TILE_FLAG_VIS_BELOW);
}

export class MinimapImageRenderer {
    constructor(locTypeLoader, textureLoader) {
        this.locTypeLoader = locTypeLoader;
        this.textureLoader = textureLoader;
    }

    async renderTerrain(square, level, border = 0) {
        const size = square.size ?? 64, width = size - 2 * border;
        const tiles = new Uint32Array(2 * width * width);
        const extra = [];
        const overlayColors = new Map();
        const {planes} = square;
        for (const source of planes.slice(level, level + 3)) {
            for (const overlay of Object.values(source?.overlays ?? {})) {
                const [primary, texture, , , secondary] = overlay;
                const key = `${primary},${texture},${secondary}`;
                if (overlayColors.has(key)) continue;
                let hsl;
                if (secondary != null) hsl = OverlayFloorType.packedHsl(secondary);
                else if (texture != null) hsl = await this.textureLoader.getAverageHsl(texture);
                else if (primary != null && primary !== 0xff00ff) hsl = OverlayFloorType.packedHsl(primary);
                overlayColors.set(key, hsl);
            }
        }
        for (const [key, hsl] of overlayColors) overlayColors.set(key, minimapRgb(hsl));
        // X advances first, starting in the south-west. A pair holds the
        // shape/rotation and underlay, then the overlay. Preserve overlapping
        // surfaces as ordered triples after the grid for transparent cutouts.
        const write = (source, tile, corner, index) => {
            let packed = source.colors?.[tile] == null ? 0 : bgr(minimapRgb(source.underlayCorners?.[corner]));
            const overlay = source.overlays?.[tile];
            let color = 0;
            if (overlay) {
                const [primary, texture, shape, rotation, secondary] = overlay;
                const over = overlayColors.get(`${primary},${texture},${secondary}`);
                // eb stores both solid shapes as a single paint. Only a tile
                // model clamps its overlay to RGB 1 and retains two colours.
                if (!shape) packed = bgr(over);
                else {
                    packed |= ((shape + 1) * 4 + rotation) << 24;
                    color = bgr(Math.max(1, over)) | 0xff000000;
                }
            }
            if (!packed) return;
            if (tiles[index]) extra.push(index / 2, packed, color);
            else {
                tiles[index] = packed;
                tiles[index + 1] = color;
            }
        };
        for (let z = 0; z < width; z++) {
            for (let x = 0; x < width; x++) {
                const tile = (x + border) * size + z + border;
                const corner = tile + x + border, index = (z * width + x) * 2;
                const current = level + minimapBridgeOffset(planes, tile);
                for (let raw = level; raw <= current + 1 && raw < planes.length; raw++) {
                    if (visible(planes, level, tile, raw - current)) write(planes[raw], tile, corner, index);
                }
            }
        }
        if (!extra.length) return tiles;
        const result = new Uint32Array(tiles.length + extra.length);
        result.set(tiles);
        result.set(extra, tiles.length);
        return result;
    }

    // Slot selection also runs on partial builds, which have no blended terrain.
    renderScenery(square, level, neighbors = [], border = 0, vars) {
        const size = square.size ?? 64, walls = [], sprites = [];
        const collect = (source, dx, dy) => {
            const locations = new Map();
            const {planes} = source;
            for (let raw = level; raw <= level + 2 && raw < planes.length; raw++) {
                const plane = planes[raw];
                for (const loc of plane?.minimapLocs ?? plane?.locPlacements ?? plane?.locations ?? []) {
                    const [, x, y, shape] = loc;
                    if (source !== square) {
                        const pad = Scene.MAP_SQUARE_BORDER_SIZE;
                        if (x + dx < -pad || y + dy < -pad || x + dx >= size + pad || y + dy >= size + pad) continue;
                    }
                    const slot = shape <= 3 ? 0 : shape >= 9 && shape < 22 ? 1 : shape === 22 ? 2 : -1;
                    if (slot < 0) continue;
                    const tile = x * size + y;
                    const layer = raw - level - minimapBridgeOffset(planes, tile);
                    if (!visible(planes, level, tile, layer)) continue;
                    if (!locations.has(tile)) locations.set(tile, []);
                    const slots = locations.get(tile), index = slot + (layer + 1) * 3;
                    if (slot === 1) slots[index] ??= loc;
                    else slots[index] = loc;
                }
            }
            // The widget orders walls and sprites across all visible squares.
            for (const tile of [...locations.keys()].sort((a, b) => a - b)) {
                locations.get(tile).forEach(([id, x, y, shape, rotation], index) => {
                    const slot = index - 3;
                    let loc = this.locTypeLoader.load(id);
                    if (loc?.transforms && vars) loc = loc.transform(vars, this.locTypeLoader);
                    if (!loc) return;
                    if (loc.mapSceneId >= 0) {
                        sprites.push(loc.mapSceneId, x + dx - border, y + dy - border,
                            loc.sizeX, loc.sizeY, slot);
                    } else if (source === square && (shape === 0 || shape === 2 || shape === 3 || shape === 9) &&
                        x >= border && y >= border && x < size - border && y < size - border) {
                        // Unlike a sprite, a wall never extends outside its own tile.
                        const flags = rotation | (loc.isInteractive !== 0 ? 4 : 0) | (slot < 0 ? 16 : slot >= 3 ? 8 : 0);
                        walls.push(x - border, y - border, shape, flags);
                    }
                });
            }
        };
        collect(square, 0, 0);
        for (const neighbor of neighbors) {
            if (neighbor) collect(neighbor, (neighbor.square[0] - square.square[0]) * size,
                (neighbor.square[1] - square.square[1]) * size);
        }
        return {walls: Uint8Array.from(walls), sprites: Int16Array.from(sprites)};
    }
}
