import { MULTI_DRAW_GLSL } from "../../shaders/includes/multi-draw.js";
import { HEIGHT_MAP_GLSL } from "../../shaders/includes/height-map.js";

export const ACTOR_GROUND_CLEARANCE_MODEL_UNITS = 10;

const HSL_TO_RGB = `highp vec3 unpackHsl(highp int hsl) {
    return vec3(hsl >> 10, (hsl >> 7) & 7, hsl & 127);
}
vec3 hslToRgb(highp vec3 hsl) {
    highp float hue = (hsl.x + 0.5) / 64.0;
    highp float saturation = (hsl.y + 0.5) / 8.0;
    highp float lightness = hsl.z / 128.0;
    highp vec3 k = mod(vec3(0.0, 8.0, 4.0) + hue * 12.0, 12.0);
    return lightness - saturation * min(lightness, 1.0 - lightness) *
        clamp(min(k - 3.0, 9.0 - k), -1.0, 1.0);
}`;
const VERTEX = `#version 300 es
#ifdef MULTI_DRAW
#extension GL_ANGLE_multi_draw : require
#endif
layout(location=0) in highp uvec3 packedTerrain;
in vec3 point;
in vec3 color;
in vec2 texCoord;
in float texLayer;
in float vertexLabel;
in float faceBias;
in vec4 playerPlacement;
in vec3 playerGrounding;
uniform highp float u_brightness;
uniform mat4 viewMatrix;
uniform vec4 entityTint;
uniform mat4 projectionMatrix;
uniform vec3 offset;
uniform int locGroundLayer;
uniform float sceneDepthLayer;
uniform highp usampler2D u_modelInfoTexture;
uniform int u_drawIdOffset;
${MULTI_DRAW_GLSL}
uniform vec2 facing;
uniform vec2 projectilePitch;
uniform highp sampler2D playerPoseTexture;
uniform int playerPoseRow;
uniform bool playerInstanced;
uniform int actorKind;
uniform uint actorPlane;
uniform vec3 mapOrigin;
uniform vec3 cameraEye;
uniform float actorFootprintHalf;
uniform float actorElevation;
${HEIGHT_MAP_GLSL}
uniform vec4 textureScrolls[128];
uniform float texturePhase;
centroid out highp vec2 hslScreen;
out vec3 shade;
out vec2 uv;
flat out float layer;
flat out float opacity;
flat out float alphaCutOff;
${HSL_TO_RGB}
// GPU 1.13.10 vert.glsl mixes untextured HSL before palette conversion.
// Textured faces retain their original lighting and alpha.
vec3 sceneHsl(int packedColor) {
    vec3 base = unpackHsl(packedColor);
    return mix(base, entityTint.xyz, entityTint.w / 128.0);
}

// TSPS priority-depth.glsl, shared by projected effects and grounded actors.
float priorityBias(float priority) {
    return priority * 0.015 + (priority == 7.0 ? 0.01 : 0.0);
}

void main() {
    bool sceneryPacked = u_drawIdOffset > 0;
    bool isPacked = sceneryPacked || packedTerrain.z != 0u;
    uint a = packedTerrain.x, b = packedTerrain.y, c = packedTerrain.z;
    int hsl = int((b >> 15u) & 65535u);
    vec3 position = point;
    if (isPacked) {
        position = (vec3(a >> 17u, b & 32767u, c >> 17u) - 16384.0) / 128.0;
        if (!sceneryPacked) position -= vec3(32.0, 1.5, 32.0);
    }
    int label = int(vertexLabel);
    if (actorKind == 1 && playerPoseRow >= 0 && label > 0) {
        int base = (label - 1) * 3;
        vec4 r0 = texelFetch(playerPoseTexture, ivec2(base, playerPoseRow), 0);
        vec4 r1 = texelFetch(playerPoseTexture, ivec2(base + 1, playerPoseRow), 0);
        vec4 r2 = texelFetch(playerPoseTexture, ivec2(base + 2, playerPoseRow), 0);
        // Label matrices use cache units with Y pointing down.
        vec3 axes = vec3(128.0, -128.0, 128.0);
        vec4 p = vec4(point * axes, 1.0);
        position = vec3(dot(r0, p), dot(r1, p), dot(r2, p)) / axes;
    }
    vec3 actorOffset = playerInstanced ? vec3(playerPlacement.x, 0.0, playerPlacement.y) : offset;
    vec2 actorFacing = playerInstanced ? playerPlacement.zw : facing;
    uint plane = playerInstanced ? uint(playerGrounding.x) : actorPlane;
    float footprint = playerInstanced ? playerGrounding.y : actorFootprintHalf;
    float elevation = playerInstanced ? playerGrounding.z : actorElevation;
    position.yz = mat2(projectilePitch.x, projectilePitch.y,
                       -projectilePitch.y, projectilePitch.x) * position.yz;
    vec3 oriented = vec3(position.x * actorFacing.x - position.z * actorFacing.y, position.y,
                         position.x * actorFacing.y + position.z * actorFacing.x);
    // Three priority bits followed by eight transparency bits fit within
    // the fractional layer even at the highest texture array index.
    layer = floor(texLayer);
    float faceBits = fract(texLayer) * 2048.0;
    float priority = isPacked ? float((c >> 6u) & 7u) : floor(faceBits / 256.0);
    opacity = (isPacked ? float((c >> 9u) & 255u) : 255.0 - mod(faceBits, 256.0)) / 255.0;

    if (actorKind == 0 || actorKind == 3) {
        float modelLayer = sceneDepthLayer;
        const float groundClearance = 1.0;
        float floorDepth = 0.0;
        if (sceneryPacked) {
            int drawId = getDrawId() + u_drawIdOffset - 1;
            uint instanceOffset = texelFetch(u_modelInfoTexture, ivec2(drawId % 16, drawId / 16), 0).r;
            int index = int(instanceOffset) + gl_InstanceID;
            uvec4 modelInfo = texelFetch(u_modelInfoTexture, ivec2(index % 16, index / 16), 0);
            vec2 tilePos = vec2(modelInfo.r & 0x3fffu, modelInfo.g & 0x3fffu);
            uint plane = modelInfo.r >> 14u;
            uint placement = modelInfo.b & 7u;
            modelLayer = float(plane + placement);
            // Shape 22 shares its tile edges. Apply the ground clearance to
            // depth alone, keeping plane and per-face ordering independent.
            if (placement == 3u) {
                modelLayer = float(plane);
                floorDepth = groundClearance / 128.0 + priority * 0.001;
            }
            uint contourGround = modelInfo.g >> 14u;
            uint heightOffset = (modelInfo.b >> 8u) * 8u;
            oriented.xz += tilePos / 128.0;
            oriented.y -= float(heightOffset) / 128.0;
            if (contourGround < 2u) {
                // Packed scenery X/Z are centred around the square, while the
                // height map takes cache units relative to its southwest tile.
                vec2 vertexPos = (oriented.xz + vec2(32.0)) * 128.0;
                float y = oriented.y * 128.0 + getHeightInterp(contourGround == 0u ? tilePos : vertexPos, plane);
                if ((modelInfo.b & 7u) > 0u && heightOffset == 0u && contourGround == 0u &&
                    abs(position.y * 128.0) <= 4.0) {
                    y = max(y, getHeightInterp(vertexPos, plane) + groundClearance);
                }
                oriented.y = y / 128.0 - 1.5;
            }
        }
        if (locGroundLayer > 0) {
            vec2 localXZ = (oriented.xz + actorOffset.xz - mapOrigin.xz) * 128.0;
            oriented.y += getHeightInterp(localXZ, uint(locGroundLayer - 1)) / 128.0;
        }
        // Keep the large world translation out of projection. TSPS uses
        // negative view Z, while our forward distance is positive.
        vec4 viewPos = viewMatrix * vec4(oriented + actorOffset, 1.0);
        float bias = actorKind == 3 ? priorityBias(priority) : (modelLayer + priority) * 0.001;
        viewPos.z -= floorDepth > 0.0 ? modelLayer * 0.001 : bias;
        gl_Position = projectionMatrix * viewPos;
        // Rev243 fq.da and fq.bi adjust only the depth lookup by two cache
        // units per signed face bias. Preserve XY, W and the floor boundary.
        float depthOffset = floorDepth + faceBias * (2.0 / 128.0);
        if (depthOffset != 0.0 && viewPos.z > 0.0 && viewPos.z > depthOffset) {
            // For clip Z = A*w + B, evaluate depth at w-offset with the
            // original W. Adding the delta avoids a second projection.
            gl_Position.z += projectionMatrix[3][2] * depthOffset / (viewPos.z - depthOffset);
        }
    } else {
        vec2 tilePos = (actorOffset.xz - mapOrigin.xz) * 128.0;
        float groundOffset = ${ACTOR_GROUND_CLEARANCE_MODEL_UNITS.toFixed(1)};
        vec3 localPos = oriented * 128.0 + vec3(tilePos.x, 0.0, tilePos.y);
        localPos.y += getActorFootprintHeight(tilePos, plane, footprint)
            + groundOffset + elevation;
        vec4 viewPos = viewMatrix * vec4(mapOrigin + localPos / 128.0, 1.0);
        vec3 eye = (cameraEye - mapOrigin) * 128.0;
        float bias = priorityBias(priority);
        float rank = mod(faceBits, 256.0);
        if (actorKind == 1 && rank >= 1.0 && rank <= 3.0) {
            opacity = 1.0;
            bias += rank * 0.015;
        }
        if (actorKind == 2) {
            // NPCs move along view Z. Trace the floor from the corresponding
            // eye in model space, including the active deck orientation.
            bias += float(plane) * 0.01;
            viewPos.z -= bias;
            vec3 forward = vec3(viewMatrix[0].z, viewMatrix[1].z, viewMatrix[2].z);
            eye += forward * (bias * 128.0);
        }
        gl_Position = projectionMatrix * viewPos;
        // Sorted players test the complete posed surface against the scene.
        if (actorKind != 4) {
            vec3 floorPos = actorFloorViewPos(localPos, eye, plane, groundOffset);
            vec4 depthPos = viewMatrix * vec4(mapOrigin + floorPos / 128.0, 1.0);
            depthPos.z -= bias;
            vec4 depthClip = projectionMatrix * depthPos;
            if (depthClip.w > 0.0) gl_Position.z = depthClip.z * gl_Position.w / depthClip.w;
        }
    }
    // Float scenery and actors retain their existing colour attributes.
    shade = layer < 0.0 && color.r < 0.0 ? hslToRgb(sceneHsl(int(-1.0 - color.r))) : color;
    if (layer < 0.0) shade = pow(max(shade, vec3(0.0)), vec3(u_brightness));
    hslScreen = vec2(-1.0, 1.0);
    uv = texCoord;
    if (isPacked) {
        bool textured = (b >> 31u) != 0u;
        layer = textured ? float((hsl >> 7) | int((c >> 5u & 1u) << 9u)) : -1.0;
        if (textured) {
            shade = vec3(float(hsl & 127) / 128.0);
        } else {
            vec3 tinted = sceneHsl(hsl);
            shade = pow(max(hslToRgb(tinted), vec3(0.0)), vec3(u_brightness));
            if (!sceneryPacked) {
                ivec3 parts = ivec3(tinted);
                hslScreen = vec2(float((parts.x << 10) | (parts.y << 7) | parts.z), 1.0) * gl_Position.w;
            }
        }
        uv = 16.0 - vec2(((a >> 11u) & 63u) | ((c & 31u) << 6u), a & 2047u) / 64.0;
    }
    alphaCutOff = 0.5;
    if (layer >= 0.0) {
        int textureIndex = int(layer);
        vec4 rates = textureScrolls[textureIndex / 2];
        vec2 scroll = textureIndex % 2 == 0 ? rates.xy : rates.zw;
        if (any(notEqual(scroll, vec2(0.0)))) alphaCutOff = 0.1;
        uv += scroll * texturePhase;
    }
}`;

