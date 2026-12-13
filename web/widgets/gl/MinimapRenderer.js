// Mask-clipped minimap rendering through the widget WebGL renderer.
export function getMinimapMaps(squares, x, y, instanceMap) {
    if (instanceMap) return [instanceMap];
    const maps = [];
    const mapX = Math.floor(x / 64), mapY = Math.floor(y / 64);
    for (let mx = mapX - 1; mx <= mapX + 1; mx++) {
        for (let my = mapY - 1; my <= mapY + 1; my++) {
            const map = squares.get(`${mx},${my}`);
            if (map?.minimapBlobs) maps.push(map);
        }
    }
    return maps;
}

export class MinimapRenderer {
    constructor(renderer, textures, requestRender) {
        this.renderer = renderer;
        this.textures = textures;
        this.requestRender = requestRender;
        this.tiles = new Map();
        this.dotInstances = [];
        this.dotBuffer = new Float32Array(0);
    }

    reset() {
        for (const {texture} of this.tiles.values()) {
            if (texture) this.renderer.gl.deleteTexture(texture);
        }
        this.tiles.clear();
        this.clickGeometry = undefined;
    }

    textureFor(blob) {
        let entry = this.tiles.get(blob);
        if (!entry) {
            entry = {};
            this.tiles.set(blob, entry);
            createImageBitmap(blob).then(image => {
                try {
                    if (this.tiles.get(blob) !== entry) return;
                    entry.texture = this.renderer.texture(image);
                    this.requestRender();
                } finally {
                    image.close();
                }
            }).catch(error => console.warn("Could not load minimap image", error));
        }
        return entry.texture;
    }

    begin(mask, angle, zoom) {
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        this.angle = angle;
        this.dotInstances.length = 0;
        this.zoom = zoom;
        this.renderer.setMask(mask);
        this.renderer.drawQuad(null, mask.x, mask.y, mask.width, mask.height, 0);
    }

    relativeToScreen(relX, relY) {
        const {centerX, centerY, cos, sin, zoom} = this;
        return {
            x: centerX + (relX * cos - relY * sin) * zoom,
            y: centerY + (relX * sin + relY * cos) * zoom,
        };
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

    retainTiles(visible) {
        for (const [blob, entry] of this.tiles) {
            if (visible.has(blob)) continue;
            if (entry.texture) this.renderer.gl.deleteTexture(entry.texture);
            this.tiles.delete(blob);
        }
    }
}
