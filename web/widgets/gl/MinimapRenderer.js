// TSPS mask-clipped rotation, expressed with the widget renderer's quad transform.
import {createMinimapGeometry} from "../../game/scene/minimapProjection.js";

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
        this.geometry = this.clickGeometry = undefined;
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

    draw(widget, x, y, view, zoom, manager, client) {
        const sprite = this.textures.getWidgetSpriteMaskById(widget.spriteId);
        if (!sprite || !view) return;
        const mask = {...sprite, x: x + Math.round((widget.width - sprite.width) / 2),
            y: y + Math.round((widget.height - sprite.height) / 2)};
        const {renderer} = this;
        renderer.setMask(mask);
        renderer.drawQuad(null, mask.x, mask.y, mask.width, mask.height, 0);
        if (widget.contentType === 1339) {
            // Revision 243 compass sprite, centred at its native dimensions.
            const compassId = manager.compassSpriteId >= 0 ? manager.compassSpriteId :
                this.textures.cache.sprites.getArchiveId("compass");
            const compass = manager.isMinimapCompassVisible() && this.textures.getWidgetSpriteById(compassId);
            if (compass) {
                renderer.drawQuad(compass.texture, mask.x + (mask.width - compass.width) / 2,
                    mask.y + (mask.height - compass.height) / 2, compass.width, compass.height, 0xffffff, 1, view.angle);
            }
        } else if (manager.isMinimapMapVisible()) {
            this.drawMap(mask, view, zoom, client);
            const alternateMask = widget.spriteId2 >= 0 && widget.spriteId2 !== widget.spriteId
                ? this.textures.getWidgetSpriteMaskById(widget.spriteId2) : sprite;
            if (manager.isMinimapClickable() && alternateMask) {
                this.clickGeometry = alternateMask === sprite ? this.geometry : createMinimapGeometry({
                    ...alternateMask, x: x + Math.round((widget.width - alternateMask.width) / 2),
                    y: y + Math.round((widget.height - alternateMask.height) / 2),
                }, view.x, view.z, view.angle, zoom);
            }
        }
        renderer.setMask();
    }

    drawMap(mask, view, zoom, client) {
        const {x, z, level, angle, maps} = view;
        const geometry = this.geometry = createMinimapGeometry(mask, x, z, angle, zoom);
        const visible = new Set();
        for (const map of maps) {
            const blob = map.minimapBlobs[level];
            if (!blob) continue;
            visible.add(blob);
            const texture = this.textureFor(blob);
            if (!texture) continue;
            const tileSpan = map.size ?? 64;
            const size = tileSpan * 4 * zoom;
            const center = geometry.project((map.x + tileSpan / 2 - x) * 4, (z - map.z - tileSpan / 2) * 4);
            this.renderer.drawQuad(texture, center.x - size / 2, center.y - size / 2, size, size, 0xffffff, 1, angle);
        }
        for (const [blob, entry] of this.tiles) {
            if (visible.has(blob)) continue;
            if (entry.texture) this.renderer.gl.deleteTexture(entry.texture);
            this.tiles.delete(blob);
        }
        const drawOverlay = (sprite, worldX, worldY) => {
            if (!sprite) return;
            const center = geometry.project((worldX - x) * 4, (z - worldY) * 4);
            this.renderer.drawQuad(sprite.texture, Math.round(center.x - sprite.width / 2),
                Math.round(center.y - sprite.height / 2), sprite.width, sprite.height);
        };
        for (const map of maps) {
            for (const icon of map.minimapIcons?.[level] ?? []) {
                drawOverlay(this.textures.getWidgetSpriteById(icon.spriteId),
                    map.x + icon.localX + 0.5, map.z + icon.localY + 0.5);
            }
        }
        for (const dot of view.dots) {
            drawOverlay(this.textures.getSpriteGroupFrame("mapdots", dot.frame), dot.x, dot.z);
        }
        this.renderer.drawQuad(null, Math.floor(geometry.centerX) - 1, Math.floor(geometry.centerY) - 1, 3, 3);
        const destination = client.clientState.destination;
        if (!destination || (destination.level ?? level) !== level) return;
        if (Math.round(x) === destination.x && Math.round(z) === destination.y) {
            client.clientState.destination = undefined;
        } else {
            drawOverlay(this.textures.getSpriteGroupFrame("mapmarker", 0), destination.x, destination.y);
        }
    }
}
