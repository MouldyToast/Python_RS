// Widget quad pass adapted from TSPS. See web/LICENSE-cache-model-reader.
import { createProgram } from "./gl-utils.js";
import { ModelTriangleRenderer } from "./ModelTriangleRenderer.js";
import { ModelTriangles } from "../../ui/model/ModelTriangles.js";

const VERTEX = `#version 300 es
layout(location = 0) in vec2 aPosition;
layout(location = 1) in vec2 aUv;
uniform bool batched;
uniform vec4 rect;
uniform vec2 viewport;
uniform float angle;
out vec2 uv;
out vec2 screenPos;
void main() {
    vec2 pixel;
    if (batched) {
        uv = aUv;
        pixel = aPosition;
    } else {
        uv = vec2(gl_VertexID & 1, gl_VertexID >> 1);
        vec2 point = (uv - .5) * rect.zw;
        float c = cos(angle), s = sin(angle);
        pixel = rect.xy + rect.zw * .5 + mat2(c,s,-s,c) * point;
    }
    screenPos = pixel;
    gl_Position = vec4(pixel / viewport * vec2(2., -2.) + vec2(-1., 1.), 0., 1.);
}`;

const FRAGMENT = `#version 300 es
precision mediump float;
uniform sampler2D image;
uniform vec4 tint;
uniform bool textured;
uniform vec2 flip;
uniform vec4 contentUv;
uniform sampler2D maskImage;
uniform vec4 maskBounds;
uniform bool masked;
in vec2 uv;
in vec2 screenPos;
out vec4 color;
void main() {
    if (masked) {
        vec2 m = (screenPos - maskBounds.xy) / maskBounds.zw;
        if (any(lessThan(m, vec2(0.))) || any(greaterThanEqual(m, vec2(1.))) ||
            texture(maskImage, m).a > .5) discard;
    }
    vec2 contentPoint = mix(contentUv.xy, contentUv.zw, mix(uv, 1. - uv, flip));
    color = tint * (textured ? texture(image, contentPoint) : vec4(1.));
}`;

export class GLRenderer {
    constructor(canvas) {
        const gl = this.gl = canvas.getContext("webgl2", {alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true});
        if (!gl) throw new Error("Could not initialize the widget overlay");
        const program = this.program = createProgram(gl, VERTEX, FRAGMENT);
        this.locations = Object.fromEntries(["batched", "rect", "viewport", "angle", "tint", "textured", "flip", "contentUv", "masked", "maskImage", "maskBounds"]
            .map(key => [key, gl.getUniformLocation(program, key)]));
        this.white = this.texture(new ImageData(new Uint8ClampedArray([255, 255, 255, 255]), 1, 1));
    }

    get modelTriangles() {
        if (!this.modelGpuDisabled) return this.triangles ??= new ModelTriangles();
    }

