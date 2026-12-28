import { MinimapScenery } from "./MinimapScenery.js";
import { createProgram } from "./gl-utils.js";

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

// Undo division noise in canvasSize / logicalSize at exact half-pixel ties.
function alignPixel(value, scale) {
    return Math.round(value * scale + 1e-9) / scale;
}

const SCENERY_VERTEX = `#version 300 es
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 maskSize;
void main() {
    vec2 xy = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 p = origin + (xy - .5) * maskSize;
    gl_Position = vec4((p - viewport * .5) / (viewport * vec2(.5, -.5)), 0, 1);
}`;

// Inverse sample the composite once per logical mask pixel.
const SCENERY_FRAGMENT = `#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D scenery;
uniform ivec2 rotation16;
uniform vec2 logicalSize;
uniform ivec2 sourceCenter;
uniform bool masked;
ivec2 sampleAt(vec2 m) {
    ivec2 d = ivec2(floor(m * logicalSize)) - (ivec2(logicalSize) >> 1);
    ivec2 p = ivec2(d.x * rotation16.x + d.y * rotation16.y,
                    d.y * rotation16.x - d.x * rotation16.y);
    return (p >> 16) + sourceCenter;
}
bool outside(ivec2 p) {
    return any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, textureSize(scenery, 0)));
}
uniform sampler2D maskTex;
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 maskSize;
out vec4 color;
void main() {
    vec2 m = (vec2(gl_FragCoord.x, viewport.y - gl_FragCoord.y) - origin) / maskSize + .5;
    ivec2 p = sampleAt(m);
    if (outside(p) || (masked && texture(maskTex, m).a > .5)) discard;
    color = texelFetch(scenery, p, 0);
}`;

function locations(gl, program) {
    return Object.fromEntries(["origin", "viewport", "maskSize", "maskTex", "scenery", "logicalSize",
        "rotation16", "sourceCenter", "masked"].map(name => [name, gl.getUniformLocation(program, name)]));
}

export class MinimapRenderer {
    constructor(renderer) {
        this.renderer = renderer;
        this.visibleMaps = [];
        this.dotLength = 0;
        this.dotBuffer = new Float32Array(0);
    }

    begin(mask, angle, zoom) {
        this.mask = mask;
        this.visibleMaps.length = 0;
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.markerX = mask.x + (mask.width >> 1);
        this.markerY = mask.y + (mask.height >> 1);
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        // Landmarks also need the scenery rotation on floors with no scenery.
        const yaw = (Math.round(angle * 8192 / Math.PI) & 16383) * Math.PI / 8192;
        this.cos16 = Math.trunc(Math.cos(yaw) * 65536);
        this.sin16 = Math.trunc(Math.sin(yaw) * 65536);
        // A stable bound avoids changing the set of indexed floors on yaw alone.
        this.extent = (Math.max(mask.width, mask.height) + 16) / (8 * zoom) + 1;
        this.dotLength = 0;
        this.zoom = zoom;
        this.renderer.setMask(mask);
    }

    relativeToScreen(relX, relY) {
        const {centerX, centerY, cos, sin, zoom} = this;
        return {
            x: centerX + (relX * cos - relY * sin) * zoom,
            y: centerY + (relX * sin + relY * cos) * zoom,
        };
    }

    visible(dx, dy, size) {
        const half = size / 2;
        return Math.abs(dx + half) <= this.extent + half && Math.abs(dy + half) <= this.extent + half;
    }

    queueLayer(floor, map) {
        const {x, z, size = 64} = map;
        this.visibleMaps.push({terrain: floor.terrain, data: floor.layer.sprites, walls: floor.layer.walls, x, z, size});
    }

