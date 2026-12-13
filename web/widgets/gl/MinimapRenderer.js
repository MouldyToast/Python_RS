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

    drawOverlay(sprite, screenX, screenY, anchorX, anchorY) {
        if (!sprite) return;
        this.renderer.drawQuad(sprite.texture, screenX - (anchorX ?? sprite.width / 2),
            screenY - (anchorY ?? sprite.height / 2), sprite.width, sprite.height);
    }

    retainTiles(visible) {
        for (const [blob, entry] of this.tiles) {
            if (visible.has(blob)) continue;
            if (entry.texture) this.renderer.gl.deleteTexture(entry.texture);
            this.tiles.delete(blob);
        }
    }
}
