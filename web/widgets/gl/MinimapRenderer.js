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

// Inverse sample once per logical mask pixel. Identical integer coordinates
// select both the visible colour and the owner used by the wall pass.
const SAMPLE = `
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
}`;

const SCENERY_VERTEX = `#version 300 es
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 maskSize;
void main() {
    vec2 xy = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 p = origin + (xy - .5) * maskSize;
    gl_Position = vec4((p - viewport * .5) / (viewport * vec2(.5, -.5)), 0, 1);
}`;

const SCENERY_FRAGMENT = `#version 300 es
precision highp float;
${SAMPLE}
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

function locations(gl, program, extra = []) {
    return Object.fromEntries(["origin", "viewport", "maskSize", "maskTex", "scenery", "logicalSize",
        "rotation16", ...extra].map(name => [name, gl.getUniformLocation(program, name)]));
}

// First wall prototype, View B. Work in framebuffer pixels relative to the
// mask centre so width and coverage do not depend on zoom or HUD position.
const WALL_VERTEX = `#version 300 es
precision highp float;
layout(location=0) in vec4 stroke;
uniform vec2 displacement;
uniform vec2 rot;
uniform float scale;
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 aspect;
uniform vec2 tileBase;
out vec2 tile;
flat out float slot;
flat out vec4 line;
flat out vec2 tangent;
flat out vec3 rgb;
void main() {
    int kind = int(stroke.z) & 15;
    vec2 p = (stroke.xy + displacement) * scale;
    vec2 u = vec2(1, 0);
    float len = scale;
    bool dotOnly = kind >= 6;
    if (kind < 4) {
        u = (kind & 1) == 0 ? vec2(0, 1) : vec2(1, 0);
        p += (1. - u) * (kind >= 2 ? scale - .5 : .5);
    } else if (kind < 6) {
        if (kind == 4) p.x += scale;
        u = normalize(vec2(kind == 4 ? -1. : 1., 1));
        len = scale * sqrt(2.);
    } else {
        p += vec2(kind == 7 || kind == 8 ? scale - .5 : .5, kind >= 8 ? scale - .5 : .5);
    }
    int vertex = gl_VertexID % 6;
    float x = vertex == 1 || vertex >= 4 ? 1. : 0.;
    float y = vertex == 2 || vertex == 3 || vertex == 5 ? 1. : 0.;
    float left = float(int(stroke.w) & 3) * .25;
    float right = float((int(stroke.w) >> 2) + 1) * .25;
    if (stroke.w >= 16.) {
        left = 0.;
        right = stroke.w - 14.;
    }
    float along = dotOnly ? x * 2. - 1. : mix(left, right, x) * len;
    // Interpolate the owning tile along a merged run only.
    tile = tileBase + stroke.xy + .5;
    if (stroke.w >= 16.) tile += u * (mix(.001, right - .001, x) - .5);
    slot = (stroke.z >= 32. ? 3. : 0.) + (kind == 4 || kind == 5 ? 1. : 0.);
    vec2 normal = vec2(-u.y, u.x);
    mat2 rotation = mat2(rot.x, rot.y, -rot.y, rot.x);
    line = vec4(rotation * normal, dot(p, normal), dot(p, u));
    tangent = dotOnly ? rotation * u : vec2(0);
    p += u * along + normal * (y * 2. - 1.) * 1.08;
    vec2 screen = rotation * p;
    gl_Position = vec4((screen * aspect + origin - viewport * .5) / (viewport * vec2(.5, -.5)), 0, 1);
    rgb = vec3(238. / 255.) * ((int(stroke.z) & 16) != 0 ? vec3(1, 0, 0) : vec3(1));
}`;

const WALL_FRAGMENT = `#version 300 es
precision highp float;
${SAMPLE}
uniform bool checkOwner;
in vec2 tile;
flat in float slot;
flat in vec4 line;
flat in vec2 tangent;
flat in vec3 rgb;
uniform sampler2D maskTex;
uniform vec2 origin;
uniform vec2 viewport;
uniform vec2 aspect;
uniform vec2 maskSize;
out vec4 color;
void main() {
    vec2 q = vec2(gl_FragCoord.x, viewport.y - gl_FragCoord.y) - origin;
    vec2 m = q / maskSize + .5;
    if (any(lessThan(m, vec2(0.))) || any(greaterThanEqual(m, vec2(1.))) ||
        texture(maskTex, m).a > .5) discard;
    if (checkOwner) {
        ivec2 p = sampleAt(m);
        if (!outside(p)) {
            p.y += textureSize(scenery, 0).x;
            ivec3 owner = ivec3(texelFetch(scenery, p, 0).rgb * 255. + .5);
            int stroke = int(floor(-tile.y)) * 65536 + int(floor(tile.x)) * 256 + int(slot) + 1;
            if (owner.x > 0 && owner.z * 65536 + owner.y * 256 + owner.x > stroke) discard;
        }
    }
    q /= aspect;
    vec2 dist = vec2(dot(q, line.xy) - line.z, dot(q, tangent) - line.w * dot(tangent, tangent));
    color = vec4(rgb, max(0., 1. - abs(dist.x)) * max(0., 1. - abs(dist.y)));
}`;

function uploadWalls(gl, walls) {
    const vao = gl.createVertexArray(), buffer = gl.createBuffer();
    const records = new Uint32Array(walls.buffer, walls.byteOffset, walls.length / 4);
    const vertices = new Uint32Array(records.length * 6);
    for (let i = 0; i < records.length; i++) vertices.fill(records[i], i * 6, i * 6 + 6);
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 4, gl.UNSIGNED_BYTE, false, 4, 0);
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ARRAY_BUFFER, null);
    return {vao, buffer, count: vertices.length};
}

export class MinimapRenderer {
    constructor(renderer) {
        this.renderer = renderer;
        this.wallBatches = new Map();
        this.visibleWalls = [];
        this.visibleMaps = [];
        this.dotInstances = [];
        this.dotBuffer = new Float32Array(0);
    }

    begin(mask, angle, zoom) {
        this.mask = mask;
        this.visibleWalls.length = this.visibleMaps.length = 0;
        this.hasScenery = false;
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        this.angle = angle;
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

    drawTile(texture, relX, relY, size) {
        const half = size / 2;
        const center = this.relativeToScreen(relX + half, relY + half);
        const scaled = size * this.zoom;
        this.renderer.drawQuad(texture, center.x - scaled / 2, center.y - scaled / 2,
            scaled, scaled, 0xffffff, 1, this.angle);
    }

    visible(dx, dy, size) {
        const half = size / 2;
        return Math.abs(dx + half) <= this.extent + half && Math.abs(dy + half) <= this.extent + half;
    }

    queueLayer(url, layer, map, dx, dy) {
        if (!layer) return;
        const {x, z, size = 64} = map;
        this.visibleMaps.push({data: layer.sprites, x, z, size});
        this.queueWalls(url, layer.walls, dx, dy, x, z + size);
    }

    setSurfaceUniforms(loc) {
        const {gl, scaleX, scaleY} = this.renderer;
        gl.uniform1i(loc.maskTex, 1);
        gl.uniform2f(loc.maskSize, this.mask.width * scaleX, this.mask.height * scaleY);
        gl.uniform2f(loc.origin, this.centerX * scaleX, this.centerY * scaleY);
        gl.uniform2f(loc.viewport, gl.canvas.width, gl.canvas.height);
        gl.uniform1i(loc.scenery, this.hasScenery ? 2 : 1);
        if (this.hasScenery) {
            gl.uniform2f(loc.logicalSize, this.mask.width, this.mask.height);
            gl.uniform2i(loc.rotation16, this.cos16, this.sin16);
        }
    }

    drawScenery(view, sprites) {
        if (!sprites || !this.visibleMaps.some(map => map.data?.length)) return;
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
            gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, surface.side, surface.side * 2);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        } else gl.bindTexture(gl.TEXTURE_2D, this.sceneryTexture);
        if (changed) gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, surface.side, surface.side * 2,
            gl.RGBA, gl.UNSIGNED_BYTE, surface.bytes);
        gl.activeTexture(gl.TEXTURE0);
        this.hasScenery = true;
        gl.useProgram(this.sceneryProgram);
        try {
            this.setSurfaceUniforms(this.sceneryLocations);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        } finally {
            gl.useProgram(this.renderer.program);
        }
    }

    flushLayers(view, sprites) {
        try {
            this.drawScenery(view, sprites);
            this.flushWalls();
        } finally {
            if (this.hasScenery) {
                const {gl} = this.renderer;
                gl.activeTexture(gl.TEXTURE2);
                gl.bindTexture(gl.TEXTURE_2D, null);
                gl.activeTexture(gl.TEXTURE0);
            }
        }
    }

    clearScenery() {
        const {gl} = this.renderer;
        if (this.sceneryTexture) gl.deleteTexture(this.sceneryTexture);
        if (this.sceneryProgram) gl.deleteProgram(this.sceneryProgram);
        this.sceneryTexture = this.sceneryProgram = this.sceneryLocations = this.surface = undefined;
        this.visibleMaps.length = 0;
        this.hasScenery = false;
    }

    queueWalls(url, walls, dx, dy, x, north) {
        if (!walls?.length) return;
        let batch = this.wallBatches.get(url);
        if (!batch) {
            batch = uploadWalls(this.renderer.gl, walls);
            this.wallBatches.set(url, batch);
        }
        batch.x = x;
        batch.north = north;
        batch.dx = dx;
        batch.dy = dy;
        this.visibleWalls.push(batch);
    }

    releaseWalls(url) {
        const batch = this.wallBatches.get(url);
        if (!batch) return;
        const {gl} = this.renderer;
        gl.deleteVertexArray(batch.vao);
        gl.deleteBuffer(batch.buffer);
        this.wallBatches.delete(url);
    }

    flushWalls() {
        if (!this.visibleWalls.length) return;
        const {gl, scaleX, scaleY} = this.renderer;
        if (!this.wallProgram) {
            this.wallProgram = createProgram(gl, WALL_VERTEX, WALL_FRAGMENT);
            this.wallLocations = locations(gl, this.wallProgram,
                ["displacement", "rot", "scale", "aspect", "tileBase", "checkOwner"]);
        }
        const loc = this.wallLocations;
        gl.useProgram(this.wallProgram);
        try {
            this.setSurfaceUniforms(loc);
            gl.uniform1i(loc.checkOwner, Number(this.hasScenery));
            gl.uniform2f(loc.aspect, 1, scaleY / scaleX);
            gl.uniform1f(loc.scale, this.zoom * 4 * scaleX);
            gl.uniform2f(loc.rot, this.cos, this.sin);
            for (const batch of this.visibleWalls) {
                gl.uniform2f(loc.displacement, batch.dx, batch.dy);
                if (this.hasScenery) gl.uniform2f(loc.tileBase, batch.x - this.surface.x0, this.surface.z0 - batch.north);
                gl.bindVertexArray(batch.vao);
                gl.drawArrays(gl.TRIANGLES, 0, batch.count);
            }
        } finally {
            gl.bindVertexArray(null);
            gl.useProgram(this.renderer.program);
            this.visibleWalls.length = 0;
        }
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