    flushLayers(view, sprites) {
        if (!this.visibleMaps.some(map => map.terrain || map.walls?.length || (sprites && map.data.length))) return;
        const {gl} = this.renderer;
        const surface = this.surface ??= new MinimapScenery();
        const changed = surface.prepare(this.visibleMaps, sprites, view, this.mask, this.zoom * 4);
        gl.activeTexture(gl.TEXTURE2);
        if (!this.sceneryTexture || this.textureSide !== surface.side) {
            if (this.sceneryTexture) gl.deleteTexture(this.sceneryTexture);
            this.textureSide = surface.side;
            this.sceneryTexture = gl.createTexture();
            gl.bindTexture(gl.TEXTURE_2D, this.sceneryTexture);
            gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, surface.side, surface.side);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        } else gl.bindTexture(gl.TEXTURE_2D, this.sceneryTexture);
        if (changed) gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, surface.side, surface.side,
            gl.RGBA, gl.UNSIGNED_BYTE, surface.bytes);
        this.drawRaster(this.centerX, this.centerY, this.mask.width, this.mask.height,
            surface.side >> 1, surface.side >> 1, this.cos16, this.sin16, true);
    }

    // Both yl.hf (map) and yl.im (edge arrow) sample integer source pixels.
    // The caller has bound the source on unit 2. Keep the HUD mask on unit 1.
    drawRaster(x, y, width, height, sourceX, sourceY, cos16, sin16, masked) {
        const {gl, scaleX, scaleY} = this.renderer;
        if (!this.sceneryProgram) {
            this.sceneryProgram = createProgram(gl, SCENERY_VERTEX, SCENERY_FRAGMENT);
            this.sceneryLocations = locations(gl, this.sceneryProgram);
        }
        const loc = this.sceneryLocations;
        gl.activeTexture(gl.TEXTURE0);
        gl.useProgram(this.sceneryProgram);
        try {
            gl.uniform1i(loc.maskTex, 1);
            gl.uniform1i(loc.masked, Number(masked));
            gl.uniform2f(loc.maskSize, width * scaleX, height * scaleY);
            gl.uniform2f(loc.origin, x * scaleX, y * scaleY);
            gl.uniform2f(loc.viewport, gl.canvas.width, gl.canvas.height);
            gl.uniform1i(loc.scenery, 2);
            gl.uniform2f(loc.logicalSize, width, height);
            gl.uniform2i(loc.sourceCenter, sourceX, sourceY);
            gl.uniform2i(loc.rotation16, cos16, sin16);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        } finally {
            gl.useProgram(this.renderer.program);
            gl.activeTexture(gl.TEXTURE2);
            gl.bindTexture(gl.TEXTURE_2D, null);
            gl.activeTexture(gl.TEXTURE0);
        }
    }

    clearScenery() {
        const {gl} = this.renderer;
        if (this.sceneryTexture) gl.deleteTexture(this.sceneryTexture);
        if (this.sceneryProgram) gl.deleteProgram(this.sceneryProgram);
        this.sceneryTexture = this.sceneryProgram = this.sceneryLocations = this.surface = undefined;
        this.visibleMaps.length = 0;
    }

    // Rev 239 pc, tr, mb, ib and jl truncate each delta before rotating.
    // Keep the continuous camera and the click projection out of this path.
    projectMarker(x, z, view, limit = 80 * 80) {
        const dx = Math.trunc((Math.floor(x * 128) - Math.floor(view.x * 128)) * this.zoom / 32);
        const dz = Math.trunc((Math.floor(z * 128) - Math.floor(view.z * 128)) * this.zoom / 32);
        const distanceSquared = dx * dx + dz * dz;
        if (distanceSquared > limit) return;
        return {east: (dz * this.sin16 + dx * this.cos16) >> 16,
            north: (dz * this.cos16 - dx * this.sin16) >> 16, distanceSquared};
    }

    markerOrigin(sprite, point) {
        // qr centres the full canvas. Beyond 50 px the masked blit starts
        // at the trimmed frame itself, without the normal trim offsets.
        const {scaleX = 1, scaleY = 1} = this.renderer;
        const x = this.markerX + point.east - (sprite.width >> 1);
        const y = this.markerY - point.north - (sprite.height >> 1);
        return {
            x: alignPixel(x - (point.distanceSquared > 2500 ? sprite.trimX ?? 0 : 0), scaleX),
            y: alignPixel(y - (point.distanceSquared > 2500 ? sprite.trimY ?? 0 : 0), scaleY),
        };
    }

    queueDot(sprite, point) {
        if (!sprite) return;
        if (this.dotLength && this.dotTexture !== sprite.texture) this.flushDots();
        this.dotTexture = sprite.texture;
        const {x, y} = this.markerOrigin(sprite, point);
        const right = x + sprite.width, bottom = y + sprite.height;
        const {u0 = 0, u1 = 1} = sprite;
        if (this.dotLength + 24 > this.dotBuffer.length) {
            const next = new Float32Array(Math.max(24 * 16, this.dotBuffer.length * 2));
            next.set(this.dotBuffer);
            this.dotBuffer = next;
        }
        this.dotBuffer.set([
            x, y, u0, 0, right, y, u1, 0, right, bottom, u1, 1,
            x, y, u0, 0, right, bottom, u1, 1, x, bottom, u0, 1,
        ], this.dotLength);
        this.dotLength += 24;
    }

    flushDots() {
        if (!this.dotLength) return;
        this.renderer.drawTextureBatch(this.dotTexture, this.dotBuffer.subarray(0, this.dotLength));
        this.dotLength = 0;
    }

    drawMarker(sprite, point) {
        if (!point || !sprite) return;
        const {x, y} = this.markerOrigin(sprite, point);
        this.renderer.drawQuad(sprite.texture, x, y, sprite.width, sprite.height, 0xffffff, 1, 0);
    }

    drawLandmark(sprite, tileX, tileZ, view) {
        this.drawMarker(sprite, this.projectMarker(tileX + 0.5, tileZ + 0.5, view));
    }

    drawLocalPlayer() {
        const {scaleX = 1, scaleY = 1} = this.renderer;
        this.renderer.drawQuad(null, alignPixel(this.markerX - 1, scaleX), alignPixel(this.markerY - 1, scaleY), 3, 3);
    }

    drawEdgeArrow(sprite, point) {
        if (!sprite) return;
        const {gl, scaleX, scaleY} = this.renderer;
        const angle = Math.atan2(point.east, point.north);
        const sin = Math.sin(angle), cos = Math.cos(angle);
        const radius = (this.mask.width >> 1) - 25;
        const left = this.markerX + Math.trunc(sin * radius) - 10;
        const top = this.markerY - Math.trunc(cos * radius) - 20;
        // class651.method15179 adjusts the pivot on odd logical render targets.
        const adjust = angle < Math.PI / 2;
        const px = 15 + (adjust ? Math.round(gl.canvas.width / scaleX) & 1 : 0);
        const py = 15 + (adjust ? Math.round(gl.canvas.height / scaleY) & 1 : 0);
        gl.activeTexture(gl.TEXTURE2);
        gl.bindTexture(gl.TEXTURE_2D, sprite.texture);
        this.drawRaster(alignPixel(left, scaleX) + 10, alignPixel(top, scaleY) + 10,
            20, 20, px, py, Math.trunc(cos * 65536), Math.trunc(sin * 65536), false);
    }
}
