// Mask-clipped minimap rendering through the widget WebGL renderer.
export function getMinimapMaps(squares, x, y, instanceMap) {
    if (instanceMap) return [instanceMap];
    const maps = [];
    const mapX = Math.floor(x / 64), mapY = Math.floor(y / 64);
    for (let mx = mapX - 1; mx <= mapX + 1; mx++) {
        for (let my = mapY - 1; my <= mapY + 1; my++) {
            const map = squares.get(`${mx},${my}`);
            if (map) maps.push(map);
        }
    }
    return maps;
}

export class MinimapRenderer {
    constructor(renderer) {
        this.renderer = renderer;
        this.terrainMips = new WeakSet();
        this.dotInstances = [];
        this.dotBuffer = new Float32Array(0);
    }

    begin(mask, angle, zoom) {
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        this.angle = angle;
        this.dotInstances.length = 0;
        this.zoom = zoom;
        // The half diagonal bounds the mask at every angle. Keep prefetching
        // adjacent maps but skip GPU work until they can enter the mask.
        this.radius = Math.hypot(mask.width, mask.height) / (8 * zoom);
        this.renderer.setMask(mask);
    }

    relativeToScreen(relX, relY) {
        const {centerX, centerY, cos, sin, zoom} = this;
        return {
            x: centerX + (relX * cos - relY * sin) * zoom,
            y: centerY + (relX * sin + relY * cos) * zoom,
        };
    }

    drawTerrain(client, textures, view) {
        const {gl} = this.renderer;
        if (!view.maps.length) return;
        const filter = this.zoom < 1;
        if (filter) {
            if (!this.terrainSampler) {
                const sampler = this.terrainSampler = gl.createSampler();
                gl.samplerParameteri(sampler, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
                gl.samplerParameteri(sampler, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
                gl.samplerParameteri(sampler, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
                gl.samplerParameteri(sampler, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            }
            gl.bindSampler(0, this.terrainSampler);
        }
        try {
            for (const map of view.maps) {
                const url = client.getMinimapImageUrl(map.x >> 6, map.z >> 6, view.level);
                if (!url) continue;
                const texture = textures.getTextureFromUrl(url);
                if (!texture) continue;
                const size = map.size ?? 64;
                const dx = Math.max(map.x - view.x, view.x - map.x - size, 0);
                const dz = Math.max(map.z - view.z, view.z - map.z - size, 0);
                if (dx * dx + dz * dz > this.radius * this.radius) continue;

                // The maximum reduction is 4 to 2 pixels per tile. One level
                // on the resident texture covers the full wheel range.
                if (filter && !this.terrainMips.has(texture)) {
                    gl.bindTexture(gl.TEXTURE_2D, texture);
                    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, 1);
                    gl.generateMipmap(gl.TEXTURE_2D);
                    this.terrainMips.add(texture);
                }
                this.drawTile(texture, (map.x - view.x) * 4, (view.z - map.z - size) * 4, size * 4);
            }
        } finally {
            // Icons, dots and subsequent widgets retain their original sampling.
            if (filter) gl.bindSampler(0, null);
        }
    }

    drawTile(texture, relX, relY, size) {
        const half = size / 2;
        const center = this.relativeToScreen(relX + half, relY + half);
        const scaled = size * this.zoom;
        this.renderer.drawQuad(texture, center.x - scaled / 2, center.y - scaled / 2,
            scaled, scaled, 0xffffff, 1, this.angle);
    }

    queueDot(tex, relX, relY, scale = 1) {
        if (tex) this.dotInstances.push({tex, relX, relY, scale});
    }

    flushDots() {
        const byTexture = new Map();
        for (const dot of this.dotInstances) {
            const texture = dot.tex.texture;
            let group = byTexture.get(texture);
            if (!group) byTexture.set(texture, group = []);
            group.push(dot);
        }
        for (const [texture, dots] of byTexture) {
            const count = dots.length * 24;
            if (count > this.dotBuffer.length) {
                this.dotBuffer = new Float32Array(Math.max(count, this.dotBuffer.length * 2));
            }
            let offset = 0;
            for (const {tex, relX, relY, scale} of dots) {
                const {x, y} = this.relativeToScreen(relX, relY);
                const halfW = tex.width * scale / 2, halfH = tex.height * scale / 2;
                const x0 = x - halfW, y0 = y - halfH, x1 = x + halfW, y1 = y + halfH;
                const verts = this.dotBuffer;
                verts[offset++] = x0; verts[offset++] = y0; verts[offset++] = 0; verts[offset++] = 0;
                verts[offset++] = x1; verts[offset++] = y0; verts[offset++] = 1; verts[offset++] = 0;
                verts[offset++] = x1; verts[offset++] = y1; verts[offset++] = 1; verts[offset++] = 1;
                verts[offset++] = x0; verts[offset++] = y0; verts[offset++] = 0; verts[offset++] = 0;
                verts[offset++] = x1; verts[offset++] = y1; verts[offset++] = 1; verts[offset++] = 1;
                verts[offset++] = x0; verts[offset++] = y1; verts[offset++] = 0; verts[offset++] = 1;
            }
            this.renderer.drawTextureBatch(texture, this.dotBuffer.subarray(0, count));
        }
        this.dotInstances.length = 0;
    }

    drawOverlay(sprite, screenX, screenY, width, height, angle = 0, pivotX, pivotY) {
        if (!sprite) return;
        width ??= sprite.width;
        height ??= sprite.height;
        const halfW = width / 2, halfH = height / 2;
        const dx = halfW - (pivotX ?? halfW), dy = halfH - (pivotY ?? halfH);
        const cos = Math.cos(angle), sin = Math.sin(angle);
        this.renderer.drawQuad(sprite.texture, screenX + cos * dx - sin * dy - halfW,
            screenY + sin * dx + cos * dy - halfH, width, height, 0xffffff, 1, angle);
    }
}
