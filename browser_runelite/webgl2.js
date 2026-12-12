const TEXTURE_SIZE = 128;
const TEXTURE_LAYERS = 256;

const uiVertex = `#version 300 es
out vec2 uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = vec2(p.x, 1.0 - p.y);
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

const uiFragment = `#version 300 es
precision highp float;
uniform sampler2D ui;
uniform vec4 overlay;
uniform bool fullFrame;
in vec2 uv;
out vec4 color;
void main() {
    vec4 pixel = texture(ui, uv).bgra;
    if (fullFrame) pixel.a = 1.0;
    color = pixel + overlay * (1.0 - pixel.a);
}`;

function adaptShader(source, hsl) {
    const header = "#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2DArray;\n";
    return header + source
        .replace(/^#version 330\s*$/m, "")
        .replace("#include texture_config", `#define TEXTURE_COUNT ${TEXTURE_LAYERS}`)
        .replace("#include colorblind_mode", "#define COLORBLIND_MODE 0")
        .replace('#include "colorblind.glsl"', "")
        .replace('#include "hsl_to_rgb.glsl"', () => hsl)
        .replace(/\bnoperspective centroid /g, "")
        .replace("vertf + base", "vertf + vec3(base)")
        .replace("((entityTint.xyz - hsl) * entityTint.w) / 128",
            "((vec3(entityTint.xyz) - hsl) * float(entityTint.w)) / 128.0")
        .replace(/^(#define FOG_SCENE_EDGE_(?:MIN|MAX)) \((.+) \* TILE_SIZE\)\r?$/gm, "$1 (float($2) * TILE_SIZE)")
        .replace("cameraX - drawDistance", "cameraX - float(drawDistance)")
        .replace("cameraX + drawDistance", "cameraX + float(drawDistance)")
        .replace("cameraZ - drawDistance", "cameraZ - float(drawDistance)")
        .replace("cameraZ + drawDistance", "cameraZ + float(drawDistance)")
        .replace("fogDepth * TILE_SIZE", "float(fogDepth) * TILE_SIZE")
        .replace("* useFog", "* float(useFog)")
        .replace("if (fTextureId > 0) {", `if (fTextureId > 0 && fTextureId <= ${TEXTURE_LAYERS}) {`)
        .replace("uniform sampler2DArray textures;", "uniform sampler2DArray textures;\nuniform uint readyLayers[8];")
        .replace("if (textureColor0.a < 1.f)", "if ((readyLayers[textureIdx >> 5] & (1u << (textureIdx & 31))) == 0u) {\n"
            + "      textureColor = vec4(1.0);\n    } else if (textureColor0.a < 1.f)")
        // The browser bridge receives pixels at the client texture provider's brightness.
        .replace("textureColor = pow(textureColor, vec4(brightness, brightness, brightness, 1.f));", "");
}

function program(gl, vertex, fragment) {
    const compiled = [];
    const id = gl.createProgram();
    try {
        for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
            const shader = gl.createShader(type);
            compiled.push(shader);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
                throw new Error(gl.getShaderInfoLog(shader) || "Could not compile RuneLite shader");
            }
            gl.attachShader(id, shader);
        }
        gl.linkProgram(id);
        if (!gl.getProgramParameter(id, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(id));
        return id;
    } catch (error) {
        gl.deleteProgram(id);
        throw error;
    } finally {
        for (const shader of compiled) gl.deleteShader(shader);
    }
}

function geometry(gl, dynamic) {
    const buffer = gl.createBuffer();
    const vao = gl.createVertexArray();
    const stride = dynamic ? 24 : 20;
    const colorOffset = dynamic ? 12 : 8;
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, dynamic ? gl.FLOAT : gl.SHORT, false, stride, 0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribIPointer(1, 1, gl.INT, stride, colorOffset);
    gl.enableVertexAttribArray(2);
    gl.vertexAttribIPointer(2, 4, gl.SHORT, stride, colorOffset + 4);
    gl.bindVertexArray(null);
    return { buffer, vao };
}

