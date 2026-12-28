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
ivec2 sampleAt(vec2 m) {
    ivec2 d = ivec2(floor(m * logicalSize)) - (ivec2(logicalSize) >> 1);
    int side = textureSize(scenery, 0).x;
    ivec2 p = ivec2(d.x * rotation16.x + d.y * rotation16.y,
                    d.y * rotation16.x - d.x * rotation16.y);
    return (p >> 16) + (side >> 1);
}
bool outside(ivec2 p) {
    return any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, ivec2(textureSize(scenery, 0).x)));
}
uniform sampler2D maskTex;
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 maskSize;
out vec4 color;
void main() {
    vec2 m = (vec2(gl_FragCoord.x, viewport.y - gl_FragCoord.y) - origin) / maskSize + .5;
    ivec2 p = sampleAt(m);
    if (outside(p) || texture(maskTex, m).a > .5) discard;
    color = texelFetch(scenery, p, 0);
}`;

function locations(gl, program) {
    return Object.fromEntries(["origin", "viewport", "maskSize", "maskTex", "scenery", "logicalSize",
        "rotation16"].map(name => [name, gl.getUniformLocation(program, name)]));
}

export class MinimapRenderer {
    constructor(renderer) {
        this.renderer = renderer;
        this.visibleMaps = [];
        this.dotInstances = [];
        this.dotBuffer = new Float32Array(0);
    }

    begin(mask, angle, zoom) {
        this.mask = mask;
        this.visibleMaps.length = 0;
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        // Landmarks also need the scenery rotation on floors with no scenery.
        const yaw = (Math.round(angle * 8192 / Math.PI) & 16383) * Math.PI / 8192;
        this.cos16 = Math.trunc(Math.cos(yaw) * 65536);
        this.sin16 = Math.trunc(Math.sin(yaw) * 65536);
        // A stable bound avoids changing the set of indexed floors on yaw alone.
        this.extent = (Math.max(mask.width, mask.height) + 16) / (8 * zoom) + 1;
        this.dotInstances.length = 0;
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

    setSurfaceUniforms(loc) {
        const {gl, scaleX, scaleY} = this.renderer;
        gl.uniform1i(loc.maskTex, 1);
        gl.uniform2f(loc.maskSize, this.mask.width * scaleX, this.mask.height * scaleY);
        gl.uniform2f(loc.origin, this.centerX * scaleX, this.centerY * scaleY);
        gl.uniform2f(loc.viewport, gl.canvas.width, gl.canvas.height);
        gl.uniform1i(loc.scenery, 2);
        gl.uniform2f(loc.logicalSize, this.mask.width, this.mask.height);
        gl.uniform2i(loc.rotation16, this.cos16, this.sin16);
    }

    flushLayers(view, sprites) {
        if (!this.visibleMaps.some(map => map.terrain || map.walls?.length || (sprites && map.data.length))) return;
        const {gl} = this.renderer;
        const surface = this.surface ??= new MinimapScenery();
        const changed = surface.prepare(this.visibleMaps, sprites, view, this.mask, this.zoom * 4);
        if (!this.sceneryProgram) {
            this.sceneryProgram = createProgram(gl, SCENERY_VERTEX, SCENERY_FRAGMENT);
            this.sceneryLocations = locations(gl, this.sceneryProgram);
        }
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
        gl.activeTexture(gl.TEXTURE0);
        gl.useProgram(this.sceneryProgram);
        try {
            this.setSurfaceUniforms(this.sceneryLocations);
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

    drawLandmark(sprite, tileX, tileZ, view) {
        // Rev 239 ib: truncate the zoomed fine-unit deltas before rotation.
        const dx = Math.trunc((tileX * 128 + 64 - Math.floor(view.x * 128)) * this.zoom / 32);
        const dz = Math.trunc((tileZ * 128 + 64 - Math.floor(view.z * 128)) * this.zoom / 32);
        if (dx * dx + dz * dz > 6400) return;

        // qr: signed shifts round negative results down. Centre the full sprite
        // using integer halves, then align its origin to the framebuffer.
        const {mask, cos16, sin16, renderer} = this;
        const x = mask.x + (mask.width >> 1) + ((dz * sin16 + dx * cos16) >> 16) - (sprite.width >> 1);
        const y = mask.y + (mask.height >> 1) - ((dz * cos16 - dx * sin16) >> 16) - (sprite.height >> 1);
        const {scaleX = 1, scaleY = 1} = renderer;
        renderer.drawQuad(sprite.texture, alignPixel(x, scaleX), alignPixel(y, scaleY),
            sprite.width, sprite.height, 0xffffff, 1, 0);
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
