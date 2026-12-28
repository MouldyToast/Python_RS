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

// Pixel centres in the original 4×4 floor mask for each possible tile span.
const maskSamples = [null, null, [1, 3], [0, 2, 3], [0, 1, 2, 3]];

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

    async renderMinimap(square, level, neighbors = [], zoom = 4, border = 0) {
        const size = square.size ?? 64, width = size * zoom;
        // Snap shared edges, not tile widths. Anchor the fractional grid at the
        // cropped square so padded and unpadded builds have the same pixels.
        const phase = Math.ceil(border * zoom) - border * zoom;
        const edges = Int32Array.from({length: size + 1}, (_, i) => Math.floor(i * zoom + phase));
        const grid = {width, size, edges, zoom, phase};
        const pixels = new Int32Array(width * width).fill(1);
        const mapScenes = await this.getMapScenes();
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
        for (let y = 0; y < size; y++) {
            const top = edges[size - y - 1], h = edges[size - y] - top;
            for (let x = 0; x < size; x++) {
                const tile = x * size + y;
                drawPlanes(tile, source => this.drawTile(pixels, top * width + edges[x], width, source,
                    tile, x * (size + 1) + y, overlayColors, edges[x + 1] - edges[x], h));
            }
        }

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
                        this.drawLoc(pixels, grid, [id, x + dx, y + dy, shape, rotation], mapScenes);
                    }
                }
            }
        }

        const locations = new Map();
        for (const source of [plane, above]) {
            if (!source) continue;
            const byTile = new Map();
            for (const loc of source.minimapLocs ?? source.locPlacements ?? source.locations ?? []) {
                const [, x, y, shape] = loc;
                const slot = shape <= 3 ? 0 : shape >= 9 && shape < 22 ? 1 : shape === 22 ? 2 : -1;
                if (slot < 0) continue;
                const tile = x * size + y;
                if (!byTile.has(tile)) byTile.set(tile, []);
                if (slot === 1) byTile.get(tile)[slot] ??= loc;
                else byTile.get(tile)[slot] = loc;
            }
            locations.set(source, byTile);
        }
        for (let x = 0; x < size; x++) {
            for (let y = 0; y < size; y++) {
                const tile = x * size + y;
                drawPlanes(tile, source => {
                    for (const loc of locations.get(source).get(tile) ?? []) {
                        if (loc) this.drawLoc(pixels, grid, loc, mapScenes);
                    }
                });
            }
        }
        return pixels;
    }

    drawTile(pixels, offset, width, plane, tile, corner, overlayColors, w, h) {
        const underlay = plane.colors[tile] == null ? 0 : minimapRgb(plane.underlayCorners?.[corner]);
        const [primary, texture, shape = -1, rotation = 0, secondary] = plane.overlays?.[tile] ?? [];
        const overlay = overlayColors.get(`${primary},${texture},${secondary}`) ?? 0;
        const mask = tileShape2D[shape + 1];
        const order = tileRotation2D[rotation];
        const rows = maskSamples[h], cols = maskSamples[w];
        for (let row = 0; row < h; row++) {
            for (let col = 0; col < w; col++) {
                const target = offset + row * width + col;
                if (mask[order[rows[row] * 4 + cols[col]]]) pixels[target] = overlay;
                else if (underlay) pixels[target] = underlay;
            }
        }
    }

    drawLoc(pixels, {width, size, edges, zoom, phase}, [id, x, y, shape, rotation], mapScenes) {
        const loc = this.locTypeLoader.load(id);
        if (!loc) return;
        if (loc.mapSceneId >= 0) {
            const sprite = mapScenes?.[loc.mapSceneId];
            if (!sprite) return;
            // Sample in the original sprite space, including frame padding. A
            // neighbouring square must pick the same samples at a shared edge.
            const left = x * 4 + Math.trunc((loc.sizeX * 4 - sprite.frameWidth) / 2) + sprite.x;
            const top = (size - y - loc.sizeY) * 4 +
                Math.trunc((loc.sizeY * 4 - sprite.frameHeight) / 2) + sprite.y;
            const edge = p => Math.ceil(p * zoom / 4 + phase - 0.5);
            const right = Math.min(width, edge(left + sprite.frameWidth));
            const bottom = Math.min(width, edge(top + sprite.frameHeight));
            const start = Math.max(0, edge(left));
            for (let py = Math.max(0, edge(top)); py < bottom; py++) {
                const row = Math.floor((py + 0.5 - phase) * 4 / zoom) - top;
                for (let px = start; px < right; px++) {
                    const col = Math.floor((px + 0.5 - phase) * 4 / zoom) - left;
                    const source = (row * sprite.frameWidth + col) * 4;
                    if (!sprite.pixels[source + 3]) continue;
                    pixels[py * width + px] =
                        (sprite.pixels[source] << 16) | (sprite.pixels[source + 1] << 8) | sprite.pixels[source + 2];
                }
            }
            return;
        }
        // Draw walls after sizing the tile, as in the revision 239 zoom path.
        const rgb = loc.isInteractive !== 0 ? 0xee0000 : 0xeeeeee;
        const left = edges[x], top = edges[size - y - 1];
        const w = edges[x + 1] - left, h = edges[size - y] - top;
        const offset = top * width + left;
        const right = w - 1, bottom = (h - 1) * width;
        const drawWall = direction => {
            const horizontal = direction & 1;
            const stride = horizontal ? 1 : width;
            const start = offset + (direction === 2 ? right : direction === 3 ? bottom : 0);
            const length = horizontal ? w : h;
            for (let i = 0; i < length; i++) pixels[start + i * stride] = rgb;
        };
        if (shape === 0 || shape === 2) drawWall(rotation);
        if (shape === 2) drawWall((rotation + 1) & 3);
        if (shape === 3) pixels[offset + [0, right, bottom + right, bottom][rotation]] = rgb;
        if (shape === 9) {
            const steps = Math.max(w, h) - 1;
            for (let i = 0; i <= steps; i++) {
                const row = Math.round(i * (h - 1) / steps);
                const col = Math.round(i * right / steps);
                pixels[offset + row * width + (rotation & 1 ? col : right - col)] = rgb;
            }
        }
    }
}