function extendZoneBounds(bounds, data) {
    // Each static vertex occupies twenty bytes and starts with signed X, Y, Z shorts.
    const vertices = new Int16Array(data.buffer, data.byteOffset, data.byteLength / 2);
    for (let offset = 0; offset < vertices.length; offset += 10) {
        for (let axis = 0; axis < 3; axis++) {
            const position = vertices[offset + axis];
            bounds[axis] = Math.min(bounds[axis], position);
            bounds[axis + 3] = Math.max(bounds[axis + 3], position);
        }
    }
}

function setClipPlanes(planes, projection) {
    // Only use the four screen edges. The vertex shader adds a bias to clip-space Z.
    for (let axis = 0; axis < 2; axis++) {
        for (let side = 0; side < 2; side++) {
            const sign = side === 0 ? 1 : -1;
            const plane = planes[axis * 2 + side];
            for (let column = 0; column < 4; column++) {
                plane[column] = projection[column * 4 + 3] + sign * projection[column * 4 + axis];
            }
        }
    }
}

function outsideClipPlanes(planes, bounds, baseX, baseZ) {
    for (let i = 0; i < 4; i++) {
        const plane = planes[i];
        const x = plane[0], y = plane[1], z = plane[2], offset = plane[3];
        // If the most inward corner is outside this plane, the entire buffer is outside.
        const dx = x * (baseX + bounds[x >= 0 ? 3 : 0]);
        const dy = y * bounds[y >= 0 ? 4 : 1];
        const dz = z * (baseZ + bounds[z >= 0 ? 5 : 2]);
        const roundingMargin = 0.00001 * (1 + Math.abs(dx) + Math.abs(dy) + Math.abs(dz) + Math.abs(offset));
        if (dx + dy + dz + offset < -roundingMargin) return true;
    }
    return false;
}

function rgb(color) {
    return [(color >>> 16 & 255) / 255, (color >>> 8 & 255) / 255, (color & 255) / 255];
}

