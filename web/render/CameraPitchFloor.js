// Whole-cycle integration follows TSPS CameraPitchFloor. Rev243 keeps the
// minimum in 14-bit angles times 256, separately from the requested pitch.
import { pitchRadians } from "../game/CameraViewport.js";
import { resolveHeightSamplePlaneForLocal } from "../game/scene/PlaneResolver.js";
import { tileSurfaceFaces } from "../game/scene/TileSurface.js";
import { Scene } from "../rs/scene/Scene.js";

// df.av/ae and aan.ae. Inset vertices can inherit the height of a different
// point, so use the same topology and height samples as SceneTileModel.
function triangleHeight(faces, u, v, sw, se, nw, ne) {
    const sample = ([x, z]) => (sw * (1 - x) + se * x) * (1 - z) + (nw * (1 - x) + ne * x) * z;
    const f = Math.fround;
    for (const {corners: [[x0, z0], [x1, z1], [x2, z2]], samples} of faces) {
        const area = (x0 - x2) * (z1 - z2) + (z0 - z2) * (x2 - x1);
        if (!area) continue;
        const a = f(((v - z2) * (x2 - x1) + (u - x2) * (z1 - z2)) / area);
        const b = f(((u - x2) * (z2 - z0) + (x0 - x2) * (v - z2)) / area);
        const c = f(f(1 - a) - b);
        if (a >= 0 && b >= 0 && c >= 0) {
            // aan.ae accumulates floats in C, A, B order before the int cast.
            const ca = f(f(sample(samples[2]) * c) + f(sample(samples[0]) * a));
            return Math.trunc(f(ca + f(sample(samples[1]) * b)));
        }
    }
}

// in.cu -> df.an samples the visible surface only at the centre. df.xl
// shifts signed, positive-down heights twice when there is no triangle.
function centreHeight(data, index, stride, kind, dx, dz) {
    const units = Scene.UNITS_TILE_HEIGHT_BASIS;
    const sw = data[index] * units, se = data[index + 1] * units;
    const nw = data[index + stride] * units, ne = data[index + stride + 1] * units;
    const faces = tileSurfaceFaces(kind);
    if (faces) {
        const height = triangleHeight(faces, dx / 128, dz / 128, sw, se, nw, ne);
        if (height !== undefined) return height;
    }
    const south = (-sw * (128 - dx) - se * dx) >> 7;
    const north = (-nw * (128 - dx) - ne * dx) >> 7;
    return -((south * (128 - dz) + north * dz) >> 7);
}

export function terrainRise({root, plane, baseX, baseZ, locTypes}, fineX, fineZ) {
    const x = fineX >> 7, z = fineZ >> 7;
    const instance = root.get("instance");
    const localX = x - (instance?.x ?? baseX);
    const localZ = z - (instance?.z ?? baseZ);
    if (localX < 4 || localX >= 100 || localZ < 4 || localZ >= 100) return 0;

    const key = instance ? "instance" : `${x >> 6},${z >> 6}`;
    const centre = root.get(key);
    if (!centre?.heightMapTextureData?.length) return 0;
    const size = centre.size ?? Scene.MAP_SQUARE_SIZE;
    const border = instance ? 0 : Scene.MAP_SQUARE_BORDER_SIZE;
    const stride = size + 2 * border, area = stride * stride;
    const tx = x - centre.x, tz = z - centre.z;
    const level = resolveHeightSamplePlaneForLocal(centre, plane, tx, tz);
    const at = (tz + border) * stride + tx + border;
    const data = centre.heightMapTextureData;
    const kind = data[(Scene.MAX_LEVELS + plane) * area + at];
    let height = centreHeight(data, level * area + at, stride, kind, fineX & 127, fineZ & 127);
    const locs = centre.getLocTypeRotsAtLocal?.(plane, tx, tz);
    const floor = locs?.findIndex(packed => (packed & 63) === 22);
    if (floor >= 0) {
        const id = centre.getLocIdsAtLocal(plane, tx, tz)[floor];
        height += locTypes.load(id)?.thickness ?? 0;
    }

    // client scans raw corners across the root scene even aboard a vessel.
    // Each column has its own bridge bit, including across square seams.
    let highest = height;
    for (let i = x - 4; i <= x + 4; i++) {
        for (let j = z - 4; j <= z + 4; j++) {
            const square = i >= centre.x && i < centre.x + size && j >= centre.z && j < centre.z + size
                ? centre : root.get(`${i >> 6},${j >> 6}`);
            if (!square?.heightMapTextureData?.length) continue;
            const u = i - square.x, v = j - square.z;
            const layer = resolveHeightSamplePlaneForLocal(square, plane, u, v);
            const index = layer * area + (v + border) * stride + u + border;
            highest = Math.max(highest, square.heightMapTextureData[index] * Scene.UNITS_TILE_HEIGHT_BASIS);
        }
    }
    return highest - height;
}

export function followPitch(host, orbit, cycles, terrain) {
    let pressure = host.cameraPitchPressure ?? 0;
    if (cycles > 0 && terrain) {
        const rise = terrainRise(terrain, host.followCamFocalXSub, host.followCamFocalZSub);
        // The injected client.px replaces the stock target for the pitch
        // relaxer. Its upper terrain limit stays at 3064 even in that mode.
        const target = Math.min(3064 * 256, orbit.relaxed ? rise * 1024 : Math.max(1024 * 256, rise * 1536));
        for (let i = 0; i < cycles; i++) {
            pressure += Math.trunc((target - pressure) / (target > pressure ? 24 : 80));
        }
        host.cameraPitchPressure = pressure;
    }
    return Math.max(orbit.pitch, pitchRadians(pressure >> 8));
}
