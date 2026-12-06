import { actorGeometry } from "../../scene_geometry.js";

// The interleaved actor format stores three nine-float vertices per face.
const FACE_STRIDE = 27;

export function getModelFacesFiltered(meshes, restMeshes, transparentTextures) {
    const opaque = [], alpha = [];
    let offset = 0;
    for (const [part, mesh] of meshes.entries()) {
        const rest = restMeshes[part];
        for (let face = 0; face < mesh.faces.length / 4; face++) {
            if (mesh.hiddenFaces?.[face]) continue;
            const source = offset;
            offset += FACE_STRIDE;
            const opacity = mesh.faceOpacities?.[face] ?? 255;
            if (opacity === 0) continue;
            const texture = rest.materials?.[face]?.[0];
            if (opacity < 255 || transparentTextures?.has(texture)) {
                const priority = rest.faceRenderLayers?.[face] ?? rest.renderLayer ??
                    rest.facePriorities?.[face] ?? rest.priority ?? 0;
                alpha.push({source, priority});
            } else {
                opaque.push(source);
            }
        }
    }
    alpha.sort((a, b) => a.priority - b.priority);
    return {opaque, alpha};
}

export function buildNpcGeometry(meshes, scale, options, transparentTextures) {
    const geometry = actorGeometry(meshes, scale, undefined, options);
    const {opaque, alpha} = getModelFacesFiltered(meshes, options.restMeshes ?? meshes, transparentTextures);
    const opaqueEnd = opaque.length * FACE_STRIDE;
    if (!alpha.length && opaqueEnd === geometry.length) return {geometry, opaqueEnd};
    const ordered = new Float32Array(opaqueEnd + alpha.length * FACE_STRIDE);
    let dest = 0;
    function copy(source) {
        ordered.set(geometry.subarray(source, source + FACE_STRIDE), dest);
        dest += FACE_STRIDE;
    }
    for (const source of opaque) copy(source);
    for (const {source} of alpha) copy(source);
    return {geometry: ordered, opaqueEnd};
}
