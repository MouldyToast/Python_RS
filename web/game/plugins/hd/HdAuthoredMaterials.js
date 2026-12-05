// Table profile 1963 from TSPS hdFaceOverrides. Box projection follows 117 HD.
// See LICENSE-117HD.txt and textures/CREDITS.txt.
const TABLE_LOCS = new Set([24277, 24278, 24279]);
const MATERIAL_TEXTURES = ["carpet.jpg", "carpet_n.png", "wood_grain_3.jpg", "wood_grain_3_n.png"];
const ANGLE = Math.PI / 1024;
const CARPET = -2;
const WOOD_GRAIN_3 = -3;

export function hasHdLocMaterial(id) {
    return TABLE_LOCS.has(id);
}

export function tableFaceMaterial(sourceHsl) {
    return (sourceHsl >> 10 & 63) === 9 ? WOOD_GRAIN_3 : CARPET;
}

export function boxFaceUvs(points, face, origin, orientation, mirrored, material) {
    const radians = (orientation & 3) * Math.PI / 2;
    const sin = Math.sin(radians), cos = Math.cos(radians);
    const projected = face.map(index => {
        const x = points[index] - origin[0];
        const y = origin[1] - points[index + 1];
        const z = points[index + 2] - origin[2];
        return [(x * cos - z * sin + 0.5) * 2, (y + 0.5) * 2, (x * sin + z * cos + 0.5) * 2];
    });
    const [a, b, c] = mirrored ? [projected[2], projected[1], projected[0]] : projected;
    const ab = b.map((value, i) => value - a[i]), ac = c.map((value, i) => value - a[i]);
    const [nx, ny, nz] = [ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0]];
    const [x, y, z] = [Math.abs(nx), Math.abs(ny), Math.abs(nz)];
    const [uAxis, vAxis, sign] = x > y && x > z ? [2, 1, -Math.sign(nx)] :
        y > x && y > z ? [0, 2, -Math.sign(ny)] : [0, 1, Math.sign(nz)];
    const angle = (material === WOOD_GRAIN_3 ? 512 : 313) * ANGLE;
    const uvSin = Math.sin(angle), uvCos = Math.cos(angle);
    return projected.map(point => {
        const u = point[uAxis] * sign - 0.5, v = point[vAxis] - 0.5;
        return [u * uvCos - v * uvSin + 0.5, u * uvSin + v * uvCos + 0.5];
    });
}

export function createHdTextureArray(gl) {
    const texture = gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 9, gl.RGBA8, 256, 256, MATERIAL_TEXTURES.length);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.activeTexture(gl.TEXTURE0);
    return texture;
}

export async function loadHdTextures(gl, texture, signal, isActive) {
    const images = await Promise.allSettled(MATERIAL_TEXTURES.map(async name => {
        const response = await fetch(`/game/plugins/hd/textures/${name}`, { signal });
        if (!response.ok) throw new Error(`HD material image unavailable: ${name}`);
        return createImageBitmap(await response.blob(), { colorSpaceConversion: "none" });
    }));
    try {
        if (!isActive()) return false;
        const failure = images.find(result => result.status === "rejected");
        if (failure) throw failure.reason;
        gl.activeTexture(gl.TEXTURE1);
        try {
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
            for (const [layer, { value }] of images.entries()) {
                gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer, 256, 256, 1, gl.RGBA, gl.UNSIGNED_BYTE, value);
            }
            gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
        } finally {
            gl.activeTexture(gl.TEXTURE0);
        }
        return true;
    } finally {
        for (const result of images) if (result.status === "fulfilled") result.value.close();
    }
}

// Face normals, tangent-space normal maps and Phong highlights follow TSPS hd-lighting.glsl.
export const HD_SCENERY_LIGHTING = `
uniform highp sampler2DArray hdMaterials;
uniform bool hdMaterialsReady;
uniform vec3 eyePosition;
in highp vec3 worldPosition;

vec3 shadeHdScenery(float material, vec2 uv, vec3 tint) {
    float layer = (-material - 2.0) * 2.0;
    vec3 dx = dFdx(worldPosition), dy = dFdy(worldPosition);
    vec2 ux = dFdx(uv), uy = dFdy(uv);
    vec3 viewDir = normalize(eyePosition - worldPosition);
    vec3 normal = normalize(cross(dx, dy));
    if (dot(normal, viewDir) < 0.0) normal = -normal;
    float determinant = ux.x * uy.y - ux.y * uy.x;
    if (abs(determinant) >= 1e-8) {
        vec3 tangent = (dx * uy.y - dy * ux.y) / determinant;
        vec3 bitangent = (dy * ux.x - dx * uy.x) / determinant;
        tangent -= normal * dot(normal, tangent);
        bitangent -= normal * dot(normal, bitangent);
        if (min(dot(tangent, tangent), dot(bitangent, bitangent)) >= 1e-10) {
            vec3 detail = textureGrad(hdMaterials, vec3(uv, layer + 1.0), ux, uy).xyz;
            detail.xy = detail.xy * 2.0 - 1.0;
            normal = normalize(normalize(tangent) * detail.x + normalize(bitangent) * detail.y + normal * detail.z);
        }
    }
    vec3 albedo = textureGrad(hdMaterials, vec3(uv, layer), ux, uy).rgb;
    // TSPS overworld ambient and directional coefficients, in Y-up coordinates.
    const vec3 ambient = vec3(0.592157, 0.729412, 1.0) * (0.75 * 0.74);
    const vec3 directional = vec3(2.8 * 0.9);
    const float pitch = radians(128.0);
    const float yaw = radians(55.0);
    const vec3 light = vec3(cos(pitch) * sin(yaw), sin(pitch), cos(pitch) * cos(yaw));
    float diffuse = max(dot(normal, light), 0.0);
    vec3 color = pow(max(albedo * tint, vec3(0.0)), vec3(2.2)) * (ambient + directional * diffuse);
    if (material == -3.0 && diffuse > 0.0) {
        color += directional * 0.3 * pow(max(dot(viewDir, reflect(-light, normal)), 0.0), 25.0);
    }
    return pow(max(color, vec3(0.0)), vec3(1.0 / 2.2));
}
`;
