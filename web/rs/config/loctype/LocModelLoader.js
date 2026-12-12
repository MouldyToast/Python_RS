import { copyAnimated, groupLabels } from "../../model/ModelAnimation.js";
import { animateFrame } from "../../model/seq/FrameInterpolation.js";
import { Model } from "../../model/Model.js";
import { ModelData } from "../../model/ModelData.js";
import { sceneryModelLights } from "../../model/SceneryLighting.js";

const DIAGONAL_ROTATION = 46340 / 65536;

function transformVertices(coordinates, type, shape, orientation, mirrored, prepared, oriented) {
    const [scaleX, scaleY, scaleZ] = type.resize;
    const [offsetX, offsetY, offsetZ] = type.offset;
    const points = [];
    for (let i = 0; i < coordinates.length; i += 3) {
        let mx = coordinates[i];
        const my = coordinates[i + 1];
        let mz = coordinates[i + 2];
        if (!prepared && mirrored) mz = -mz;
        if (!prepared && shape >= 6 && shape <= 8) {
            // Diagonal decorations turn and shift before their cardinal rotation.
            [mx, mz] = [
                Math.floor((mx + mz) * DIAGONAL_ROTATION) + 45,
                Math.floor((mz - mx) * DIAGONAL_ROTATION) - 45,
            ];
        }
        switch (prepared && oriented ? 0 : orientation % 4) {
            case 1: [mx, mz] = [mz, -mx]; break;
            case 2: [mx, mz] = [-mx, -mz]; break;
            case 3: [mx, mz] = [-mz, mx]; break;
        }
        const placedY = prepared ? my : Math.trunc(my * scaleY / 128) + offsetY;
        if (!prepared) {
            mx = Math.trunc(mx * scaleX / 128) + offsetX;
            mz = Math.trunc(mz * scaleZ / 128) + offsetZ;
        }
        if (shape === 11) {
            // Diagonal scenery reuses shape 10 models with an extra eighth turn.
            [mx, mz] = [
                Math.floor((mx + mz) * DIAGONAL_ROTATION),
                Math.floor((mz - mx) * DIAGONAL_ROTATION),
            ];
        }
        points.push(mx / 128, -placedY / 128, mz / 128);
    }
    return points;
}

function placeVertices(local, origin) {
    const points = [];
    for (let i = 0; i < local.length; i += 3) {
        points.push(origin[0] + local[i], origin[1] + local[i + 1], origin[2] + local[i + 2]);
    }
    return points;
}

export class LocModelLoader {
    constructor(modelLoader, animationLoaders = {}) {
        Object.assign(this, animationLoaders);
        this.modelLoader = modelLoader;
        this.entityCache = new Map();
        this.modelCache = new Map();
        this.animationBases = new WeakMap();
    }

    // Expanded square inputs carry mesh and type objects instead of cache IDs.
    // Cache the lit rest model before applying position, contours or animation.
    getSceneModel(mesh, type, shape, orientation, origin, shared, pose, modelIndex) {
        const mirrored = type.mirror || (shape === 2 && orientation >= 4);
        const key = (shape << 3) + orientation;
        let variants;
        if (!shared) {
            let types = this.entityCache.get(mesh);
            if (!types) this.entityCache.set(mesh, types = new Map());
            variants = types.get(type);
            if (!variants) types.set(type, variants = new Map());
        }
        let model = variants?.get(key);
        if (!model) {
            const local = transformVertices(mesh.vertices, type, shape, orientation, mirrored);
            const lighting = sceneryModelLights(mesh, local, mirrored, type.ambient, type.contrast, shared);
            model = {local, lighting};
            variants?.set(key, model);
        }
        const restPoints = placeVertices(model.local, origin);
        const points = pose ? placeVertices(transformVertices(pose.vertices[modelIndex], type, shape,
            orientation, mirrored, pose.prepared, pose.oriented), origin) : restPoints;
        return {points, restPoints, mirrored, lighting: model.lighting, local: model.local};
    }

