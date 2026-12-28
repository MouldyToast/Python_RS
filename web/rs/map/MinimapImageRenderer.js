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
import {Scene} from "../scene/Scene.js";
import {OverlayFloorType} from "../config/floortype/OverlayFloorType.js";

const minimapRgb = hsl => hsl == null ? 0 : HSL_RGB_MAP[adjustHslLight(hsl, 96)];

// Low three bytes in the widget's RGBA upload order.
const bgr = rgb => ((rgb & 255) << 16) | (rgb & 0xff00) | (rgb >>> 16 & 255);

// Each stroke owns up to four source samples. Later strokes
// can cover any subset, including the shared pixel of an L-shaped wall.
class WallLayer {
    constructor(width, border, owners) {
        this.width = width;
        this.border = border;
        this.owners = owners;
        this.strokes = [];
        this.sprites = [];
    }

    add(x, y, type, start, stride) {
        const id = this.strokes.push({x, y, type, start, stride});
        for (let i = 0; i < (stride ? 4 : 1); i++) this.owners[start + i * stride] = id;
    }

    finish() {
        const {width, border, owners} = this;
        const records = [], active = new Map();
        const size = width / 4 - border * 2;
        for (const [index, stroke] of this.strokes.entries()) {
            const {x, y, type, start, stride} = stroke;
            const col = x - border, row = width / 4 - y - 1 - border;
            if (col < 0 || row < 0 || col >= size || row >= size) continue;
            const count = stride ? 4 : 1;
            for (let i = 0; i < count; i++) {
                if (owners[start + i * stride] !== index + 1) continue;
                const first = i;
                while (i + 1 < count && owners[start + (i + 1) * stride] === index + 1) i++;
                // View B stores inclusive quarter-tile endpoints in two bits each.
                // Codes >= 16 encode contiguous full tiles as length + 14.
                const code = first | (i << 2);
                if ((type & 15) < 4 && code === 12) {
                    const horizontal = type & 1;
                    const key = (type << 8) + (horizontal ? row : col);
                    const pos = horizontal ? col : row;
                    const prev = active.get(key);
                    if (prev !== undefined) {
                        const axis = prev + (horizontal ? 0 : 1);
                        const length = records[prev + 3] === 12 ? 1 : records[prev + 3] - 14;
                        if (pos === records[axis] + length || pos === records[axis] - 1) {
                            records[axis] = Math.min(pos, records[axis]);
                            records[prev + 3] = length + 15;
                            continue;
                        }
                    }
                    active.set(key, records.length);
                }
                records.push(col, row, type, code);
            }
        }
        // Sprite records use destination tiles relative to the cropped south-west corner.
        return {walls: Uint8Array.from(records), sprites: Int16Array.from(this.sprites)};
    }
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
        const plane = square.planes[level], above = square.planes[level + 1];
        for (const source of [plane?.below, plane, above]) {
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
            if (source.below && !(packed & 0xffffff)) write(source.below, tile, corner, index);
            if (source === plane && (source.renderFlags?.[tile] & 0x18)) return;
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
                if (plane) write(plane, tile, corner, index);
                if (above?.renderFlags?.[tile] & 8) write(above, tile, corner, index);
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
        const size = square.size ?? 64, width = size * 4;
        if (!this.owners || this.owners.length < width * width) this.owners = new Uint32Array(width * width);
        else this.owners.fill(0, 0, width * width);
        const layer = new WallLayer(width, border, this.owners);
        const collect = (source, dx, dy) => {
            const locations = new Map();
            for (let upper = 0; upper <= 1; upper++) {
                const plane = source.planes[level + upper];
                for (const loc of plane?.minimapLocs ?? plane?.locPlacements ?? plane?.locations ?? []) {
                    const [, x, y, shape] = loc;
                    if (source !== square) {
                        const pad = Scene.MAP_SQUARE_BORDER_SIZE;
                        if (x + dx < -pad || y + dy < -pad || x + dx >= size + pad || y + dy >= size + pad) continue;
                    }
                    const slot = shape <= 3 ? 0 : shape >= 9 && shape < 22 ? 1 : shape === 22 ? 2 : -1;
                    if (slot < 0) continue;
                    const tile = x * size + y, flags = plane.renderFlags?.[tile] ?? 0;
                    if (upper ? !(flags & 8) : flags & 0x18) continue;
                    if (!locations.has(tile)) locations.set(tile, []);
                    const slots = locations.get(tile), index = slot + upper * 3;
                    if (slot === 1) slots[index] ??= loc;
                    else slots[index] = loc;
                }
            }
            // Preserve View B stroke packing. The viewport merges sprite records
            // from all sources in Java's Z, X, plane and slot order.
            for (const tile of [...locations.keys()].sort((a, b) => a - b)) {
                locations.get(tile).forEach(([id, x, y, shape, rotation], slot) => {
                    let loc = this.locTypeLoader.load(id);
                    if (loc?.transforms && vars) loc = loc.transform(vars, this.locTypeLoader);
                    if (!loc) return;
                    if (loc.mapSceneId >= 0) {
                        layer.sprites.push(loc.mapSceneId, x + dx - border, y + dy - border,
                            loc.sizeX, loc.sizeY, slot);
                    } else if (source === square) {
                        this.drawWall(layer, x, y, shape, rotation, loc, slot);
                    }
                });
            }
        };
        collect(square, 0, 0);
        for (const neighbor of neighbors) {
            if (neighbor) collect(neighbor, (neighbor.square[0] - square.square[0]) * size,
                (neighbor.square[1] - square.square[1]) * size);
        }
        return layer.finish();
    }

    drawWall(layer, x, y, shape, rotation, loc, slot) {
        const {width} = layer;
        const tint = (loc.isInteractive !== 0 ? 16 : 0) | (slot >= 3 ? 32 : 0);
        const offset = ((width / 4 - y - 1) * width + x) * 4;
        const edge = direction => {
            const start = offset + (direction === 3 ? 3 * width : direction === 2 ? 3 : 0);
            layer.add(x, y, tint | direction, start, direction & 1 ? 1 : width);
        };
        if (shape === 0 || shape === 2) edge(rotation);
        if (shape === 2) edge((rotation + 1) & 3);
        if (shape === 3) {
            const corners = [0, 3, 3 * width + 3, 3 * width];
            layer.add(x, y, tint | (6 + rotation), offset + corners[rotation], 0);
        }
        if (shape === 9) {
            const down = rotation & 1;
            layer.add(x, y, tint | (4 + down), offset + (down ? 0 : 3), width + (down ? 1 : -1));
        }
    }
}