export function createWebGL2(host) {
    const canvas = document.createElement("canvas");
    canvas.style.cssText = "display:none;position:absolute;pointer-events:none;z-index:10000";
    canvas.setAttribute("aria-hidden", "true");
    host.append(canvas);
    let gl, world, ui, dynamic, cameraBuffer, layers, uiTexture, uiWidth, uiHeight, dynamicCapacity;
    let worldUniforms, uiUniforms;
    const zones = new Map();
    const animations = new Float32Array(TEXTURE_LAYERS * 2);
    const readyLayers = new Uint32Array(TEXTURE_LAYERS / 32);
    const cameraData = new Float32Array(8);
    const textureBytes = new Uint8Array(TEXTURE_SIZE * TEXTURE_SIZE * 4);
    const clipPlanes = Array.from({ length: 4 }, () => new Float64Array(4));
    let worldFrame = 0;
    let worldDrawCalls = 0;
    let culledDrawCalls = 0;
    let animationsDirty = true;
    const identity = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);

    function uniforms(id, names) {
        return Object.fromEntries(names.map(name => [name, gl.getUniformLocation(id, name)]));
    }

    function replaceTextures() {
        if (layers) gl.deleteTexture(layers);
        layers = gl.createTexture();
        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, layers);
        gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 1, gl.RGBA8, TEXTURE_SIZE, TEXTURE_SIZE, TEXTURE_LAYERS);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        animations.fill(0);
        readyLayers.fill(0);
        animationsDirty = true;
    }

    function release(part) {
        if (!part) return;
        gl.deleteBuffer(part.buffer);
        gl.deleteVertexArray(part.vao);
    }

    function uploadPart(data) {
        if (!data.length) return null;
        const part = geometry(gl, false);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        return part;
    }

    function drawWorld(frame) {
        const { viewportX: x, viewportY, viewportWidth: width, viewportHeight: height } = frame;
        const y = frame.height - viewportY - height;
        gl.viewport(x, y, width, height);
        gl.scissor(x, y, width, height);
        gl.enable(gl.SCISSOR_TEST);
        gl.clearColor(...rgb(frame.sky), 1);
        gl.clearDepth(0);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.GREATER);
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE);
        gl.useProgram(world);
        gl.uniformMatrix4fv(worldUniforms.worldProj, false, frame.projection);
        gl.uniform1f(worldUniforms.brightness, frame.brightness);
        gl.uniform1i(worldUniforms.tick, frame.tick);
        gl.uniform1i(worldUniforms.drawDistance, frame.drawDistance * 128);
        const fogDepth = frame.fogDepth ?? 6;
        gl.uniform1i(worldUniforms.useFog, fogDepth > 0);
        gl.uniform1i(worldUniforms.fogDepth, Math.max(1, fogDepth));
        gl.uniform4f(worldUniforms.fogColor, ...rgb(frame.sky), 1);
        cameraData.set(frame.camera, 2);
        gl.bindBuffer(gl.UNIFORM_BUFFER, cameraBuffer);
        gl.bufferSubData(gl.UNIFORM_BUFFER, 0, cameraData);
        if (animationsDirty) {
            gl.uniform2fv(worldUniforms["textureAnimations[0]"], animations);
            gl.uniform1uiv(worldUniforms["readyLayers[0]"], readyLayers);
            animationsDirty = false;
        }
        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, layers);

        if (frame.models.length) {
            gl.bindBuffer(gl.ARRAY_BUFFER, dynamic.buffer);
            if (dynamicCapacity < frame.models.byteLength) {
                dynamicCapacity = Math.max(dynamicCapacity * 2, frame.models.byteLength);
                gl.bufferData(gl.ARRAY_BUFFER, dynamicCapacity, gl.DYNAMIC_DRAW);
            }
            gl.bufferSubData(gl.ARRAY_BUFFER, 0, frame.models);
        }
        const data = frame.commands;
        setClipPlanes(clipPlanes, frame.projection);
        worldFrame++;
        worldDrawCalls = 0;
        culledDrawCalls = 0;
        let blending = false;
        let currentVao;
        for (let i = 0; i < data.length; i += 6) {
            const id = data[i];
            const alpha = data[i + 1] !== 0;
            const zone = id === -1 ? null : zones.get(id);
            const part = id === -1 ? dynamic : zone?.parts[Number(alpha)];
            if (!part) continue;
            const baseX = data[i + 2];
            const baseZ = data[i + 3];
            if (zone) {
                if (zone.checkedFrame !== worldFrame || zone.baseX !== baseX || zone.baseZ !== baseZ) {
                    zone.checkedFrame = worldFrame;
                    zone.baseX = baseX;
                    zone.baseZ = baseZ;
                    zone.outside = outsideClipPlanes(clipPlanes, zone.bounds, baseX, baseZ);
                }
                if (zone.outside) {
                    culledDrawCalls++;
                    continue;
                }
            }
            if (alpha !== blending) {
                gl.depthMask(!alpha);
                blending = alpha;
            }
            if (part.vao !== currentVao) {
                gl.bindVertexArray(part.vao);
                currentVao = part.vao;
            }
            gl.uniform3i(worldUniforms.base, baseX, 0, baseZ);
            gl.drawArrays(gl.TRIANGLES, data[i + 4], data[i + 5]);
            worldDrawCalls++;
        }
        gl.depthMask(true);
        gl.disable(gl.DEPTH_TEST);
        gl.disable(gl.CULL_FACE);
        gl.disable(gl.SCISSOR_TEST);
    }

    function drawUi(frame) {
        gl.viewport(0, 0, frame.width, frame.height);
        gl.useProgram(ui);
        gl.bindVertexArray(null);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, uiTexture);
        const bytes = new Uint8Array(frame.ui.buffer, frame.ui.byteOffset, frame.ui.byteLength);
        if (uiWidth !== frame.width || uiHeight !== frame.height) {
            uiWidth = frame.width;
            uiHeight = frame.height;
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, uiWidth, uiHeight, 0, gl.RGBA, gl.UNSIGNED_BYTE, bytes);
        } else {
            gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, uiWidth, uiHeight, gl.RGBA, gl.UNSIGNED_BYTE, bytes);
        }
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.uniform4f(uiUniforms.overlay, ...rgb(frame.overlay), (frame.overlay >>> 24) / 255);
        gl.uniform1i(uiUniforms.fullFrame, !frame.hasView);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
    }

    return {
        name: "WebGL2",
        report: () => ({ worldDrawCalls, culledDrawCalls }),
        configure({ vertex, fragment, hsl }) {
            gl = canvas.getContext("webgl2", { alpha: false, antialias: false, failIfMajorPerformanceCaveat: true });
            if (!gl) throw new Error("Could not start a hardware WebGL2 context");
            if (gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS) < TEXTURE_LAYERS) {
                throw new Error("WebGL2 texture array layer limit is too low");
            }
            world = program(gl, adaptShader(vertex, hsl), adaptShader(fragment, hsl));
            ui = program(gl, uiVertex, uiFragment);
            worldUniforms = uniforms(world, ["worldProj", "entityProj", "base", "brightness", "tick",
                "drawDistance", "fogColor", "textures", "textureAnimations[0]", "readyLayers[0]", "smoothBanding",
                "textureLightMode", "useFog", "fogDepth"]);
            uiUniforms = uniforms(ui, ["overlay", "fullFrame"]);
            gl.useProgram(world);
            gl.uniformMatrix4fv(worldUniforms.entityProj, false, identity);
            gl.uniform1i(worldUniforms.textures, 1);
            gl.uniform1f(worldUniforms.textureLightMode, 0);
            gl.uniform1f(worldUniforms.smoothBanding, 0);
            cameraBuffer = gl.createBuffer();
            gl.bindBuffer(gl.UNIFORM_BUFFER, cameraBuffer);
            gl.bufferData(gl.UNIFORM_BUFFER, cameraData.byteLength, gl.DYNAMIC_DRAW);
            gl.uniformBlockBinding(world, gl.getUniformBlockIndex(world, "uniforms"), 0);
            gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, cameraBuffer);
            dynamic = geometry(gl, true);
            dynamicCapacity = 0;
            uiTexture = gl.createTexture();
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, uiTexture);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            replaceTextures();
        },
        hide() { canvas.style.display = "none"; },
        replaceScene() {
            for (const zone of zones.values()) zone.parts.forEach(release);
            zones.clear();
        },
        replaceTextures,
        uploadTexture(layer, size, u, v, pixels) {
            for (let y = 0; y < TEXTURE_SIZE; y++) {
                const row = Math.floor(y * size / TEXTURE_SIZE) * size;
                for (let x = 0; x < TEXTURE_SIZE; x++) {
                    const color = pixels[row + Math.floor(x * size / TEXTURE_SIZE)];
                    const offset = (y * TEXTURE_SIZE + x) * 4;
                    textureBytes[offset] = color >>> 16 & 255;
                    textureBytes[offset + 1] = color >>> 8 & 255;
                    textureBytes[offset + 2] = color & 255;
                    textureBytes[offset + 3] = color === 0 ? 0 : 255;
                }
            }
            gl.activeTexture(gl.TEXTURE1);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, layers);
            gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer, TEXTURE_SIZE, TEXTURE_SIZE,
                1, gl.RGBA, gl.UNSIGNED_BYTE, textureBytes);
            animations[layer * 2] = u;
            animations[layer * 2 + 1] = v;
            readyLayers[layer >> 5] |= 1 << (layer & 31);
            animationsDirty = true;
        },
        uploadZone(id, opaque, alpha) {
            zones.get(id)?.parts.forEach(release);
            const bounds = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
            extendZoneBounds(bounds, opaque);
            extendZoneBounds(bounds, alpha);
            zones.set(id, {
                bounds,
                parts: [uploadPart(opaque), uploadPart(alpha)],
                checkedFrame: 0,
                baseX: 0,
                baseZ: 0,
                outside: false,
            });
        },
        draw(frame) {
            if (gl.isContextLost()) throw new Error("WebGL2 context lost");
            if (frame.ui.length !== frame.width * frame.height) throw new Error("Incomplete RuneLite UI buffer");
            if (canvas.width !== frame.width) canvas.width = frame.width;
            if (canvas.height !== frame.height) canvas.height = frame.height;
            canvas.style.left = frame.x + "px";
            canvas.style.top = frame.y + "px";
            gl.clearColor(0, 0, 0, 1);
            gl.clear(gl.COLOR_BUFFER_BIT);
            if (frame.hasView) drawWorld(frame);
            else {
                worldDrawCalls = 0;
                culledDrawCalls = 0;
            }
            drawUi(frame);
            canvas.style.display = "block";
        },
    };
}
