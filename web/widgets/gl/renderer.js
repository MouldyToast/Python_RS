// Widget quad pass adapted from TSPS. See web/LICENSE-cache-model-reader.
const VERTEX = `#version 300 es
uniform vec4 rect;
uniform vec2 viewport;
uniform float angle;
out vec2 uv;
out vec2 screenPos;
void main() {
    uv = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 point = (uv - .5) * rect.zw;
    float c = cos(angle), s = sin(angle);
    vec2 pixel = rect.xy + rect.zw * .5 + mat2(c,s,-s,c) * point;
    screenPos = pixel;
    gl_Position = vec4(pixel / viewport * vec2(2., -2.) + vec2(-1., 1.), 0., 1.);
}`;

const FRAGMENT = `#version 300 es
precision mediump float;
uniform sampler2D image;
uniform vec4 tint;
uniform bool textured;
uniform vec2 flip;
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
    color = tint * (textured ? texture(image, mix(uv, 1. - uv, flip)) : vec4(1.));
}`;

export class GLRenderer {
    constructor(canvas) {
        const gl = this.gl = canvas.getContext("webgl2", {alpha: true, premultipliedAlpha: true});
        if (!gl) throw new Error("Could not initialize the widget overlay");
        const program = this.program = gl.createProgram();
        for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
            gl.attachShader(program, shader);
            gl.deleteShader(shader);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
        this.locations = Object.fromEntries(["rect", "viewport", "angle", "tint", "textured", "flip", "masked", "maskImage", "maskBounds"]
            .map(key => [key, gl.getUniformLocation(program, key)]));
        this.white = this.texture(new ImageData(new Uint8ClampedArray([255, 255, 255, 255]), 1, 1));
    }

    begin(width, height) {
        const {gl, locations} = this;
        gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);
        gl.disable(gl.SCISSOR_TEST);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.useProgram(this.program);
        gl.enable(gl.SCISSOR_TEST);
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.uniform2f(locations.viewport, width, height);
        this.setMask();
        this.scaleX = gl.canvas.width / width;
        this.scaleY = gl.canvas.height / height;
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
