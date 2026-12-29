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
    const {sprite, u, v} = placement;
    const {width, height, frameWidth: w, frameHeight: h, colors} = sprite;
    const left = project(4 * x + u, sx, zoom);
    const top = project(4 * z + v + h, sz, -zoom);
    const dw = Math.trunc((project(4 * x + u + w, sx, zoom) - left) * width / w);
    const dh = Math.trunc((project(4 * z + v, sz, -zoom) - top) * height / h);
    if (dw <= 0 || dh <= 0) return;
    const dx = Math.trunc(65536 * width / dw), dy = Math.trunc(65536 * height / dh);
    const right = Math.min(side, left + dw), bottom = Math.min(side, top + dh);
    for (let j = Math.max(0, top); j < bottom; j++) {
        const row = (((j - top) * dy) >> 16) - sprite.y;
        if (row < 0 || row >= h) continue;
        for (let i = Math.max(0, left); i < right; i++) {
            const col = (((i - left) * dx) >> 16) - sprite.x;
            if (col < 0 || col >= w) continue;
            const color = colors[row * w + col];
            if (!(color >>> 24)) continue;
            pixels[j * side + i] = color;
        }
    }
}

// Rev 239 fv.yp chooses the major axis after normalising the direction.
// Fractional zoom can give a tile unequal dimensions. Round the 16.16
// increment once, then sample both endpoints with the half-pixel bias.
function diagonal({pixels, side}, x, y, endX, endY, color) {
    let dx = endX - x, dy = endY - y;
    if (dx + dy < 0) {
        x = endX;
        y = endY;
        dx = -dx;
        dy = -dy;
    }
    if (dx > dy) {
        const step = Math.round((dy << 16) / dx);
        let fy = (y << 16) + 32768;
        for (let i = 0; i <= dx; i++, x++, fy += step) {
            const row = fy >> 16;
            if (x >= 0 && row < side) pixels[row * side + x] = color;
        }
    } else {
        const step = Math.round((dx << 16) / dy);
        let fx = (x << 16) + 32768;
        for (let i = 0; i <= dy && y < side; i++, y++, fx += step) {
            const col = fx >> 16;
            if (col >= 0) pixels[y * side + col] = color;
        }
    }
}

// vd already checked the north and east edges. Clip west and south only
// after computing the stroke from the complete projected tile.
function wall(surface, placement, x, z) {
    const {pixels, side, sx, sz, zoom} = surface;
    const {shape, direction, color} = placement;
    const l = Math.trunc(sx + x * zoom), r = Math.trunc(sx + (x + 1) * zoom);
    const t = Math.trunc(sz - (z + 1) * zoom), b = Math.trunc(sz - z * zoom);
    if (shape === 9) {
        diagonal(surface, l, direction & 1 ? t : b - 1, r - 1, direction & 1 ? b - 1 : t, color);
    } else if (shape === 3) {
        const width = Math.max(1, (r - l) >> 2), height = Math.max(1, (b - t) >> 2);
        const left = direction === 0 || direction === 3 ? l : r - width;
        const top = direction < 2 ? t : b - height;
        for (let y = top; y < top + height && y < side; y++) {
            for (let i = Math.max(0, left); i < left + width; i++) pixels[y * side + i] = color;
        }
    } else {
        // Shape 2 adds the next clockwise edge of the same tile.
        const count = shape === 2 ? 2 : 1;
        for (let i = 0; i < count; i++) {
            const edge = (direction + i) & 3;
            if (edge & 1) {
                const y = edge === 1 ? t : b - 1;
                if (y >= side) continue;
                for (let col = Math.max(0, l); col < r; col++) pixels[y * side + col] = color;
            } else {
                const col = edge === 0 ? l : r - 1;
                if (col < 0) continue;
                for (let y = t; y < b && y < side; y++) pixels[y * side + col] = color;
            }
        }
    }
}

// Reindex only when a floor or its placements change. Prefer a loaded
// destination over all six-tile border copies, including after a removal.
function indexRows(maps, sprites) {
    const rows = new Map(), seen = new Set();
    for (const map of maps) {
        const {walls, data} = map;
        for (let i = 0; i < (walls?.length ?? 0); i += 4) {
            const x = map.x + walls[i], z = map.z + walls[i + 1];
            const shape = walls[i + 2], flags = walls[i + 3];
            const slot = (flags & 16 ? -3 : flags & 8 ? 3 : 0) + (shape === 9 ? 1 : 0);
            if (!rows.has(z)) rows.set(z, []);
            rows.get(z).push({x, slot, shape, direction: flags & 3, color: flags & 4 ? 0xff0000ee : 0xffeeeeee});
        }
        if (!sprites) continue;
        for (let i = 0; i < data.length; i += 6) {
            const sprite = sprites[data[i]];
            if (!sprite?.frameWidth || !sprite.frameHeight) continue;
            const x = map.x + data[i + 1], z = map.z + data[i + 2], slot = data[i + 5];
            const inside = m => x >= m.x && z >= m.z && x < m.x + m.size && z < m.z + m.size;
            if (!inside(map) && maps.some(inside)) continue;
            const key = (z * 65536 + x) * 9 + slot;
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
        const changed = layout || this.source !== sprites || maps.some((map, i) =>
            map.data !== this.maps[i].data || map.walls !== this.maps[i].walls);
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
            this.rows = indexRows(maps, this.sprites);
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
            this.pixels = new Uint32Array(side * side);
            this.bytes = new Uint8Array(this.pixels.buffer);
            this.ground = new Uint32Array(side * side);
        }
        Object.assign(this, {side, x0, z0, sx, sz, zoom});
        // A door or sprite edit only needs to repaint placements over cached ground.
        if (terrainChanged || moved) {
            if (maps.some(map => map.terrain)) rasterTerrain(this, maps);
            else this.ground.fill(0);
        }
        this.pixels.set(this.ground);
        // vd visits tiles with a complete far edge in the padded square.
        for (let z = 0; Math.trunc(sz - (z + 1) * zoom) >= 0; z++) {
            const row = this.rows.get(z0 + z);
            if (!row) continue;
            for (const placement of row) {
                const x = placement.x - x0;
                if (x < 0) continue;
                if (Math.trunc(sx + (x + 1) * zoom) > side) break;
                if (placement.sprite) blit(this, placement, x, z);
                else wall(this, placement, x, z);
            }
        }
        return true;
    }
}
