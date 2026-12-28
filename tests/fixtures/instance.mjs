import { applyQueuedMap, takePreparedQueuedMap } from "../../web/render/render/streaming.js";

// Use the real frame queue and WebGLMapSquare. Record texture lifetimes without a GPU.
export function instanceHost(queueLoad, renderer = {}) {
    const released = [];
    const uploadHost = {
        mapsToLoad: [],
        gl: {createTexture: () => ({}), deleteTexture: texture => released.push(texture),
            activeTexture() {}, bindTexture() {}, texParameteri() {}, texImage3D() {}},
        scheduleDraw() {
            const next = takePreparedQueuedMap(this);
            if (next) applyQueuedMap(next);
        },
    };
    renderer.getPlayerRawPlane = () => 1;
    return {workerPool: {queueLoad}, uploadHost, released, renderer, layers: new Map(),
        uploadMaterials() {}, scheduleDraw() {}};
}

export function instanceProduct(baseX = 3176, baseZ = 3176) {
    return {source: {baseX, baseZ, size: 104, square: [baseX >> 6, baseZ >> 6]},
        data: {textures: [], animatedLocations: [], heightMapTextureData: new Int16Array(104 * 104 * 8)}};
}
