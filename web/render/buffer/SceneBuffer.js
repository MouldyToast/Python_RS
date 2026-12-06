import { newDrawRange } from "../DrawRange.js";
import { actorGeometry } from "../../scene_geometry.js";

// The interleaved actor format stores three nine-float vertices per face.
const FACE_STRIDE = 27;

function getActorFacesFiltered(meshes, restMeshes, transparentTextures) {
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
    const {opaque, alpha} = getActorFacesFiltered(meshes, options.restMeshes ?? meshes, transparentTextures);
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

export function getModelFacesFiltered(model, transparentTextures, transparent) {
    const faces = [];
    for (let face = 0; face < model.faceCount; face++) {
        if (model.faceColors3[face] === -2) continue;
        const transparency = model.faceAlphas?.[face] ?? 0;
        const value = transparency === -1 ? 253 : transparency & 255;
        const texture = model.faceTextures?.[face] ?? -1;
        const translucent = value > 1 || (texture !== -1 && transparentTextures.has(texture));
        if (translucent === transparent) faces.push(face);
    }
    if (transparent) {
        const priority = face => model.faceRenderLayers?.[face] ?? model.faceRenderPriorities?.[face] ?? 0;
        faces.sort((a, b) => priority(a) - priority(b));
    }
    return faces;
}

// Keep the native corner attributes with each span until instance vertex packing.
export class SceneBuffer {
    constructor(transparentTextures) {
        this.transparentTextures = transparentTextures;
        this.indices = [];
        this.models = [];
        this.vertexCount = 0;
    }

    addModelAnimFrame(model, transparent, actorNormals, doubleSided = false) {
        const faces = getModelFacesFiltered(model, this.transparentTextures, transparent);
        const start = this.indices.length;
        if (faces.length) this.models.push({model, faces, vertexOffset: this.vertexCount});
        for (let i = 0; i < faces.length; i++) {
            const vertex = this.vertexCount;
            this.indices.push(vertex, vertex + 1, vertex + 2);
            if (doubleSided) this.indices.push(vertex + 2, vertex + 1, vertex);
            this.vertexCount += 3;
        }
        return newDrawRange(start * Uint32Array.BYTES_PER_ELEMENT, this.indices.length - start);
    }
}