    renderModelTexture(previous, triangles) {
        const gl = this.gl;
        const target = previous ?? {tex: gl.createTexture(), w: 0, h: 0};
        try {
            this.modelTriangleRenderer ??= new ModelTriangleRenderer(gl);
            if (this.modelTriangleRenderer.render(target, triangles)) return target;
        } catch (error) {
            console.warn("Using software widget model rendering", error);
        } finally {
            gl.bindFramebuffer(gl.FRAMEBUFFER, null);
            gl.bindVertexArray(null);
            gl.useProgram(this.program);
            gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);
            gl.enable(gl.SCISSOR_TEST);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        }
        this.modelGpuDisabled = true;
        this.triangles = undefined;
        if (!previous) gl.deleteTexture(target.tex);
    }

    drawModelTexture(image, x, y) {
        // The model framebuffer contains premultiplied colours. Uploaded
        // canvas images use the ordinary widget pass's straight alpha.
        const {gl} = this;
        if (image.premultiplied) gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        this.drawQuad(image.texture, x + image.x, y + image.y, image.width, image.height);
        if (image.premultiplied) gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    }

    begin(width, height, damage) {
        const {gl, locations} = this;
        gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);
        this.scaleX = gl.canvas.width / width;
        this.scaleY = gl.canvas.height / height;
        if (damage) {
            gl.enable(gl.SCISSOR_TEST);
            this.clip(damage);
        } else {
            gl.disable(gl.SCISSOR_TEST);
        }
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.useProgram(this.program);
        gl.enable(gl.SCISSOR_TEST);
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.uniform2f(locations.viewport, width, height);
        this.setMask();
        gl.uniform4f(locations.contentUv, 0, 0, 1, 1);
    }

    setMask(mask) {
        const {gl, locations} = this;
        gl.uniform1i(locations.masked, Number(Boolean(mask)));
        if (!mask) return;
        gl.uniform1i(locations.maskImage, 1);
        gl.uniform4f(locations.maskBounds, mask.x, mask.y, mask.width, mask.height);
        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D, mask.texture);
        gl.activeTexture(gl.TEXTURE0);
    }

    clip({x0, y0, x1, y1}) {
        const {gl, scaleX, scaleY} = this;
        const left = Math.round(x0 * scaleX), right = Math.round(x1 * scaleX);
        const top = Math.round(y0 * scaleY), bottom = Math.round(y1 * scaleY);
        gl.scissor(left, gl.canvas.height - bottom, right - left, bottom - top);
    }

    texture(source, linear = false) {
        const {gl} = this;
        const texture = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, linear ? gl.LINEAR : gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, linear ? gl.LINEAR : gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
        return texture;
    }

    drawTextureRotatedMasked(contentTex, maskTex, x, y, w, h, angle, angleScale = 65536,
        contentU0 = 0, contentV0 = 0, contentU1 = 1, contentV1 = 1) {
        const {gl, locations} = this;
        this.setMask({texture: maskTex.texture, x, y, width: w, height: h});
        gl.uniform4f(locations.contentUv, contentU0, contentV0, contentU1, contentV1);
        this.drawQuad(contentTex.texture, x, y, w, h, 0xffffff, 1, angle * Math.PI * 2 / angleScale);
        gl.uniform4f(locations.contentUv, 0, 0, 1, 1);
        this.setMask();
    }

    drawPolygon(points, color) {
        if (points.length < 3 || !(color[3] > 0)) return;
        const vertices = [];
        for (let i = 1; i + 1 < points.length; i++) {
            for (const [x, y] of [points[0], points[i], points[i + 1]]) vertices.push(x, y, 0, 0);
        }
        this.drawTextureBatch(null, new Float32Array(vertices), color);
    }

    drawPolyline(points, width, color, closed = true) {
        if (points.length < 2 || !(width > 0) || !(color[3] > 0)) return;
        const count = closed ? points.length : points.length - 1;
        const rgb = (Math.round(color[0] * 255) << 16) | (Math.round(color[1] * 255) << 8) |
            Math.round(color[2] * 255);
        for (let i = 0; i < count; i++) {
            const [ax, ay] = points[i], [bx, by] = points[(i + 1) % points.length];
            const length = Math.hypot(bx - ax, by - ay);
            if (length > 0) {
                const span = length + width;
                this.drawQuad(null, (ax + bx - span) / 2, (ay + by - width) / 2,
                    span, width, rgb, color[3], Math.atan2(by - ay, bx - ax));
            }
        }
    }

    drawTextureBatch(texture, vertices, color = [1, 1, 1, 1]) {
        const {gl, locations} = this;
        if (!this.batchVao) {
            this.batchVao = gl.createVertexArray();
            this.batchBuffer = gl.createBuffer();
            gl.bindVertexArray(this.batchVao);
            gl.bindBuffer(gl.ARRAY_BUFFER, this.batchBuffer);
            gl.enableVertexAttribArray(0);
            gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 16, 0);
            gl.enableVertexAttribArray(1);
            gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 16, 8);
        } else {
            gl.bindVertexArray(this.batchVao);
            gl.bindBuffer(gl.ARRAY_BUFFER, this.batchBuffer);
        }
        gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.DYNAMIC_DRAW);
        gl.uniform1i(locations.batched, 1);
        gl.uniform4f(locations.tint, ...color);
        gl.uniform2f(locations.flip, 0, 0);
        gl.uniform1i(locations.textured, Number(Boolean(texture)));
        gl.bindTexture(gl.TEXTURE_2D, texture ?? this.white);
        gl.drawArrays(gl.TRIANGLES, 0, vertices.length / 4);
        gl.bindVertexArray(null);
        gl.uniform1i(locations.batched, 0);
    }

    drawQuad(texture, x, y, width, height, rgb = 0xffffff, alpha = 1, angle = 0, flipX = false, flipY = false) {
        const {gl, locations} = this;
        gl.uniform4f(locations.rect, x, y, width, height);
        gl.uniform4f(locations.tint, ((rgb >>> 16) & 255) / 255, ((rgb >>> 8) & 255) / 255, (rgb & 255) / 255, alpha);
        gl.uniform1f(locations.angle, angle);
        gl.uniform2f(locations.flip, Number(flipX), Number(flipY));
        gl.uniform1i(locations.textured, Number(Boolean(texture)));
        gl.bindTexture(gl.TEXTURE_2D, texture ?? this.white);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
}
