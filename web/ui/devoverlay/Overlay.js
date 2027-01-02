import { SpriteLoader } from "../../rs/sprite/SpriteLoader.js";

// A screen-space quad. Cropping the full bar clips its UVs and its geometry together.
const vertex = `#version 300 es
uniform vec4 rect;
uniform vec4 uvBounds;
out vec2 uv;
void main() {
    vec2 corner = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1));
    uv = mix(uvBounds.xy, uvBounds.zw, corner);
    gl_Position = vec4(rect.xy + uv * rect.zw, 0.0, 1.0);
}`;
const fragment = `#version 300 es
precision mediump float;
uniform sampler2D sprite;
uniform float opacity;
uniform vec3 tint;
in vec2 uv;
out vec4 color;
void main() {
    color = texture(sprite, uv);
    color.rgb *= tint;
    color.a *= opacity;
}`;

function createProgram(gl) {
    const program = gl.createProgram();
    try {
        for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            gl.attachShader(program, shader);
            gl.deleteShader(shader);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
        return program;
    } catch (error) {
        gl.deleteProgram(program);
        throw error;
    }
}

export function projectOverlay(matrix, x, y, z, width, height) {
    const coord = i => matrix[i]*x + matrix[i+4]*y + matrix[i+8]*z + matrix[i+12];
    const w = coord(3);
    if (w <= 0 || Math.abs(coord(2)) > w) return;
    return [(1 + coord(0)/w)*width/2, (1 - coord(1)/w)*height/2];
}

export function createOverlay(gl, signal, scheduleDraw, cache, definitions) {
    const groups = new Map(), textures = new Map();
    let program, rect, uvBounds, opacity, tint;
    async function load(name, loadFont) {
        let sprites, metrics;
        if (loadFont) {
            const font = await loadFont(cache);
            if (!font) return;
            sprites = font.glyphs.slice();
            metrics = font.metrics;
        } else {
            const id = typeof name === "number" ? name : cache.sprites.getArchiveId(name);
            if (id < 0) return;
            sprites = await SpriteLoader.loadIntoIndexedSprites(cache.sprites, id);
            if (!sprites) return;
        }
        for (const [index, frame] of sprites.entries()) {
            if (metrics && (index < 48 || index > 57)) {
                sprites[index] = undefined;
                continue;
            }
            const {pixels, frameWidth:width, frameHeight:height, x, y} = frame;
            // Only the cropped sprite pixels enter the GPU texture.
            sprites[index] = {pixels, width, height, x, y, advance:metrics?.[index], ascent:metrics?.[256]};
        }
        if (!signal?.aborted) { groups.set(name, sprites); scheduleDraw?.(); }
    }
    function bindProgram() {
        if (!program) {
            program = createProgram(gl);
            rect = gl.getUniformLocation(program, "rect");
            uvBounds = gl.getUniformLocation(program, "uvBounds");
            opacity = gl.getUniformLocation(program, "opacity");
            tint = gl.getUniformLocation(program, "tint");
            gl.useProgram(program);
            gl.uniform1i(gl.getUniformLocation(program, "sprite"), 7);
        } else gl.useProgram(program);
    }

    function bindTexture(sprite) {
        let texture = textures.get(sprite);
        if (texture) {
            gl.bindTexture(gl.TEXTURE_2D, texture);
            return;
        }
        texture = gl.createTexture();
        textures.set(sprite, texture);
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, sprite.width, sprite.height, 0,
            gl.RGBA, gl.UNSIGNED_BYTE, sprite.pixels);
    }

    const images = [];
    return {
        definitions,
        bindScene(sceneSignal, requestDraw) {
            signal = sceneSignal;
            scheduleDraw = requestDraw;
        },
        async init(entries) {
            await Promise.all(entries.map(([name, loadFont]) => load(name, loadFont)));
            bindProgram();
            gl.activeTexture(gl.TEXTURE7);
            for (const sprites of groups.values()) {
                for (const sprite of sprites) if (sprite?.pixels) bindTexture(sprite);
            }
            gl.activeTexture(gl.TEXTURE0);
        },
        sprite(name, frame = 0, loadFont) {
            if (!cache || signal?.aborted) return;
            if (!groups.has(name)) {
                groups.set(name, null);
                load(name, loadFont).catch(error => {
                    groups.delete(name);
                    if (!signal?.aborted) console.warn(error);
                });
            }
            return groups.get(name)?.[frame];
        },
        image(sprite, x, y, crop, alpha, color = 0xffffff, clip) {
            // Clip the quad and UVs together. Never mutate the viewport or the cached glyph.
            let left = 0, top = 0, right = crop, bottom = 1;
            if (clip) {
                left = Math.max(0, (clip.left - x) / sprite.width);
                right = Math.min(crop, (clip.right - x) / sprite.width);
                top = Math.max(0, (clip.top - y) / sprite.height);
                bottom = Math.min(1, (clip.bottom - y) / sprite.height);
                if (left >= right || top >= bottom) return;
            }
            images.push({sprite, x, y, left, top, right, bottom, alpha, color});
        },
        flush(sceneProgram, width, height) {
            if (!images.length) return;
            bindProgram();
            gl.bindVertexArray(null);
            gl.activeTexture(gl.TEXTURE7);
            gl.disable(gl.DEPTH_TEST);
            gl.disable(gl.CULL_FACE);
            gl.enable(gl.BLEND);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            for (const {sprite, x, y, left, top, right, bottom, alpha, color} of images) {
                bindTexture(sprite);
                gl.uniform4f(rect, 2*x/width-1, 1-2*y/height, 2*sprite.width/width, -2*sprite.height/height);
                gl.uniform4f(uvBounds, left, top, right, bottom);
                gl.uniform1f(opacity, alpha);
                gl.uniform3f(tint, (color >>> 16 & 255) / 255, (color >>> 8 & 255) / 255, (color & 255) / 255);
                gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
            }
            images.length = 0;
            gl.disable(gl.BLEND);
            gl.enable(gl.CULL_FACE);
            gl.enable(gl.DEPTH_TEST);
            gl.activeTexture(gl.TEXTURE0);
            gl.useProgram(sceneProgram);
        },
        dispose() {
            for (const texture of textures.values()) gl.deleteTexture(texture);
            textures.clear();
            if (program) gl.deleteProgram(program);
        },
    };
}
