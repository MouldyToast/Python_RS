import { SceneBuffer } from "../buffer/SceneBuffer.js";

// The scene places this native lit model at the centre of the stack's tile.
export function buildGroundItemGeometry(model, transparentTextures) {
    const opaque = [], alpha = [], textureIds = new Set();
    const biases = model.faceBias && {opaque: [], alpha: []};
    new SceneBuffer(transparentTextures).addModelVertices(model, 4096, -192, 4096, opaque, alpha, textureIds, false, biases);
    const geometry = new Float32Array(opaque.length + alpha.length);
    geometry.set(opaque);
    geometry.set(alpha, opaque.length);
    const faceBias = biases && Int8Array.from(biases.opaque.concat(biases.alpha));
    return {geometry, faceBias, opaqueEnd: opaque.length, textureIds};
}
