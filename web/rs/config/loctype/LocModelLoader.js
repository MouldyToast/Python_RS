import { copyAnimated, groupLabels } from "../../model/ModelAnimation.js";
import { animateFrame } from "../../model/seq/FrameInterpolation.js";
import { Model } from "../../model/Model.js";
import { ModelData } from "../../model/ModelData.js";

export class LocModelLoader {
    constructor(modelLoader, animationLoaders = {}) {
        Object.assign(this, animationLoaders);
        this.modelLoader = modelLoader;
        this.modelDataCache = new Map();
        this.probeLayer = "model";
        this.entityCache = new Map();
        this.modelCache = new Map();
        this.animationBases = new WeakMap();
    }

    // Exported meshes are synchronous. Cache archives may have to fetch a
    // sparse group first. Both enter the same preparation and placement path.
    getModelData(id, mirrored = false) {
        const key = mirrored ? id + 0x10000 : id;
        const probe = globalThis.sceneProbe;
        probe?.group?.(this, key);
        const end = probe?.span("modelLookup");
        const cached = this.modelDataCache.get(key);
        if (cached) {
            end?.();
            return cached;
        }
        const remember = model => {
            if (!model) return;
            if (mirrored) {
                // A reader may hand the same decoded object to another consumer.
                model = ModelData.copyFrom(model, false, false, true, true);
                model.mirror();
            }
            this.modelDataCache.set(key, model);
            probe?.peak("model.retained", this.modelDataCache.size);
            return model;
        };
        const model = this.modelLoader.getModel(id);
        if (model?.then) return model.then(remember).finally(end);
        end?.();
        return remember(model);
    }

    getLocModelData(locType, type, rotation) {
        const ids = locType.models?.[type];
        if (!ids?.length) return;
        const mirrored = locType.isRotated || (type === 2 && rotation > 3);
        const parts = ids.map(id => this.getModelData(id, mirrored));
        if (parts.some(part => part?.then)) {
            // Issue every read, but never let another part populate the cache
            // after a failed attempt has released its loaders.
            return Promise.allSettled(parts).then(results => {
                const error = results.find(result => result.status === "rejected");
                if (error) throw error.reason;
                return this.transformLocModelData(results.map(r => r.value), locType, type, rotation);
            });
        }
        return this.transformLocModelData(parts, locType, type, rotation);
    }

    transformLocModelData(parts, locType, type, rotation) {
        if (parts.some(part => !part)) return;
        const end = locType.mergeNormals && globalThis.sceneProbe?.span("mergeModelPrep");
        const source = parts.length === 1 ? parts[0] : ModelData.merge(parts, parts.length);
        const resize = locType.resize?.some(value => value !== 128);
        const offset = locType.offset?.some(value => value !== 0);
        const model = ModelData.copyFrom(source, true, rotation === 0 && !resize && !offset,
            !locType.recolor?.length, false);
        const diagonalDecoration = type === 4 && rotation > 3;
        if (diagonalDecoration) {
            model.rotate(256);
            model.translate(45, 0, -45);
        }
        rotation &= 3;
        model.hdUvOrientation = rotation * 512 + (diagonalDecoration ? 256 : 0);
        if (rotation === 1) model.rotate90();
        if (rotation === 2) model.rotate180();
        if (rotation === 3) model.rotate270();
        for (const [from, to] of locType.recolor ?? []) model.recolor(from, to);
        for (const [from, to] of locType.retexture ?? []) model.retexture(from, to);
        if (resize) model.resize(...locType.resize);
        if (offset) model.translate(...locType.offset);
        if (end) end();
        return model;
    }

    // A hit on a prepared entity bypasses the decoded lookup entirely.
    // Still attribute the first use of each underlying ID in the worker probe.
    cachedModel(cache, key, locType, type, rotation) {
        const probe = globalThis.sceneProbe;
        const end = probe?.span("modelLookup");
        const model = cache.get(key);
        end?.();
        if (probe && model) {
            const mirrored = locType.isRotated || (type === 2 && rotation > 3);
            probe.count(cache === this.modelCache ? "model.animatedHit" : "model.entityHit");
            for (const id of locType.models[type]) probe.modelReuse?.(this, mirrored ? id + 0x10000 : id);
        }
        return model;
    }

    getModel(locType, type, rotation, contourGroundInfo) {
        const key = (locType.id * 64 + type) * 8 + rotation;
        const cached = this.cachedModel(this.entityCache, key, locType, type, rotation);
        const place = model => {
            const end = locType.mergeNormals && globalThis.sceneProbe?.span("mergeModelPrep");
            const placed = this.placeModel(model, locType, contourGroundInfo);
            if (end) end();
            return placed;
        };
        if (cached) return place(cached);
        const prepare = data => {
            if (!data) return;
            const model = this.buildModel(data, locType, type, rotation);
            if (locType.id !== undefined) this.entityCache.set(key, model);
            return place(model);
        };
        const data = this.getLocModelData(locType, type, rotation);
        return data?.then ? data.then(prepare) : prepare(data);
    }

    placeModel(model, locType, contourGroundInfo) {
        if (model instanceof ModelData) model = model.copy();
        if (locType.contourGroundType && contourGroundInfo) {
            const {heightMap, heightMapAbove, entityX, entityY, entityZ} = contourGroundInfo;
            model = model.contourGround(locType.contourGroundType, locType.contourGroundParam,
                heightMap, heightMapAbove, entityX, entityY, entityZ);
        }
        return model;
    }

