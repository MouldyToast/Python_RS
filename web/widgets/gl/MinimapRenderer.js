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
    vec2 normal = vec2(-u.y, u.x);
    mat2 rotation = mat2(rot.x, rot.y, -rot.y, rot.x);
    line = vec4(rotation * normal, dot(p, normal), dot(p, u));
    tangent = dotOnly ? rotation * u : vec2(0);
    p += u * along + normal * (y * 2. - 1.) * 1.08;
    vec2 screen = rotation * p;
    gl_Position = vec4((screen * aspect + origin - viewport * .5) / (viewport * vec2(.5, -.5)), 0, 1);
    rgb = vec3(238. / 255.) * (stroke.z >= 16. ? vec3(1, 0, 0) : vec3(1));
}`;

const WALL_FRAGMENT = `#version 300 es
precision highp float;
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
        this.dotInstances = [];
        this.dotBuffer = new Float32Array(0);
    }

    begin(mask, angle, zoom) {
        this.mask = mask;
        this.visibleWalls.length = 0;
        this.centerX = mask.x + mask.width / 2;
        this.centerY = mask.y + mask.height / 2;
        this.cos = Math.cos(angle);
        this.sin = Math.sin(angle);
        this.angle = angle;
        const c = Math.abs(this.cos), s = Math.abs(this.sin);
        this.extentX = (mask.width * c + mask.height * s) / (8 * zoom) + 1;
        this.extentY = (mask.width * s + mask.height * c) / (8 * zoom) + 1;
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
        return Math.abs(dx + half) <= this.extentX + half && Math.abs(dy + half) <= this.extentY + half;
    }

    queueWalls(url, walls, dx, dy) {
        if (!walls?.length) return;
        let batch = this.wallBatches.get(url);
        if (!batch) {
            batch = uploadWalls(this.renderer.gl, walls);
            this.wallBatches.set(url, batch);
        }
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
            this.wallLocations = Object.fromEntries(["displacement", "rot", "scale", "origin",
                "viewport", "aspect", "maskSize", "maskTex"].map(name =>
                [name, gl.getUniformLocation(this.wallProgram, name)]));
        }
        const loc = this.wallLocations;
        gl.useProgram(this.wallProgram);
        try {
            gl.uniform1i(loc.maskTex, 1);
            gl.uniform2f(loc.maskSize, this.mask.width * scaleX, this.mask.height * scaleY);
            gl.uniform2f(loc.origin, this.centerX * scaleX, this.centerY * scaleY);
            gl.uniform2f(loc.viewport, gl.canvas.width, gl.canvas.height);
            gl.uniform2f(loc.aspect, 1, scaleY / scaleX);
            gl.uniform1f(loc.scale, this.zoom * 4 * scaleX);
            gl.uniform2f(loc.rot, this.cos, this.sin);
            for (const batch of this.visibleWalls) {
                gl.uniform2f(loc.displacement, batch.dx, batch.dy);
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
