import { animationModel, copyAnimated } from "../../rs/model/ModelAnimation.js";
import { animateFrame } from "../../rs/model/seq/FrameInterpolation.js";
import { decodeSeqFrame } from "../../rs/model/seq/SeqFrameLoader.js";
import { SkeletalSeq } from "../../rs/model/skeletal/SkeletalSeq.js";
import { buildNpcGeometry } from "../buffer/SceneBuffer.js";

// Cache archive requests per worker so different NPC appearances can share frames.
function archiveLoader(directory, capacity, decode) {
    const entries = new Map();
    return id => {
        let request = entries.get(id);
        if (!request) {
            request = fetch(`/scene/player/${directory}/${id}.json`).then(async response => {
                if (!response.ok) throw new Error(`Missing ${directory} archive ${id}`);
                return decode(await response.json());
            }).catch(error => {
                if (entries.get(id) === request) entries.delete(id);
                throw error;
            });
        }
        entries.delete(id);
        entries.set(id, request);
        if (entries.size > capacity) entries.delete(entries.keys().next().value);
        return request;
    };
}

export class DynamicNpcAnimLoader {
    constructor(native, transparentTextures) {
        this.transparentTextures = transparentTextures;
        this.native = native;
    }
    frames = archiveLoader("frames", 128, record => record);
    skeletal = archiveLoader("skeletal", 48, record => new SkeletalSeq(record));

    async loadSequenceFrame(frameId, skeletalId) {
        if (skeletalId != null) {
            const seq = await (this.native?.skeletalSeqLoader.load(skeletalId) ?? this.skeletal(skeletalId));
            const skeletal = seq?.frameAt(frameId);
            if (skeletal) return { skeletal };
        } else {
            const frame = this.native ? await this.native.seqFrameLoader.load(frameId)
                : decodeSeqFrame(await this.frames(frameId >>> 16), frameId);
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