const FRAGMENT = `#version 300 es
precision highp int;
precision mediump float;
centroid in highp vec2 hslScreen;
uniform bool smoothTerrain;
in vec3 shade;
in vec2 uv;
flat in float layer;
flat in float opacity;
flat in float alphaCutOff;
uniform highp sampler2DArray textures;
uniform highp sampler2DArray foliageTextures;
uniform float foliageLayer;
uniform int actorAlphaPass;
uniform float u_colorBanding;
uniform highp float u_brightness;
out vec4 pixel;
${HSL_TO_RGB}

void main() {
    vec2 uvDx = dFdx(uv), uvDy = dFdy(uv);
    if (opacity <= 0.0 || (actorAlphaPass == 1 && opacity < 1.0) ||
        (actorAlphaPass == 2 && opacity >= 1.0)) discard;
    float banding = max(u_colorBanding, 1.0);
    if (layer < 0.0) {
        if (actorAlphaPass == 3 && opacity < 0.01) discard;
        vec3 rgb = shade;
        if (hslScreen.x >= 0.0) {
            if (!smoothTerrain) rgb = pow(max(hslToRgb(unpackHsl(int(hslScreen.x / hslScreen.y + 0.02))), vec3(0.0)), vec3(u_brightness));
        }
        pixel = vec4(round(rgb * banding) / banding, opacity);
    } else {
        // Keep the original UV gradients on both sides of material boundaries.
        vec4 texel = layer == foliageLayer
            ? textureGrad(foliageTextures, vec3(uv, layer), uvDx, uvDy)
            : textureGrad(textures, vec3(uv, layer), uvDx, uvDy);
        if (texel.a < (actorAlphaPass == 3 ? alphaCutOff : 0.5)) discard;
        vec3 paletteColor = round(shade * banding) / banding;
        vec3 texelRgb = pow(max(texel.rgb / texel.a, vec3(0.0)), vec3(u_brightness));
        pixel = vec4(texelRgb * paletteColor, actorAlphaPass == 3 ? texel.a * opacity : opacity);
    }
}`;

const FRAME_VERTEX = `#version 300 es
void main() {
    vec2 corner = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}`;

const FRAME_FRAGMENT = `#version 300 es
precision highp float;
uniform highp sampler2D u_frame;
out vec4 pixel;
void main() {
    pixel = texelFetch(u_frame, ivec2(gl_FragCoord.xy), 0);
}`;

export function makeSceneProgram(gl, supportsMultiDraw) {
    const vertex = supportsMultiDraw ? VERTEX.replace("#version 300 es", "#version 300 es\n#define MULTI_DRAW") : VERTEX;
    return makeProgram(gl, vertex);
}

export function makeFrameProgram(gl) {
    return makeProgram(gl, FRAME_VERTEX, FRAME_FRAGMENT, "frame presentation");
}

export function makeProgram(gl, vertex = VERTEX, fragment = FRAGMENT, label = "terrain") {
    const program = gl.createProgram();
    try {
        for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
                gl.deleteShader(shader);
                throw new Error(`WebGL could not compile the ${label} shader.`);
            }
            gl.attachShader(program, shader);
            gl.deleteShader(shader);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`WebGL could not link the ${label} shader.`);
        return program;
    } catch (error) {
        gl.deleteProgram(program);
        throw error;
    }
}
