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
import {OverlayFloorType} from "../config/floortype/OverlayFloorType.js";

const minimapRgb = hsl => hsl == null ? 0 : HSL_RGB_MAP[adjustHslLight(hsl, 96)];

const tileShape2D = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 0, 1, 1, 1, 1],
    [1, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    [0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 1],
    [0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0],
    [1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1],
    [1, 1, 1, 1, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1],
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 1, 1],
];

const tileRotation2D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    [12, 8, 4, 0, 13, 9, 5, 1, 14, 10, 6, 2, 15, 11, 7, 3],
    [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
    [3, 7, 11, 15, 2, 6, 10, 14, 1, 5, 9, 13, 0, 4, 8, 12],
];

// Each stroke owns up to four source samples. Later strokes and opaque sprite
// texels can cover any subset, including the shared pixel of an L-shaped wall.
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
        // Exact ordered sprite placements tell a live update whether the PNG is reusable.
        return {walls: Uint8Array.from(records), sprites: Int16Array.from(this.sprites)};
    }
}

export class MinimapImageRenderer {
    constructor(locTypeLoader, mapScenes, textureLoader) {
        this.locTypeLoader = locTypeLoader;
        this.loadMapScenes = mapScenes;
        this.textureLoader = textureLoader;
    }

    getMapScenes() {
        return this.mapScenes ??= this.loadMapScenes().then(sprites => sprites ?? []).catch(error => {
            this.mapScenes = undefined;
            throw error;
        });
    }

    async renderMinimap(square, level, neighbors = [], border = 0) {
        const size = square.size ?? 64, width = size * 4;
        const pixels = new Int32Array(width * width).fill(1);
        const overlayColors = new Map();
        const plane = square.planes[level], above = square.planes[level + 1];
        for (const source of [plane, above]) {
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
        const drawPlanes = (tile, draw) => {
            if (plane && !(plane.renderFlags?.[tile] & 0x18)) draw(plane);
            if (above?.renderFlags?.[tile] & 8) draw(above);
        };
        const offsetAt = (x, y) => ((size - y - 1) * width + x) * 4;
        for (let y = 0; y < size; y++) {
            for (let x = 0; x < size; x++) {
                const tile = x * size + y;
                drawPlanes(tile, source => this.drawTile(pixels, offsetAt(x, y), width, source,
                    tile, x * (size + 1) + y, overlayColors));
            }
        }

        const layer = await this.renderScenery(square, level, neighbors, border, pixels);
        return {pixels, layer};
    }

    // A partial build has placements and flags but no blended terrain. Reuse
    // the same occlusion pass without rasterizing or encoding a new floor.
    async renderScenery(square, level, neighbors = [], border = 0, pixels) {
        const size = square.size ?? 64, width = size * 4;
        const plane = square.planes[level], above = square.planes[level + 1];
        const mapScenes = await this.getMapScenes();
        // This pass is synchronous after sprite loading. Only the packed output
        // escapes, so successive floors can share the worker's scratch grid.
        if (!this.owners || this.owners.length < width * width) this.owners = new Uint32Array(width * width);
        else this.owners.fill(0, 0, width * width);
        const layer = new WallLayer(width, border, this.owners);
        // TSPS rasterizes the border before cropping. Only map-scene sprites
        // anchored in the adjacent square can overlap this square's output.
        for (const neighbor of neighbors) {
            if (!neighbor) continue;
            const dx = (neighbor.square[0] - square.square[0]) * size;
            const dy = (neighbor.square[1] - square.square[1]) * size;
            for (const planeLevel of [level, level + 1]) {
                const source = neighbor.planes[planeLevel];
                for (const [id, x, y, shape, rotation] of source?.minimapLocs ?? source?.locPlacements ?? []) {
                    const flags = source.renderFlags?.[x * size + y] ?? 0;
                    if (planeLevel === level ? flags & 0x18 : !(flags & 8)) continue;
                    if (this.locTypeLoader.load(id)?.mapSceneId >= 0) {
                        this.drawLoc(layer, pixels, [id, x + dx, y + dy, shape, rotation], mapScenes);
                    }
                }
            }
        }

        const locations = new Map();
        for (const source of [plane, above]) {
            if (!source) continue;
            for (const loc of source.minimapLocs ?? source.locPlacements ?? source.locations ?? []) {
                const [, x, y, shape] = loc;
                const slot = shape <= 3 ? 0 : shape >= 9 && shape < 22 ? 1 : shape === 22 ? 2 : -1;
                if (slot < 0) continue;
                const tile = x * size + y, flags = source.renderFlags?.[tile] ?? 0;
                if (source === plane ? flags & 0x18 : !(flags & 8)) continue;
                if (!locations.has(tile)) locations.set(tile, []);
                const slots = locations.get(tile);
                const index = slot + (source === above ? 3 : 0);
                if (slot === 1) slots[index] ??= loc;
                else slots[index] = loc;
            }
        }
        // Preserve the original x, y, plane and slot order, including bridge tiles.
        for (const tile of [...locations.keys()].sort((a, b) => a - b)) {
            for (const loc of locations.get(tile)) {
                if (loc) this.drawLoc(layer, pixels, loc, mapScenes);
            }
        }
        return layer.finish();
    }

    drawTile(pixels, offset, width, plane, tile, corner, overlayColors) {
        const underlay = plane.colors[tile] == null ? 0 : minimapRgb(plane.underlayCorners?.[corner]);
        const [primary, texture, shape = -1, rotation = 0, secondary] = plane.overlays?.[tile] ?? [];
        const overlay = overlayColors.get(`${primary},${texture},${secondary}`) ?? 0;
        const mask = tileShape2D[shape + 1];
        const order = tileRotation2D[rotation];
        for (let row = 0; row < 4; row++) {
            for (let col = 0; col < 4; col++) {
                const target = offset + row * width + col;
                if (mask[order[row * 4 + col]]) pixels[target] = overlay;
                else if (underlay) pixels[target] = underlay;
            }
        }
    }

    drawLoc(layer, pixels, [id, x, y, shape, rotation], mapScenes) {
        const {width} = layer;
        const loc = this.locTypeLoader.load(id);
        if (!loc) return;
        if (loc.mapSceneId >= 0) {
            const sprite = mapScenes?.[loc.mapSceneId];
            if (!sprite) return;
            const left = x * 4 + Math.trunc((loc.sizeX * 4 - sprite.frameWidth) / 2) + sprite.x;
            const top = (width / 4 - y - loc.sizeY) * 4 +
                Math.trunc((loc.sizeY * 4 - sprite.frameHeight) / 2) + sprite.y;
            const edge = layer.border * 4;
            if (left >= width - edge || top >= width - edge ||
                left + sprite.frameWidth <= edge || top + sprite.frameHeight <= edge) return;
            layer.sprites.push(loc.mapSceneId, left, top);
            for (let row = 0; row < sprite.frameHeight; row++) {
                if (top + row < 0 || top + row >= width) continue;
                for (let col = 0; col < sprite.frameWidth; col++) {
                    if (left + col < 0 || left + col >= width) continue;
                    const source = (row * sprite.frameWidth + col) * 4;
                    if (!sprite.pixels[source + 3]) continue;
                    const target = (top + row) * width + left + col;
                    layer.owners[target] = 0;
                    if (pixels) pixels[target] =
                        (sprite.pixels[source] << 16) | (sprite.pixels[source + 1] << 8) | sprite.pixels[source + 2];
                }
            }
            return;
        }
        const tint = loc.isInteractive !== 0 ? 16 : 0;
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