    async getLocModelData(locType, type, rotation, retainParts = false) {
        const ids = locType.models?.[type];
        if (!ids?.length) return;
        const mirrored = locType.isRotated || (type === 2 && rotation > 3);
        const parts = await Promise.all(ids.map(async id => {
            const part = await this.modelLoader.getModel(id);
            if (part && mirrored) part.mirror();
            return part;
        }));
        if (parts.some(part => !part)) return;
        const model = parts.length === 1 ? parts[0] : ModelData.merge(parts, parts.length, retainParts);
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
        if (locType.resize) model.resize(...locType.resize);
        if (locType.offset) model.translate(...locType.offset);
        return model;
    }

    async getModel(locType, type, rotation, contourGroundInfo) {
        const key = (locType.id * 64 + type) * 8 + rotation;
        let model = this.entityCache.get(key);
        if (!model) {
            model = await this.buildModel(locType, type, rotation);
            if (!model) return;
            if (locType.id !== undefined) {
                this.entityCache.set(key, model);
                if (this.entityCache.size > 512) this.entityCache.delete(this.entityCache.keys().next().value);
            }
        }
        if (locType.mergeNormals) {
            model = Object.assign(new ModelData(), model);
            model.faceRenderTypes = model.faceRenderTypes?.slice();
        }
        if (locType.contourGroundType && contourGroundInfo) {
            const {heightMap, heightMapAbove, entityX, entityY, entityZ} = contourGroundInfo;
            model = model.contourGround(locType.contourGroundType, locType.contourGroundParam,
                heightMap, heightMapAbove, entityX, entityY, entityZ);
        }
        return model;
    }

    async getModelAnimated(locType, type, rotation, seqId, frame, contourGroundInfo, blend = 0, nextFrame) {

        const key = (locType.id * 64 + type) * 8 + rotation;
        let model = this.modelCache.get(key);
        if (!model) {
            const data = await this.getLocModelData(locType, type, rotation, true);
            if (!data) return;
            model = Model.copyAnimated(data.light(64 + (locType.ambient ?? 0),
                768 + (locType.contrast ?? 0), -50, -10, -50));
            this.modelCache.set(key, model);
            if (this.modelCache.size > 512) this.modelCache.delete(this.modelCache.keys().next().value);
        }
        if (seqId !== -1 && frame !== -1) {
            const sequence = await this.seqTypeLoader.get(seqId);
            if (!sequence) return;
            model = await this.transformModel(model, sequence, frame, rotation, blend, nextFrame);
        }
        if (type === 10 && rotation > 3) {
            model = Model.copyAnimated(model);
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        if (locType.contourGroundType && contourGroundInfo) {
            const {heightMap, heightMapAbove, entityX, entityY, entityZ} = contourGroundInfo;
            model = model.contourGround(locType.contourGroundType, locType.contourGroundParam,
                heightMap, heightMapAbove, entityX, entityY, entityZ);
        }
        return model;
    }

    async transformModel(base, sequence, frameIndex, rotation, blend, nextFrame) {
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
        const pose = copyAnimated(animationBase, false);
        if (skeletal) pose.animateSkeletal(frame);
        else {
            const next = blend > 0 ? await this.seqFrameLoader.load(sequence.frameIds[nextFrame]) : undefined;
            animateFrame(pose, frame, next, blend);
        }
        const posed = pose.finish();
        const model = Model.copyAnimated(base);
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
        this.entityCache.clear();
        this.modelCache.clear();
        this.animationBases = new WeakMap();
    }

    async buildModel(locType, type, rotation) {
        const model = await this.getLocModelData(locType, type, rotation);
        if (model && type === 10 && rotation > 3) {
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        if (!model) return;
        const ambient = 64 + (locType.ambient ?? 0);
        const contrast = 768 + (locType.contrast ?? 0);
        if (locType.mergeNormals) {
            model.ambient = ambient;
            model.contrast = contrast;
            model.calculateVertexNormals();
            return model;
        }
        return model.light(ambient, contrast, -50, -10, -50);
    }
}
