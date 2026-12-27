import { SceneBuffer } from "../buffer/SceneBuffer.js";

// The scene places this native lit model at the centre of the stack's tile.
export function buildGroundItemGeometry(model, transparentTextures) {
    const opaque = [], alpha = [], textureIds = new Set();
    new SceneBuffer(transparentTextures).addModelVertices(model, 4096, -192, 4096, opaque, alpha, textureIds);
    const geometry = new Float32Array(opaque.length + alpha.length);
    geometry.set(opaque);
    geometry.set(alpha, opaque.length);
    return {geometry, opaqueEnd: opaque.length, textureIds};
}
