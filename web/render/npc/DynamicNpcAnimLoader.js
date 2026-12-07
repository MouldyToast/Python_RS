import { animationModel, copyAnimated } from "../../rs/model/ModelAnimation.js";
import { animateFrame } from "../../rs/model/seq/FrameInterpolation.js";
import { buildNpcGeometry } from "../buffer/SceneBuffer.js";

export class DynamicNpcAnimLoader {
    constructor(native, transparentTextures) {
        this.transparentTextures = transparentTextures;
        this.native = native;
    }

    async loadSequenceFrame(frameId, skeletalId) {
        if (skeletalId != null) {
            const seq = await this.native?.skeletalSeqLoader.load(skeletalId);
            const skeletal = seq?.frameAt(frameId);
            if (skeletal) return { skeletal };
        } else {
            const frame = await this.native?.seqFrameLoader.load(frameId);
            if (frame) return { frame };
        }
        throw new Error(`Missing NPC frame ${frameId}`);
    }

    async getFrameGeometry(model, frameId, skeletalId, loaded) {
        const { frame, skeletal } = loaded ?? await this.loadSequenceFrame(frameId, skeletalId);
        model.animationModels ??= model.meshes.map(animationModel);
        const meshes = model.animationModels.map(base => {
            const pose = copyAnimated(base, false);
            if (skeletal) pose.animateSkeletal(skeletal);
            else animateFrame(pose, frame);
            return pose.finish();
        });
        return buildNpcGeometry(meshes, model.scale, { ...model, restMeshes: model.meshes }, this.transparentTextures);
    }
}