    async getModelAnimated(locType, type, rotation, seqId, frame, contourGroundInfo, animation = {}) {
        const key = (locType.id * 64 + type) * 8 + rotation;
        let model = this.cachedModel(this.modelCache, key, locType, type, rotation);
        if (!model) {
            const data = await this.getLocModelData(locType, type, rotation);
            if (!data) return;
            model = Model.copyAnimated(data.light(64 + (locType.ambient ?? 0),
                768 + (locType.contrast ?? 0), -50, -10, -50));
            this.modelCache.set(key, model);
        }
        if (seqId !== -1 && frame !== -1) {
            const sequence = await this.seqTypeLoader.get(seqId);
            if (!sequence) return;
            model = await this.transformModel(model, sequence, frame, rotation, animation);
        }
        if (type === 10 && rotation > 3) {
            model = Model.copyAnimated(model);
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        return this.placeModel(model, locType, contourGroundInfo);
    }

    async transformModel(base, sequence, frameIndex, rotation, {blend = 0, nextFrame, fractional = false}) {
        const skeletal = sequence.skeletalId >= 0;
        const frame = skeletal
            ? (await this.skeletalSeqLoader.load(sequence.skeletalId))?.frameAt(frameIndex)
            : await this.seqFrameLoader.load(sequence.frameIds[frameIndex]);
        if (!frame) return Model.copyAnimated(base);
        const turn = rotation & 3;
        // A cached base is keyed by orientation. Prepare the inverse-rotated
        // animation groups once, then copy their coordinates for each frame.
        let animationBase = this.animationBases.get(base);
        if (!animationBase) {
            const bind = Model.copyAnimated(base);
            if (turn) bind.rotate((4 - turn) * 512);
            const vertices = new Float64Array(bind.verticesCount * 3);
            for (let i = 0; i < bind.verticesCount; i++) {
                vertices.set([bind.verticesX[i], bind.verticesY[i], bind.verticesZ[i]], i * 3);
            }
            const faces = new Int32Array(bind.faceCount * 4);
            for (let i = 0; i < bind.faceCount; i++) faces[i * 4 + 3] = bind.faceColors[i];
            const boneWeights = bind.animMayaGroups?.map((bones, i) =>
                Array.from(bones ?? [], (bone, j) => [bone, bind.animMayaScales[i][j]]));
            const mesh = {vertices, faces, boneWeights, faceAlphas: Array.from(bind.faceAlphas ?? [], a => a & 255)};
            animationBase = {mesh, vertexLabels: groupLabels(bind.vertexSkins), faceLabels: groupLabels(bind.faceSkins)};
            this.animationBases.set(base, animationBase);
        }
        // Instance draws keep floating-point positions through upload. Skeletal
        // animation still uses the existing bone transform and rounding path.
        const floatPose = fractional && !skeletal;
        const pose = copyAnimated(animationBase, floatPose);
        if (skeletal) pose.animateSkeletal(frame);
        else {
            const next = blend > 0 ? await this.seqFrameLoader.load(sequence.frameIds[nextFrame]) : undefined;
            animateFrame(pose, frame, next, blend);
        }
        const posed = pose.finish();
        const model = Model.copyAnimated(base, floatPose);
        for (let i = 0; i < model.verticesCount; i++) {
            model.verticesX[i] = skeletal ? Math.round(posed.vertices[i * 3]) : posed.vertices[i * 3];
            model.verticesY[i] = skeletal ? -Math.round(-posed.vertices[i * 3 + 1]) : posed.vertices[i * 3 + 1];
            model.verticesZ[i] = skeletal ? -Math.round(-posed.vertices[i * 3 + 2]) : posed.vertices[i * 3 + 2];
        }
        if (pose.faceAlphas.length) model.faceAlphas = Int8Array.from(pose.faceAlphas);
        if (posed.faces !== animationBase.mesh.faces) {
            model.faceColors = model.faceColors.slice();
            for (const field of ["faceColors1","faceColors2","faceColors3"]) model[field] = model[field].slice();
            for (let i = 0; i < model.faceCount; i++) {
                const color = model.faceColors[i] = posed.faces[i * 4 + 3];
                if ((model.faceTextures?.[i] ?? -1) !== -1 || model.faceColors3[i] === -2) continue;
                const fields = model.faceColors3[i] === -1 ? ["faceColors1"] : ["faceColors1","faceColors2","faceColors3"];
                for (const field of fields) {
                    const light = model[field][i] >> 17;
                    model[field][i] = (light << 17) | (color & 0xff80) |
                        Math.max(2, Math.min(126, ((color & 127) * light) >> 7));
                }
            }
        }
        if (turn) model.rotate(turn * 512);
        return model;
    }

    clearCache() {
        this.modelDataCache.clear();
        this.entityCache.clear();
        this.modelCache.clear();
        this.animationBases = new WeakMap();
    }

    buildModel(model, locType, type, rotation) {
        if (type === 10 && rotation > 3) {
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        const ambient = 64 + (locType.ambient ?? 0);
        const contrast = 768 + (locType.contrast ?? 0);
        if (locType.mergeNormals) {
            model.ambient = ambient;
            model.contrast = contrast;
            const end = globalThis.sceneProbe?.span("mergeModelPrep");
            model.calculateVertexNormals();
            end?.();
            return model;
        }
        return model.light(ambient, contrast, -50, -10, -50);
    }
}
