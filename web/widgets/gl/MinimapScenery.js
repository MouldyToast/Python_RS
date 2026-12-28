import { rasterTerrain } from "./MinimapTerrain.js";

// Project the two ends independently. At fractional zoom successive tiles
// differ by a pixel, and the north axis interpolates with a signed shift.
function project(q, start, step) {
    const edge = start + (q >> 2) * step;
    const first = Math.trunc(edge);
    return first + (((Math.trunc(edge + step) - first) * (q & 3)) >> 2);
}

function blit(surface, placement, x, z) {
    const {side, pixels, sx, sz, zoom} = surface;
    const {sprite, u, v, slot} = placement;
    const {width, height, frameWidth: w, frameHeight: h, colors} = sprite;
    const left = project(4 * x + u, sx, zoom);
    const top = project(4 * z + v + h, sz, -zoom);
    const dw = Math.trunc((project(4 * x + u + w, sx, zoom) - left) * width / w);
    const dh = Math.trunc((project(4 * z + v, sz, -zoom) - top) * height / h);
    if (dw <= 0 || dh <= 0) return;
    const dx = Math.trunc(65536 * width / dw), dy = Math.trunc(65536 * height / dh);
    const right = Math.min(side, left + dw), bottom = Math.min(side, top + dh);
    // The second half holds the last opaque sample's tile and slot, for
    // comparing against View B strokes without changing their geometry.
    const order = (z << 16) | (x << 8) | (slot + 1);
    for (let j = Math.max(0, top); j < bottom; j++) {
        const row = (((j - top) * dy) >> 16) - sprite.y;
        if (row < 0 || row >= h) continue;
        for (let i = Math.max(0, left); i < right; i++) {
            const col = (((i - left) * dx) >> 16) - sprite.x;
            if (col < 0 || col >= w) continue;
            const color = colors[row * w + col];
            if (!(color >>> 24)) continue;
            const index = j * side + i;
            pixels[index] = color;
            pixels[index + side * side] = order;
        }
    }
}

// Reindex only when a floor or its placements change. Prefer a loaded
// destination over all six-tile border copies, including after a removal.
function indexRows(maps, sprites) {
    const rows = new Map(), seen = new Set();
    for (const map of maps) {
        const data = map.data;
        for (let i = 0; i < data.length; i += 6) {
            const sprite = sprites[data[i]];
            if (!sprite?.frameWidth || !sprite.frameHeight) continue;
            const x = map.x + data[i + 1], z = map.z + data[i + 2], slot = data[i + 5];
            const inside = m => x >= m.x && z >= m.z && x < m.x + m.size && z < m.z + m.size;
            if (!inside(map) && maps.some(inside)) continue;
            const key = (z * 65536 + x) * 8 + slot;
            if (seen.has(key)) continue;
            seen.add(key);
            if (!rows.has(z)) rows.set(z, []);
            rows.get(z).push({sprite, x, slot,
                u: Math.trunc((4 * data[i + 3] - sprite.frameWidth) / 2),
                v: Math.trunc((4 * data[i + 4] - sprite.frameHeight) / 2)});
        }
    }
    for (const row of rows.values()) row.sort((a, b) => a.x - b.x || a.slot - b.slot);
    return rows;
}

export class MinimapScenery {
    maps = [];
    rows = new Map();

    prepare(maps, sprites, view, mask, zoom) {
        const layout = this.level !== view.level || this.instance !== view.instanceMap ||
            this.maps.length !== maps.length || maps.some(({x, z, size}, i) => {
                const old = this.maps[i];
                return old.x !== x || old.z !== z || old.size !== size;
            });
        const terrainChanged = layout || maps.some((map, i) => map.terrain !== this.maps[i].terrain);
        const changed = layout || this.source !== sprites || maps.some((map, i) => map.data !== this.maps[i].data);
        if (changed || terrainChanged) {
            this.maps = maps.slice();
            this.level = view.level;
            this.instance = view.instanceMap;
        }
        if (changed) {
            if (this.source !== sprites) {
                this.source = sprites;
                this.sprites = sprites?.map(s => s && ({...s,
                    colors: new Uint32Array(s.pixels.buffer, s.pixels.byteOffset, s.frameWidth * s.frameHeight)}));
            }
            this.rows = sprites ? indexRows(maps, this.sprites) : new Map();
        }
        const side = Math.max(mask.width, mask.height) + 16;
        const offset = Math.trunc((side >> 1) * 128 / zoom);
        const fx = Math.floor(view.x * 128) - offset, fz = Math.floor(view.z * 128) - offset;
        const x0 = fx >> 7, z0 = fz >> 7;
        const sx = -Math.trunc((fx & 127) * zoom / 128), sz = side + Math.trunc((fz & 127) * zoom / 128);
        const moved = this.side !== side || this.zoom !== zoom || this.x0 !== x0 || this.z0 !== z0 ||
            this.sx !== sx || this.sz !== sz;
        if (!changed && !terrainChanged && !moved) return false;
        if (this.side !== side) {
            this.pixels = new Uint32Array(side * side * 2);
            this.bytes = new Uint8Array(this.pixels.buffer);
            this.ground = new Uint32Array(side * side);
        }
        Object.assign(this, {side, x0, z0, sx, sz, zoom});
        // Keep terrain independent of sprite ownership. A loc edit restores
        // the cached background before repainting the new transparent frames.
        if (terrainChanged || moved) {
            if (maps.some(map => map.terrain)) rasterTerrain(this, maps);
            else this.ground.fill(0);
        }
        this.pixels.set(this.ground);
        this.pixels.fill(0, side * side);
        // vd visits tiles with a complete far edge in the padded square.
        for (let z = 0; Math.trunc(sz - (z + 1) * zoom) >= 0; z++) {
            const row = this.rows.get(z0 + z);
            if (!row) continue;
            for (const placement of row) {
                const x = placement.x - x0;
                if (x < 0) continue;
                if (Math.trunc(sx + (x + 1) * zoom) > side) break;
                blit(this, placement, x, z);
            }
        }
        return true;
    }
}
