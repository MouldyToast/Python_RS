import { renderMesh } from "../../rs/model/ModelData.js";
import { animationModel, copyAnimated } from "../../rs/model/ModelAnimation.js";
import { animateFrame } from "../../rs/model/seq/FrameInterpolation.js";

const FISHING_CAPE_SPOT_ANIMATION = 819;

export class GfxCache {
    constructor(factory) {
        this.types = factory.getSpotAnimTypeLoader();
        this.models = factory.getModelLoader();
        this.sequences = factory.getSeqTypeLoader();
        this.frames = factory.getSeqFrameLoader();
        this.skeletal = factory.getSkeletalSeqLoader();
    }

    async load(id) {
        const type = await this.types.get(id);
        if (type?.modelId === undefined) return;
        const model = await this.models.getModel(type.modelId);
        if (!model) return;
        for (const [from, to] of type.recolor ?? []) model.recolor(from, to);
        for (const [from, to] of type.retexture ?? []) model.retexture(from, to);
        const rest = renderMesh(model, true);
        if (id === FISHING_CAPE_SPOT_ANIMATION) {
            // The water lies on the terrain. Classify it once in the unposed mesh.
            const layers = new Uint8Array(model.faceCount);
            if (model.faceRenderPriorities) layers.set(model.faceRenderPriorities);
            for (let i = 0; i < model.faceCount; i++) {
                if (!model.verticesY[model.indices1[i]] && !model.verticesY[model.indices2[i]] &&
                    !model.verticesY[model.indices3[i]]) layers[i] = 1;
            }
            rest.faceRenderLayers = layers;
        }
        const base = animationModel(rest);
        const sequence = await this.sequences.get(type.sequenceId);
        const skeletal = sequence?.skeletalId >= 0 && await this.skeletal.load(sequence.skeletalId);
        const durations = skeletal ? Array(sequence.skeletalDuration).fill(1) :
            sequence?.frameLengths?.map(length => Math.max(1, length)) ?? [1];
        const poses = await Promise.all(durations.map(async (_, index) => {
            const pose = copyAnimated(base, false);
            const frame = sequence?.frameIds && await this.frames.load(sequence.frameIds[index]);
            if (skeletal) {
                const sample = skeletal.frameAt(index);
                if (sample) pose.animateSkeletal(sample);
            } else if (frame) animateFrame(pose, frame);
            const mesh = pose.finish();
            const turns = Math.floor(type.orientation / 90) & 3;
            for (let i = 0; i < mesh.vertices.length; i += 3) {
                const x = Math.trunc(mesh.vertices[i] * type.widthScale / 128);
                const z = Math.trunc(mesh.vertices[i + 2] * type.widthScale / 128);
                mesh.vertices[i + 1] = Math.trunc(mesh.vertices[i + 1] * type.heightScale / 128);
                mesh.vertices[i] = [x, z, -x, -z][turns];
                mesh.vertices[i + 2] = [z, -x, -z, x][turns];
            }
            return mesh;
        }));
        return { rest, poses, durations, ambient: type.ambient, contrast: type.contrast };
    }
}
