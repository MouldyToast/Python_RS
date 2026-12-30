// DAT2 model decode and merge from TSPS 50f1ef1. See web/LICENSE-cache-model-reader.
import { Int32IndexMap } from "../../common/utils/Int32IndexMap.js";
import { ByteBuffer } from "../io/ByteBuffer.js";

import { Model } from "./Model.js";
import { computeTextureCoords } from "./TextureMapper.js";

// Revision 243 eb.ag / eb.iz. Older records end directly at the footer.
// Keep the signed values separate from face render priorities (fq.cz).
function readFaceBias(buffer, count, footer) {
    if (buffer.offset === footer || buffer.readUnsignedByte() !== 1) return;
    if (buffer.offset + count !== footer) throw new RangeError("Invalid model face bias length");
    return new Int8Array(buffer.readUnsignedBytes(count));
}

export class ModelData extends Model {
    static copyFrom(source, shallowIndices, shallowVertices, shallowColors, shallowTextures) {
        const copy = new ModelData();
        copy.copyFrom(source, shallowIndices, shallowVertices, shallowColors, shallowTextures);
        return copy;
    }

    copyFrom(source, shallowIndices, shallowVertices, shallowColors, shallowTextures) {
        // Topology, skinning, texture mapping and unmerged normals are read-only.
        // Copy only the arrays that the requested transformations may write.
        Object.assign(this, source);
        this.isBoundsCalculated = false;
        this.contourVerticesY = undefined;
        if (!shallowIndices) {
            this.indices1 = source.indices1.slice(0, this.faceCount);
            this.indices2 = source.indices2.slice(0, this.faceCount);
            this.indices3 = source.indices3.slice(0, this.faceCount);
        }
        if (!shallowVertices) {
            this.verticesX = source.verticesX.slice(0, this.verticesCount);
            this.verticesY = source.verticesY.slice(0, this.verticesCount);
            this.verticesZ = source.verticesZ.slice(0, this.verticesCount);
        }
        if (!shallowColors) this.faceColors = source.faceColors.slice(0, this.faceCount);
        if (!shallowTextures) this.faceTextures = source.faceTextures?.slice(0, this.faceCount);
    }

    copy() {
        const copy = ModelData.copyFrom(this, true, true, true, true);
        copy.faceRenderTypes = this.faceRenderTypes?.slice();
        copy.mergedNormals = undefined;
        return copy;
    }

    // Standalone/exported squares carry the old JSON mesh shape, without
    // cache bytes. Restore the SD fields before using the same loc operations.
    static fromMesh(mesh) {
        const data = new ModelData();
        data.verticesCount = data.usedVertexCount = mesh.vertices.length / 3;
        data.faceCount = mesh.faces.length / 4;
        data.textureFaceCount = 0;
        const vertices = offset => Int32Array.from({length: data.verticesCount}, (_, i) => mesh.vertices[i * 3 + offset]);
        const faces = offset => Int32Array.from({length: data.faceCount}, (_, i) => mesh.faces[i * 4 + offset]);
        data.verticesX = vertices(0);
        data.verticesY = vertices(1);
        data.verticesZ = vertices(2);
        data.indices1 = faces(0);
        data.indices2 = faces(1);
        data.indices3 = faces(2);
        data.faceColors = Uint16Array.from(faces(3));
        data.priority = mesh.priority ?? 0;
        if (mesh.faceBias) data.faceBias = Int8Array.from({length: data.faceCount}, (_, i) => mesh.faceBias[i] ?? 0);
        if (mesh.facePriorities) data.faceRenderPriorities = Int8Array.from({length: data.faceCount},
            (_, i) => mesh.facePriorities[i] ?? 0);
        if (mesh.hasFaceSkins) data.faceSkins = new Int32Array(data.faceCount);
        if (mesh.hiddenFaces || mesh.flatFaces) data.faceRenderTypes = Int8Array.from({length: data.faceCount},
            (_, i) => mesh.hiddenFaces?.[i] ? 2 : mesh.flatFaces?.[i] ? 1 : 0);
        if (mesh.faceOpacities) data.faceAlphas = Int8Array.from({length: data.faceCount},
            (_, i) => mesh.faceOpacities[i] === undefined ? 0 : 256 - mesh.faceOpacities[i]);
        const materials = Object.entries(mesh.materials ?? {});
        if (materials.length) {
            data.textureFaceCount = materials.length;
            data.faceTextures = new Int16Array(data.faceCount).fill(-1);
            data.textureCoords = new Int32Array(data.faceCount).fill(-1);
            data.textureRenderTypes = new Int8Array(materials.length);
            data.textureMappingP = new Int16Array(materials.length);
            data.textureMappingM = new Int16Array(materials.length);
            data.textureMappingN = new Int16Array(materials.length);
            for (const [index, [face, [texture, p, m, n]]] of materials.entries()) {
                data.faceTextures[face] = texture;
                data.textureCoords[face] = index;
                data.textureMappingP[index] = p;
                data.textureMappingM[index] = m;
                data.textureMappingN[index] = n;
            }
        }
        return data;
    }

    calculateBounds() {
        if (this.isBoundsCalculated) return;
        const heights = this.contourVerticesY ?? this.verticesY;
        this.minX = this.minY = this.minZ = Infinity;
        this.maxX = this.maxY = this.maxZ = -Infinity;
        for (let i = 0; i < this.usedVertexCount; i++) {
            this.minX = Math.min(this.minX, this.verticesX[i]);
            this.maxX = Math.max(this.maxX, this.verticesX[i]);
            this.minY = Math.min(this.minY, heights[i]);
            this.maxY = Math.max(this.maxY, heights[i]);
            this.minZ = Math.min(this.minZ, this.verticesZ[i]);
            this.maxZ = Math.max(this.maxZ, this.verticesZ[i]);
        }
        this.height = Math.max(0, -this.minY);
        this.minHeight = Math.max(0, this.maxY);
        this.isBoundsCalculated = true;
    }

    static mergeModelNormalsCount = 0;
    static mergedNormalsModel0Cache = new Int32Array(10000);
    static mergedNormalsModel1Cache = new Int32Array(10000);

    static mergeNormals(first, second, offsetX, offsetY, offsetZ, hideOccludedFaces) {
        first.calculateBounds();
        first.calculateVertexNormals();
        second.calculateBounds();
        second.calculateVertexNormals();
        const stamp = ++ModelData.mergeModelNormalsCount;
        const firstY = first.contourVerticesY ?? first.verticesY;
        const secondY = second.contourVerticesY ?? second.verticesY;
        if (first.maxX - offsetX < second.minX || first.minX - offsetX > second.maxX ||
            first.maxZ - offsetZ < second.minZ || first.minZ - offsetZ > second.maxZ ||
            first.minY - offsetY > second.minHeight) return;

        const matchedFirst = ModelData.mergedNormalsModel0Cache;
        const matchedSecond = ModelData.mergedNormalsModel1Cache;
        const bucket = (x, z) => Math.imul(x, 0x01000193) ^ z;
        let heads, next;
        function buildVertexMap() {
            heads = new Int32IndexMap(second.usedVertexCount);
            next = new Int32Array(second.usedVertexCount);
            for (let j = second.usedVertexCount - 1; j >= 0; j--) {
                if (!second.normals[j].magnitude) continue;
                const key = bucket(second.verticesX[j], second.verticesZ[j]);
                next[j] = heads.get(key) ?? -1;
                heads.set(key, j);
            }
        }
        let count = 0;
        function add(model, vertex, normal) {
            model.mergedNormals ??= new Array(model.usedVertexCount);
            const sum = model.mergedNormals[vertex] ??= {...model.normals[vertex]};
            sum.x += normal.x;
            sum.y += normal.y;
            sum.z += normal.z;
            sum.magnitude += normal.magnitude;
        }
        for (let i = 0; i < first.usedVertexCount; i++) {
            if (!first.normals[i].magnitude) continue;
            const x = first.verticesX[i] - offsetX, z = first.verticesZ[i] - offsetZ, y = firstY[i] - offsetY;
            if (y > second.minHeight || x < second.minX || x > second.maxX || z < second.minZ || z > second.maxZ) continue;
            if (!heads) buildVertexMap();
            for (let j = heads.get(bucket(x, z)) ?? -1; j >= 0; j = next[j]) {
                if (x !== second.verticesX[j] || y !== secondY[j] || z !== second.verticesZ[j]) continue;
                add(first, i, second.normals[j]);
                add(second, j, first.normals[i]);
                matchedFirst[i] = stamp;
                matchedSecond[j] = stamp;
                count++;
            }
        }
        if (!hideOccludedFaces || count < 3) return;
        for (const [model, matched] of [[first, matchedFirst], [second, matchedSecond]]) {
            for (let f = 0; f < model.faceCount; f++) {
                if (matched[model.indices1[f]] === stamp && matched[model.indices2[f]] === stamp && matched[model.indices3[f]] === stamp) {
                    model.faceRenderTypes ??= new Int8Array(model.faceCount);
                    model.faceRenderTypes[f] = 2;
                }
            }
        }
    }

    static merge(models, count) {
        const model = new ModelData();
        model.merge(models, count);
        return model;
    }

    static decode(data) {
        const model = new ModelData();
        model.decode(data);
        return model;
    }

    constructor() {
        super();
        this.version = -1;
        this.verticesCount = 0;
        this.usedVertexCount = 0;
        this.faceCount = 0;
        this.priority = 0;
        this.isBoundsCalculated = false;
    }

    merge(models, count) {
        this.version = 12;
        this.verticesCount = 0;
        this.faceCount = 0;
        this.textureFaceCount = 0;
        this.priority = -1;

        let hasRenderTypes = false;
        let hasRenderPriorities = false;
        let hasAlphas = false;
        let hasBias = false;
        let hasFaceSkins = false;
        let hasTextures = false;
        let hasTextureCoords = false;
        let hasMayaGroups = false;

        for(let i = 0; i < count; i++) {
            const model = models[i];
            if(model) {
                this.verticesCount += model.verticesCount;
                this.faceCount += model.faceCount;
                this.textureFaceCount += model.textureFaceCount;
                if(model.faceRenderPriorities) {
                    hasRenderPriorities = true;
                } else {
                    if(this.priority === -1) {
                        this.priority = model.priority;
                    }

                    if(this.priority !== model.priority) {
                        hasRenderPriorities = true;
                    }
                }

                hasRenderTypes ||= !!model.faceRenderTypes;
                hasAlphas ||= !!model.faceAlphas;
                hasBias ||= !!model.faceBias;
                hasFaceSkins ||= !!model.faceSkins;
                hasTextures ||= !!model.faceTextures;
                hasTextureCoords ||= !!model.textureCoords;
                hasMayaGroups ||= !!model.animMayaGroups;
            }
        }

        this.verticesX = new Int32Array(this.verticesCount);
        this.verticesY = new Int32Array(this.verticesCount);
        this.verticesZ = new Int32Array(this.verticesCount);
        this.vertexSkins = new Int32Array(this.verticesCount);
        this.indices1 = new Int32Array(this.faceCount);
        this.indices2 = new Int32Array(this.faceCount);
        this.indices3 = new Int32Array(this.faceCount);
        if(hasRenderTypes) {
            this.faceRenderTypes = new Int8Array(this.faceCount);
        }

        if(hasRenderPriorities) {
            this.faceRenderPriorities = new Int8Array(this.faceCount);
        }

        if (hasBias) this.faceBias = new Int8Array(this.faceCount);
        if(hasAlphas) {
            this.faceAlphas = new Int8Array(this.faceCount);
        }

        if(hasFaceSkins) {
            this.faceSkins = new Int32Array(this.faceCount);
        }

        if(hasTextures) {
            this.faceTextures = new Int16Array(this.faceCount);
        }

        if(hasTextureCoords) {
            this.textureCoords = new Int8Array(this.faceCount);
        }

        if(hasMayaGroups) {
            this.animMayaGroups = new Array(this.verticesCount);
            this.animMayaScales = new Array(this.verticesCount);
        }

        this.faceColors = new Uint16Array(this.faceCount);
        if(this.textureFaceCount > 0) {
            this.textureRenderTypes = new Int8Array(this.textureFaceCount);
            this.textureMappingP = new Int16Array(this.textureFaceCount);
            this.textureMappingM = new Int16Array(this.textureFaceCount);
            this.textureMappingN = new Int16Array(this.textureFaceCount);
            this.textureScaleX = new Int32Array(this.textureFaceCount);
            this.textureScaleY = new Int32Array(this.textureFaceCount);
            this.textureScaleZ = new Int32Array(this.textureFaceCount);
            this.textureRotation = new Int8Array(this.textureFaceCount);
            this.textureDirection = new Int8Array(this.textureFaceCount);
            this.textureSpeed = new Int32Array(this.textureFaceCount);
            this.textureTransU = new Int32Array(this.textureFaceCount);
            this.textureTransV = new Int32Array(this.textureFaceCount);
        }

        this.verticesCount = 0;
        this.faceCount = 0;
        this.textureFaceCount = 0;

        for(let i = 0; i < count; i++) {
            const model = models[i];
            if(!model) {
                continue;
            }
            if (model.faceBias) this.faceBias.set(model.faceBias, this.faceCount);
            const vertices = new Int32Array(model.verticesCount).fill(-1);
            for(let f = 0; f < model.faceCount; f++) {
                if(hasRenderTypes && model.faceRenderTypes && this.faceRenderTypes) {
                    this.faceRenderTypes[this.faceCount] = model.faceRenderTypes[f];
                }

                if(hasRenderPriorities) {
                    if(model.faceRenderPriorities) {
                        this.faceRenderPriorities[this.faceCount] = model.faceRenderPriorities[f];
                    } else {
                        this.faceRenderPriorities[this.faceCount] = model.priority;
                    }
                }

                if(hasAlphas && model.faceAlphas) {
                    this.faceAlphas[this.faceCount] = model.faceAlphas[f];
                }

                if(hasFaceSkins && this.faceSkins) {
                    if(model.faceSkins) {
                        this.faceSkins[this.faceCount] = model.faceSkins[f];
                    } else {
                        this.faceSkins[this.faceCount] = -1;
                    }
                }

                if(hasTextures && this.faceTextures) {
                    if(model.faceTextures) {
                        this.faceTextures[this.faceCount] = model.faceTextures[f];
                    } else {
                        this.faceTextures[this.faceCount] = -1;
                    }
                }

                if(hasTextureCoords && this.textureCoords) {
                    if(model.textureCoords && model.textureCoords[f] !== -1) {
                        this.textureCoords[this.faceCount] =
                            this.textureFaceCount + model.textureCoords[f];
                    } else {
                        this.textureCoords[this.faceCount] = -1;
                    }
                }

                this.faceColors[this.faceCount] = model.faceColors[f];
                this.indices1[this.faceCount] = this.copyVertex(model, model.indices1[f], vertices);
                this.indices2[this.faceCount] = this.copyVertex(model, model.indices2[f], vertices);
                this.indices3[this.faceCount] = this.copyVertex(model, model.indices3[f], vertices);
                this.faceCount++;
            }

            for(let f = 0; f < model.textureFaceCount; f++) {
                const type = (this.textureRenderTypes[this.textureFaceCount] =
                    model.textureRenderTypes[f]);
                if(type === 0) {
                    this.textureMappingP[this.textureFaceCount] = this.copyVertex(
                        model,
                        model.textureMappingP[f], vertices);
                    this.textureMappingM[this.textureFaceCount] = this.copyVertex(
                        model,
                        model.textureMappingM[f], vertices);
                    this.textureMappingN[this.textureFaceCount] = this.copyVertex(
                        model,
                        model.textureMappingN[f], vertices);
                }
                if(type >= 1 && type <= 3) {
                    this.textureMappingP[this.textureFaceCount] = model.textureMappingP[f];
                    this.textureMappingM[this.textureFaceCount] = model.textureMappingM[f];
                    this.textureMappingN[this.textureFaceCount] = model.textureMappingN[f];
                    this.textureScaleX[this.textureFaceCount] = model.textureScaleX[f];
                    this.textureScaleY[this.textureFaceCount] = model.textureScaleY[f];
                    this.textureScaleZ[this.textureFaceCount] = model.textureScaleZ[f];
                    this.textureRotation[this.textureFaceCount] = model.textureRotation[f];
                    this.textureDirection[this.textureFaceCount] = model.textureDirection[f];
                    this.textureSpeed[this.textureFaceCount] = model.textureSpeed[f];
                }

                if(type === 2) {
                    this.textureTransU[this.textureFaceCount] = model.textureTransU[f];
                    this.textureTransV[this.textureFaceCount] = model.textureTransV[f];
                }

                this.textureFaceCount++;
            }
        }
        // TODO: this is different in rs2
        this.usedVertexCount = this.verticesCount;
    }

    copyVertex(model, index, vertices) {
        if (vertices && vertices[index] >= 0) return vertices[index];
        let newVertexCount = -1;
        const vertX = model.verticesX[index];
        const vertY = model.verticesY[index];
        const vertZ = model.verticesZ[index];

        for(let i = 0; i < this.verticesCount; i++) {
            if(
                vertX === this.verticesX[i] &&
                vertY === this.verticesY[i] &&
                vertZ === this.verticesZ[i]
) {
                newVertexCount = i;
                break;
            }
        }

        if(newVertexCount === -1) {
            this.verticesX[this.verticesCount] = vertX;
            this.verticesY[this.verticesCount] = vertY;
            this.verticesZ[this.verticesCount] = vertZ;
            if(model.vertexSkins && this.vertexSkins) {
                this.vertexSkins[this.verticesCount] = model.vertexSkins[index];
            } else if(this.vertexSkins) {
                this.vertexSkins [this.verticesCount] = -1;
            }

            if(model.animMayaGroups) {
                this.animMayaGroups[this.verticesCount] = model.animMayaGroups[index];
                this.animMayaScales[this.verticesCount] = model.animMayaScales[index];
            }

            newVertexCount = this.verticesCount++;
        }

        if (vertices) vertices[index] = newVertexCount;
        return newVertexCount;
    }

    decode(data) {
        if(data[data.length - 1] === -3 && data[data.length - 2] === -1) {
            this.decodeV3(data);
            this.usedVertexCount = this.verticesCount;
        } else if(data[data.length - 1] === -2 && data[data.length - 2] === -1) {
            this.decodeV2(data);
            this.usedVertexCount = this.verticesCount;
        } else if(data[data.length - 1] === -1 && data[data.length - 2] === -1) {
            this.decodeV1(data);
        } else {
            this.decodeOld(data);
        }
    }

    decodeV3(data) {
        this.version = 3;
        const buf1 = new ByteBuffer(data);
        const buf2 = new ByteBuffer(data);
        const buf3 = new ByteBuffer(data);
        const buf4 = new ByteBuffer(data);
        const buf5 = new ByteBuffer(data);
        const buf6 = new ByteBuffer(data);
        const buf7 = new ByteBuffer(data);
        buf1.offset = data.length - 26;
        const vertexCount = buf1.readUnsignedShort();
        const faceCount = buf1.readUnsignedShort();
        const texTriangleCount = buf1.readUnsignedByte();
        const var12 = buf1.readUnsignedByte();
        const var13 = buf1.readUnsignedByte();
        const var14 = buf1.readUnsignedByte();
        const var15 = buf1.readUnsignedByte();
        const var16 = buf1.readUnsignedByte();
        const var17 = buf1.readUnsignedByte();
        const hasMayaGroups = buf1.readUnsignedByte();
        const var19 = buf1.readUnsignedShort();
        const var20 = buf1.readUnsignedShort();
        const var21 = buf1.readUnsignedShort();
        const var22 = buf1.readUnsignedShort();
        const var23 = buf1.readUnsignedShort();
        const var24 = buf1.readUnsignedShort();
        let simpleTextureFaceCount = 0;
        let complexTextureFaceCount = 0;
        let cubeTextureFaceCount = 0;
        if(texTriangleCount > 0) {
            this.textureRenderTypes = new Int8Array(texTriangleCount);
            buf1.offset = 0;

            for(let i = 0; i < texTriangleCount; i++) {
                const type = (this.textureRenderTypes[i] = buf1.readByte());
                if(type === 0) {
                    simpleTextureFaceCount++;
                }

                if(type >= 1 && type <= 3) {
                    complexTextureFaceCount++;
                }

                if(type === 2) {
                    cubeTextureFaceCount++;
                }
            }
        }

        let var28 = texTriangleCount + vertexCount;
        const var30 = var28;
        if(var12 === 1) {
            var28 += faceCount;
        }

        const var31 = var28;
        var28 += faceCount;
        const var32 = var28;
        if(var13 === 255) {
            var28 += faceCount;
        }

        const var33 = var28;
        if(var15 === 1) {
            var28 += faceCount;
        }

        const var34 = var28;
        var28 += var24;
        const var35 = var28;
        if(var14 === 1) {
            var28 += faceCount;
        }

        const var36 = var28;
        var28 += var22;
        const var37 = var28;
        if(var16 === 1) {
            var28 += faceCount * 2;
        }

        const var38 = var28;
        var28 += var23;
        const var39 = var28;
        var28 += faceCount * 2;
        const var40 = var28;
        var28 += var19;
        const var41 = var28;
        var28 += var20;
        const var42 = var28;
        var28 += var21;
        const var43 = var28;
        var28 += simpleTextureFaceCount * 6;
        const var44 = var28;
        var28 += complexTextureFaceCount * 6;
        const var45 = var28;
        var28 += complexTextureFaceCount * 6;
        const var46 = var28;
        var28 += complexTextureFaceCount * 2;
        const var47 = var28;
        var28 += complexTextureFaceCount;
        const var48 = var28;
        var28 += complexTextureFaceCount * 2 + cubeTextureFaceCount * 2;
        this.verticesCount = vertexCount;
        this.faceCount = faceCount;
        this.textureFaceCount = texTriangleCount;
        this.verticesX = new Int32Array(vertexCount);
        this.verticesY = new Int32Array(vertexCount);
        this.verticesZ = new Int32Array(vertexCount);
        this.indices1 = new Int32Array(faceCount);
        this.indices2 = new Int32Array(faceCount);
        this.indices3 = new Int32Array(faceCount);
        if(var17 === 1) {
            this.vertexSkins = new Int32Array(vertexCount);
        }

        if(var12 === 1) {
            this.faceRenderTypes = new Int8Array(faceCount);
        }

        if(var13 === 255) {
            this.faceRenderPriorities = new Int8Array(faceCount);
        } else {
            this.priority = var13;
        }

        if(var14 === 1) {
            this.faceAlphas = new Int8Array(faceCount);
        }

        if(var15 === 1) {
            this.faceSkins = new Int32Array(faceCount);
        }

        if(var16 === 1) {
            this.faceTextures = new Int16Array(faceCount);
        }

        if(var16 === 1 && texTriangleCount > 0) {
            this.textureCoords = new Int8Array(faceCount);
        }

        if(hasMayaGroups === 1) {
            this.animMayaGroups = new Array(vertexCount);
            this.animMayaScales = new Array(vertexCount);
        }

        this.faceColors = new Uint16Array(faceCount);
        if(texTriangleCount > 0) {
            this.textureMappingP = new Int16Array(texTriangleCount);
            this.textureMappingM = new Int16Array(texTriangleCount);
            this.textureMappingN = new Int16Array(texTriangleCount);
            if(complexTextureFaceCount > 0) {
                this.textureScaleX = new Int32Array(complexTextureFaceCount);
                this.textureScaleY = new Int32Array(complexTextureFaceCount);
                this.textureScaleZ = new Int32Array(complexTextureFaceCount);
                this.textureRotation = new Int8Array(complexTextureFaceCount);
                this.textureDirection = new Int8Array(complexTextureFaceCount);
                this.textureSpeed = new Int32Array(complexTextureFaceCount);
            }
            if(cubeTextureFaceCount > 0) {
                this.textureTransU = new Int32Array(cubeTextureFaceCount);
                this.textureTransV = new Int32Array(cubeTextureFaceCount);
            }
        }

        buf1.offset = texTriangleCount;
        buf2.offset = var40;
        buf3.offset = var41;
        buf4.offset = var42;
        buf5.offset = var34;
        let lastVertX = 0;
        let lastVertY = 0;
        let lastVertZ = 0;

        for(let i = 0; i < vertexCount; i++) {
            const flag = buf1.readUnsignedByte();
            let deltaVertX = 0;
            if((flag & 1) !== 0) {
                deltaVertX = buf2.readSmart2();
            }

            let deltaVertY = 0;
            if((flag & 2) !== 0) {
                deltaVertY = buf3.readSmart2();
            }

            let deltaVertZ = 0;
            if((flag & 4) !== 0) {
                deltaVertZ = buf4.readSmart2();
            }

            this.verticesX[i] = lastVertX + deltaVertX;
            this.verticesY[i] = lastVertY + deltaVertY;
            this.verticesZ[i] = lastVertZ + deltaVertZ;
            lastVertX = this.verticesX[i];
            lastVertY = this.verticesY[i];
            lastVertZ = this.verticesZ[i];
            if(var17 === 1 && this.vertexSkins) {
                this.vertexSkins[i] = buf5.readUnsignedByte();
            }
        }

        if(hasMayaGroups === 1) {
            for(let i = 0; i < vertexCount; i++) {
                const var54 = buf5.readUnsignedByte();
                this.animMayaGroups[i] = new Int32Array(var54);
                this.animMayaScales[i] = new Int32Array(var54);

                for(let j = 0; j < var54; j++) {
                    this.animMayaGroups[i][j] = buf5.readUnsignedByte();
                    this.animMayaScales[i][j] = buf5.readUnsignedByte();
                }
            }
        }

        buf1.offset = var39;
        buf2.offset = var30;
        buf3.offset = var32;
        buf4.offset = var35;
        buf5.offset = var33;
        buf6.offset = var37;
        buf7.offset = var38;

        for(let i = 0; i < faceCount; i++) {
            this.faceColors[i] = buf1.readUnsignedShort();
            if(var12 === 1 && this.faceRenderTypes) {
                this.faceRenderTypes[i] = buf2.readByte();
            }

            if(var13 === 255) {
                this.faceRenderPriorities[i] = buf3.readByte();
            }

            if(var14 === 1) {
                this.faceAlphas[i] = buf4.readByte();
            }

            if(var15 === 1 && this.faceSkins) {
                this.faceSkins[i] = buf5.readUnsignedByte();
            }

            if(var16 === 1 && this.faceTextures) {
                this.faceTextures[i] = buf6.readUnsignedShort() - 1;
            }

            if(this.textureCoords && this.faceTextures && this.faceTextures[i] !== -1) {
                this.textureCoords[i] = buf7.readUnsignedByte() - 1;
            }
        }

        buf1.offset = var36;
        buf2.offset = var31;
        let var53 = 0;
        let var54 = 0;
        let var55 = 0;
        let var56 = 0;

        for(let i = 0; i < faceCount; i++) {
            const type = buf2.readUnsignedByte();
            if(type === 1) {
                var53 = buf1.readSmart2() + var56;
                var54 = buf1.readSmart2() + var53;
                var55 = buf1.readSmart2() + var54;
                var56 = var55;
                this.indices1[i] = var53;
                this.indices2[i] = var54;
                this.indices3[i] = var55;
            }

            if(type === 2) {
                var54 = var55;
                var55 = buf1.readSmart2() + var56;
                var56 = var55;
                this.indices1[i] = var53;
                this.indices2[i] = var54;
                this.indices3[i] = var55;
            }

            if(type === 3) {
                var53 = var55;
                var55 = buf1.readSmart2() + var56;
                var56 = var55;
                this.indices1[i] = var53;
                this.indices2[i] = var54;
                this.indices3[i] = var55;
            }

            if(type === 4) {
                const var59 = var53;
                var53 = var54;
                var54 = var59;
                var55 = buf1.readSmart2() + var56;
                var56 = var55;
                this.indices1[i] = var53;
                this.indices2[i] = var59;
                this.indices3[i] = var55;
            }
        }

        buf1.offset = var43;
        buf2.offset = var44;
        buf3.offset = var45;
        buf4.offset = var46;
        buf5.offset = var47;
        buf6.offset = var48;

        for(let i = 0; i < texTriangleCount; i++) {
            const type = this.textureRenderTypes[i] & 255;
            if(type === 0) {
                this.textureMappingP[i] = buf1.readUnsignedShort();
                this.textureMappingM[i] = buf1.readUnsignedShort();
                this.textureMappingN[i] = buf1.readUnsignedShort();
            }
        }

        buf1.offset = var28;
        const var57 = buf1.readUnsignedByte();
        if(var57 !== 0) {
            // new ModelData0();
            buf1.readUnsignedShort();
            buf1.readUnsignedShort();
            buf1.readUnsignedShort();
            buf1.readInt();
        }
        this.faceBias = readFaceBias(buf1, faceCount, data.length - 26);
    }

    decodeV2(data) {
        this.version = 2;
        let var2 = false;
        let var3 = false;
        const buf1 = new ByteBuffer(data);
        const buf2 = new ByteBuffer(data);
        const buf3 = new ByteBuffer(data);
        const buf4 = new ByteBuffer(data);
        const buf5 = new ByteBuffer(data);
        buf1.offset = data.length - 23;
        const vertexCount = buf1.readUnsignedShort();
        const faceCount = buf1.readUnsignedShort();
        const texTriangleCount = buf1.readUnsignedByte();
        const var12 = buf1.readUnsignedByte();
        const var13 = buf1.readUnsignedByte();
        const var14 = buf1.readUnsignedByte();
        const var15 = buf1.readUnsignedByte();
        const hasVertexSkins = buf1.readUnsignedByte();
        const hasMayaGroups = buf1.readUnsignedByte();
        const var18 = buf1.readUnsignedShort();
        const var19 = buf1.readUnsignedShort();
        const var20 = buf1.readUnsignedShort();
        const var21 = buf1.readUnsignedShort();
        const var22 = buf1.readUnsignedShort();
        let var23 = 0;
        let var47 = var23 + vertexCount;
        const var25 = var47;
        var47 += faceCount;
        const var26 = var47;
        if(var13 === 255) {
            var47 += faceCount;
        }

        const var27 = var47;
        if(var15 === 1) {
            var47 += faceCount;
        }

        const var28 = var47;
        if(var12 === 1) {
            var47 += faceCount;
        }

        const var29 = var47;
        var47 += var22;
        const var30 = var47;
        if(var14 === 1) {
            var47 += faceCount;
        }

        const var31 = var47;
        var47 += var21;
        const var32 = var47;
        var47 += faceCount * 2;
        const var33 = var47;
        var47 += texTriangleCount * 6;
        const var34 = var47;
        var47 += var18;
        const var35 = var47;
        var47 += var19;
        const biasOffset = var47 + var20;
        this.verticesCount = vertexCount;
        this.faceCount = faceCount;
        this.textureFaceCount = texTriangleCount;
        this.verticesX = new Int32Array(vertexCount);
        this.verticesY = new Int32Array(vertexCount);
        this.verticesZ = new Int32Array(vertexCount);
        this.indices1 = new Int32Array(faceCount);
        this.indices2 = new Int32Array(faceCount);
        this.indices3 = new Int32Array(faceCount);
        if(texTriangleCount > 0) {
            this.textureRenderTypes = new Int8Array(texTriangleCount);
            this.textureMappingP = new Int16Array(texTriangleCount);
            this.textureMappingM = new Int16Array(texTriangleCount);
            this.textureMappingN = new Int16Array(texTriangleCount);
        }

        if(hasVertexSkins === 1) {
            this.vertexSkins = new Int32Array(vertexCount);
        }

        if(var12 === 1) {
            this.faceRenderTypes = new Int8Array(faceCount);
            this.textureCoords = new Int8Array(faceCount);
            this.faceTextures = new Int16Array(faceCount);
        }

        if(var13 === 255) {
            this.faceRenderPriorities = new Int8Array(faceCount);
        } else {
            this.priority = var13;
        }

        if(var14 === 1) {
            this.faceAlphas = new Int8Array(faceCount);
        }

        if(var15 === 1) {
            this.faceSkins = new Int32Array(faceCount);
        }

        if(hasMayaGroups === 1) {
            this.animMayaGroups = new Array(vertexCount);
            this.animMayaScales = new Array(vertexCount);
        }

        this.faceColors = new Uint16Array(faceCount);
        buf1.offset = var23;
        buf2.offset = var34;
        buf3.offset = var35;
        buf4.offset = var47;
        buf5.offset = var29;
        let lastVertX = 0;
        let lastVertY = 0;
        let lastVertZ = 0;

        for(let i = 0; i < vertexCount; i++) {
            const flag = buf1.readUnsignedByte();
            let deltaVertX = 0;
            if((flag & 1) !== 0) {
                deltaVertX = buf2.readSmart2();
            }

            let deltaVertY = 0;
            if((flag & 2) !== 0) {
                deltaVertY = buf3.readSmart2();
            }

            let deltaVertZ = 0;
            if((flag & 4) !== 0) {
                deltaVertZ = buf4.readSmart2();
            }

            this.verticesX[i] = lastVertX + deltaVertX;
            this.verticesY[i] = lastVertY + deltaVertY;
            this.verticesZ[i] = lastVertZ + deltaVertZ;
            lastVertX = this.verticesX[i];
            lastVertY = this.verticesY[i];
            lastVertZ = this.verticesZ[i];
            if(hasVertexSkins === 1 && this.vertexSkins) {
                this.vertexSkins[i] = buf5.readUnsignedByte();
            }
        }

        if(hasMayaGroups === 1) {
            for(let i = 0; i < vertexCount; i++) {
                const var41 = buf5.readUnsignedByte();
                this.animMayaGroups[i] = new Int32Array(var41);
                this.animMayaScales[i] = new Int32Array(var41);

                for(let j = 0; j < var41; j++) {
                    this.animMayaGroups[i][j] = buf5.readUnsignedByte();
                    this.animMayaScales[i][j] = buf5.readUnsignedByte();
                }
            }
        }

        buf1.offset = var32;
        buf2.offset = var28;
        buf3.offset = var26;
        buf4.offset = var30;
        buf5.offset = var27;

        for(let i = 0; i < faceCount; i++) {
            this.faceColors[i] = buf1.readUnsignedShort();
            if(var12 === 1 && this.faceRenderTypes && this.textureCoords && this.faceTextures) {
                const var41 = buf2.readUnsignedByte();
                if((var41 & 1) === 1) {
                    this.faceRenderTypes[i] = 1;
                    var2 = true;
                } else {
                    this.faceRenderTypes[i] = 0;
                }

                if((var41 & 2) === 2) {
                    this.textureCoords[i] = var41 >> 2;
                    this.faceTextures[i] = this.faceColors[i];
                    this.faceColors[i] = 127;
                    if(this.faceTextures[i] !== -1) {
                        var3 = true;
                    }
                } else {
                    this.textureCoords[i] = -1;
                    this.faceTextures[i] = -1;
                }
            }

            if(var13 === 255) {
                this.faceRenderPriorities[i] = buf3.readByte();
            }

            if(var14 === 1) {
                this.faceAlphas[i] = buf4.readByte();
            }

            if(var15 === 1 && this.faceSkins) {
                this.faceSkins[i] = buf5.readUnsignedByte();
            }
        }

        buf1.offset = var31;
        buf2.offset = var25;
        let var40 = 0;
        let var41 = 0;
        let var42 = 0;
        let var43 = 0;

        for(let i = 0; i < faceCount; i++) {
            const var45 = buf2.readUnsignedByte();
            if(var45 === 1) {
                var40 = buf1.readSmart2() + var43;
                var41 = buf1.readSmart2() + var40;
                var42 = buf1.readSmart2() + var41;
                var43 = var42;
                this.indices1[i] = var40;
                this.indices2[i] = var41;
                this.indices3[i] = var42;
            }

            if(var45 === 2) {
                var41 = var42;
                var42 = buf1.readSmart2() + var43;
                var43 = var42;
                this.indices1[i] = var40;
                this.indices2[i] = var41;
                this.indices3[i] = var42;
            }

            if(var45 === 3) {
                var40 = var42;
                var42 = buf1.readSmart2() + var43;
                var43 = var42;
                this.indices1[i] = var40;
                this.indices2[i] = var41;
                this.indices3[i] = var42;
            }

            if(var45 === 4) {
                const var46 = var40;
                var40 = var41;
                var41 = var46;
                var42 = buf1.readSmart2() + var43;
                var43 = var42;
                this.indices1[i] = var40;
                this.indices2[i] = var46;
                this.indices3[i] = var42;
            }
        }

        buf1.offset = biasOffset;
        this.faceBias = readFaceBias(buf1, faceCount, data.length - 23);
        buf1.offset = var33;

        for(let i = 0; i < texTriangleCount; i++) {
            this.textureRenderTypes[i] = 0;
            this.textureMappingP[i] = buf1.readUnsignedShort();
            this.textureMappingM[i] = buf1.readUnsignedShort();
            this.textureMappingN[i] = buf1.readUnsignedShort();
        }

        if(this.textureCoords) {
            let var48 = false;

            for(let i = 0; i < faceCount; i++) {
                const coord = this.textureCoords[i] & 255;
                if(coord !== 255) {
                    if(
                        this.indices1[i] === (this.textureMappingP[coord] & 0xffff) &&
                        this.indices2[i] === (this.textureMappingM[coord] & 0xffff) &&
                        this.indices3[i] === (this.textureMappingN[coord] & 0xffff)
) {
                        this.textureCoords[i] = -1;
                    } else {
                        var48 = true;
                    }
                }
            }

            if(!var48) {
                this.textureCoords = undefined;
            }
        }

        if(!var3) {
            this.faceTextures = undefined;
        }

        if(!var2) {
            this.faceRenderTypes = undefined;
        }
    }

    scaleDown(n) {
        for(let i = 0; i < this.verticesCount; i++) {
            this.verticesX[i] >>= n;
            this.verticesY[i] >>= n;
            this.verticesZ[i] >>= n;
        }
        if(this.textureFaceCount > 0 && this.textureScaleX) {
            for(let i = 0; i < this.textureFaceCount; i++) {
                this.textureScaleX[i] >>= n;
                this.textureScaleY[i] >>= n;
                if(this.textureRenderTypes[i] !== 1) {
                    this.textureScaleZ[i] >>= n;
                }
            }
        }
    }

    decodeV1(data) {
        this.version = 1;
        const buf1 = new ByteBuffer(data);
        const buf2 = new ByteBuffer(data);
        const buf3 = new ByteBuffer(data);
        const buf4 = new ByteBuffer(data);
        const buf5 = new ByteBuffer(data);
        const buf6 = new ByteBuffer(data);
        const buf7 = new ByteBuffer(data);
        buf1.offset = data.length - 23;
        const vertexCount = buf1.readUnsignedShort();
        const faceCount = buf1.readUnsignedShort();
        const texFaceCount = buf1.readUnsignedByte();
        const flags = buf1.readUnsignedByte();
        const hasFaceRenderTypes = (flags & 0x1) === 1;
        const hasParticles = (flags & 0x2) === 2;
        const hasBillboards = (flags & 0x4) === 4;
        const hasVersion = (flags & 0x8) === 8;
        if(hasVersion) {
            buf1.offset -= 7;
            this.version = buf1.readUnsignedByte();
            buf1.offset += 6;
        }
        const modelPriority = buf1.readUnsignedByte();
        const hasFaceAlpha = buf1.readUnsignedByte();
        const hasFaceSkins = buf1.readUnsignedByte();
        const hasFaceTextures = buf1.readUnsignedByte();
        const hasVertexSkins = buf1.readUnsignedByte();
        const modelVerticesX = buf1.readUnsignedShort();
        const modelVerticesY = buf1.readUnsignedShort();
        const modelVerticesZ = buf1.readUnsignedShort();
        const faceIndices = buf1.readUnsignedShort();
        const textureIndices = buf1.readUnsignedShort();
        let simpleTextureFaceCount = 0;
        let complexTextureFaceCount = 0;
        let cubeTextureFaceCount = 0;
        if(texFaceCount > 0) {
            this.textureRenderTypes = new Int8Array(texFaceCount);
            buf1.offset = 0;

            for(let i = 0; i < texFaceCount; i++) {
                const type = (this.textureRenderTypes[i] = buf1.readByte());
                if(type === 0) {
                    simpleTextureFaceCount++;
                }

                if(type >= 1 && type <= 3) {
                    complexTextureFaceCount++;
                }

                if(type === 2) {
                    cubeTextureFaceCount++;
                }
            }
        }

        let offset = texFaceCount + vertexCount;
        const vertexFlagsOffset = offset;
        if(hasFaceRenderTypes) {
            offset += faceCount;
        }

        const faceCompressTypeOffset = offset;
        offset += faceCount;
        const facePrioritiesOffset = offset;
        if(modelPriority === 255) {
            offset += faceCount;
        }

        const faceSkinsOffset = offset;
        if(hasFaceSkins === 1) {
            offset += faceCount;
        }

        const vertexSkinsOffset = offset;
        if(hasVertexSkins === 1) {
            offset += vertexCount;
        }

        const faceAlphasOffset = offset;
        if(hasFaceAlpha === 1) {
            offset += faceCount;
        }

        const faceIndicesOffset = offset;
        offset += faceIndices;
        const faceMaterialsOffset = offset;
        if(hasFaceTextures === 1) {
            offset += faceCount * 2;
        }

        const faceTextureIndicesOffset = offset;
        offset += textureIndices;
        const faceColorsOffset = offset;
        offset += faceCount * 2;
        const xVertexOffset = offset;
        offset += modelVerticesX;
        const yVertexOffset = offset;
        offset += modelVerticesY;
        const zVertexOffset = offset;
        offset += modelVerticesZ;
        const simpleTexturesOffset = offset;
        offset += simpleTextureFaceCount * 6;
        const complexTexturesOffset = offset;
        offset += complexTextureFaceCount * 6;
        let textureBytes = 6;
        if(this.version === 14) {
            textureBytes = 7;
        } else if(this.version >= 15) {
            textureBytes = 9;
        }
        const texturesScalesOffset = offset;
        offset += complexTextureFaceCount * textureBytes;
        const texturesRotationOffset = offset;
        offset += complexTextureFaceCount;
        const texturesDirectionOffset = offset;
        offset += complexTextureFaceCount;
        const texturesTranslationOffset = offset;
        offset += complexTextureFaceCount + cubeTextureFaceCount * 2;
        const particleEffectsOffset = offset;
        this.verticesCount = vertexCount;
        this.faceCount = faceCount;
        this.textureFaceCount = texFaceCount;
        this.verticesX = new Int32Array(vertexCount);
        this.verticesY = new Int32Array(vertexCount);
        this.verticesZ = new Int32Array(vertexCount);
        this.indices1 = new Int32Array(faceCount);
        this.indices2 = new Int32Array(faceCount);
        this.indices3 = new Int32Array(faceCount);
        if(hasVertexSkins === 1) {
            this.vertexSkins = new Int32Array(vertexCount);
        }

        if(hasFaceRenderTypes) {
            this.faceRenderTypes = new Int8Array(faceCount);
        }

        if(modelPriority === 255) {
            this.faceRenderPriorities = new Int8Array(faceCount);
        } else {
            this.priority = modelPriority;
        }

        if(hasFaceAlpha === 1) {
            this.faceAlphas = new Int8Array(faceCount);
        }

        if(hasFaceSkins === 1) {
            this.faceSkins = new Int32Array(faceCount);
        }

        if(hasFaceTextures === 1) {
            this.faceTextures = new Int16Array(faceCount);
        }

        if(hasFaceTextures === 1 && texFaceCount > 0) {
            this.textureCoords = new Int8Array(faceCount);
        }

        this.faceColors = new Uint16Array(faceCount);
        if(texFaceCount > 0) {
            this.textureMappingP = new Int16Array(texFaceCount);
            this.textureMappingM = new Int16Array(texFaceCount);
            this.textureMappingN = new Int16Array(texFaceCount);
            if(complexTextureFaceCount > 0) {
                this.textureScaleX = new Int32Array(complexTextureFaceCount);
                this.textureScaleY = new Int32Array(complexTextureFaceCount);
                this.textureScaleZ = new Int32Array(complexTextureFaceCount);
                this.textureRotation = new Int8Array(complexTextureFaceCount);
                this.textureDirection = new Int8Array(complexTextureFaceCount);
                this.textureSpeed = new Int32Array(complexTextureFaceCount);
            }
            if(cubeTextureFaceCount > 0) {
                this.textureTransU = new Int32Array(cubeTextureFaceCount);
                this.textureTransV = new Int32Array(cubeTextureFaceCount);
            }
        }

        buf1.offset = texFaceCount;
        buf2.offset = xVertexOffset;
        buf3.offset = yVertexOffset;
        buf4.offset = zVertexOffset;
        buf5.offset = vertexSkinsOffset;
        let lastVertX = 0;
        let lastVertY = 0;
        let lastVertZ = 0;

        for(let i = 0; i < vertexCount; i++) {
            const flag = buf1.readUnsignedByte();
            let deltaVertX = 0;
            if((flag & 1) !== 0) {
                deltaVertX = buf2.readSmart2();
            }

            let deltaVertY = 0;
            if((flag & 2) !== 0) {
                deltaVertY = buf3.readSmart2();
            }

            let deltaVertZ = 0;
            if((flag & 4) !== 0) {
                deltaVertZ = buf4.readSmart2();
            }

            this.verticesX[i] = lastVertX + deltaVertX;
            this.verticesY[i] = lastVertY + deltaVertY;
            this.verticesZ[i] = lastVertZ + deltaVertZ;
            lastVertX = this.verticesX[i];
            lastVertY = this.verticesY[i];
            lastVertZ = this.verticesZ[i];
            if(hasVertexSkins === 1 && this.vertexSkins) {
                this.vertexSkins[i] = buf5.readUnsignedByte();
            }
        }

        buf1.offset = faceColorsOffset;
        buf2.offset = vertexFlagsOffset;
        buf3.offset = facePrioritiesOffset;
        buf4.offset = faceAlphasOffset;
        buf5.offset = faceSkinsOffset;
        buf6.offset = faceMaterialsOffset;
        buf7.offset = faceTextureIndicesOffset;

        for(let i = 0; i < faceCount; i++) {
            this.faceColors[i] = buf1.readUnsignedShort();
            if(hasFaceRenderTypes && this.faceRenderTypes) {
                this.faceRenderTypes[i] = buf2.readByte();
            }

            if(modelPriority === 255) {
                this.faceRenderPriorities[i] = buf3.readByte();
            }

            if(hasFaceAlpha === 1) {
                this.faceAlphas[i] = buf4.readByte();
            }

            if(hasFaceSkins === 1 && this.faceSkins) {
                this.faceSkins[i] = buf5.readUnsignedByte();
            }

            if(hasFaceTextures === 1 && this.faceTextures) {
                this.faceTextures[i] = buf6.readUnsignedShort() - 1;
            }

            if(this.textureCoords) {
                if(this.faceTextures && this.faceTextures[i] !== -1) {
                    this.textureCoords[i] = buf7.readUnsignedByte() - 1;
                } else {
                    this.textureCoords[i] = -1;
                }
            }
        }

        buf1.offset = faceIndicesOffset;
        buf2.offset = faceCompressTypeOffset;
        let index1 = 0;
        let index2 = 0;
        let index3 = 0;
        let var54 = 0;

        this.usedVertexCount = -1;
        for(let i = 0; i < faceCount; i++) {
            const type = buf2.readUnsignedByte();
            if(type === 1) {
                index1 = buf1.readSmart2() + var54;
                index2 = buf1.readSmart2() + index1;
                index3 = buf1.readSmart2() + index2;
                var54 = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index1 > this.usedVertexCount) {
                    this.usedVertexCount = index1;
                }
                if(index2 > this.usedVertexCount) {
                    this.usedVertexCount = index2;
                }
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 2) {
                index2 = index3;
                index3 = buf1.readSmart2() + var54;
                var54 = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 3) {
                index1 = index3;
                index3 = buf1.readSmart2() + var54;
                var54 = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 4) {
                const var57 = index1;
                index1 = index2;
                index2 = var57;
                index3 = buf1.readSmart2() + var54;
                var54 = index3;
                this.indices1[i] = index1;
                this.indices2[i] = var57;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }
        }
        this.usedVertexCount++;

        buf1.offset = simpleTexturesOffset;
        buf2.offset = complexTexturesOffset;
        buf3.offset = texturesScalesOffset;
        buf4.offset = texturesRotationOffset;
        buf5.offset = texturesDirectionOffset;
        buf6.offset = texturesTranslationOffset;

        this.decodeTextureMapping(buf1, buf2, buf3, buf4, buf5, buf6);

        buf1.offset = offset;

        if(this.version >= 13) {
            this.scaleDown(2);
        }

        // const var55 = buf1.readUnsignedByte();
        // if(var55 !== 0) {
        //     // new ModelData0();
        //     buf1.readUnsignedShort();
        //     buf1.readUnsignedShort();
        //     buf1.readUnsignedShort();
        //     buf1.readInt();
        // }
    }

    decodeTextureMapping(
        simpleBuffer,
        complexBuffer,
        scaleBuffer,
        rotationBuffer,
        directionBuffer,
        translationBuffer,
) {
        for(let i = 0; i < this.textureFaceCount; i++) {
            const type = this.textureRenderTypes[i] & 0xff;
            if(type === 0) {
                this.textureMappingP[i] = simpleBuffer.readUnsignedShort();
                this.textureMappingM[i] = simpleBuffer.readUnsignedShort();
                this.textureMappingN[i] = simpleBuffer.readUnsignedShort();
            }
            if(type === 1) {
                this.textureMappingP[i] = complexBuffer.readUnsignedShort();
                this.textureMappingM[i] = complexBuffer.readUnsignedShort();
                this.textureMappingN[i] = complexBuffer.readUnsignedShort();
                if(this.version < 15) {
                    this.textureScaleX[i] = scaleBuffer.readUnsignedShort();
                    if(this.version >= 14) {
                        this.textureScaleY[i] = scaleBuffer.readMedium();
                    } else {
                        this.textureScaleY[i] = scaleBuffer.readUnsignedShort();
                    }
                    this.textureScaleZ[i] = scaleBuffer.readUnsignedShort();
                } else {
                    this.textureScaleX[i] = scaleBuffer.readMedium();
                    this.textureScaleY[i] = scaleBuffer.readMedium();
                    this.textureScaleZ[i] = scaleBuffer.readMedium();
                }
                this.textureRotation[i] = rotationBuffer.readByte();
                this.textureDirection[i] = directionBuffer.readByte();
                this.textureSpeed[i] = translationBuffer.readByte();
            }
            if(type === 2) {
                this.textureMappingP[i] = complexBuffer.readUnsignedShort();
                this.textureMappingM[i] = complexBuffer.readUnsignedShort();
                this.textureMappingN[i] = complexBuffer.readUnsignedShort();
                if(this.version < 15) {
                    this.textureScaleX[i] = scaleBuffer.readUnsignedShort();
                    if(this.version >= 14) {
                        this.textureScaleY[i] = scaleBuffer.readMedium();
                    } else {
                        this.textureScaleY[i] = scaleBuffer.readUnsignedShort();
                    }
                    this.textureScaleZ[i] = scaleBuffer.readUnsignedShort();
                } else {
                    this.textureScaleX[i] = scaleBuffer.readMedium();
                    this.textureScaleY[i] = scaleBuffer.readMedium();
                    this.textureScaleZ[i] = scaleBuffer.readMedium();
                }
                this.textureRotation[i] = rotationBuffer.readByte();
                this.textureDirection[i] = directionBuffer.readByte();
                this.textureSpeed[i] = translationBuffer.readByte();
                this.textureTransU[i] = translationBuffer.readByte();
                this.textureTransV[i] = translationBuffer.readByte();
            }
            if(type === 3) {
                // same as 1, TODO: combine
                this.textureMappingP[i] = complexBuffer.readUnsignedShort();
                this.textureMappingM[i] = complexBuffer.readUnsignedShort();
                this.textureMappingN[i] = complexBuffer.readUnsignedShort();
                if(this.version < 15) {
                    this.textureScaleX[i] = scaleBuffer.readUnsignedShort();
                    if(this.version >= 14) {
                        this.textureScaleY[i] = scaleBuffer.readMedium();
                    } else {
                        this.textureScaleY[i] = scaleBuffer.readUnsignedShort();
                    }
                    this.textureScaleZ[i] = scaleBuffer.readUnsignedShort();
                } else {
                    this.textureScaleX[i] = scaleBuffer.readMedium();
                    this.textureScaleY[i] = scaleBuffer.readMedium();
                    this.textureScaleZ[i] = scaleBuffer.readMedium();
                }
                this.textureRotation[i] = rotationBuffer.readByte();
                this.textureDirection[i] = directionBuffer.readByte();
                this.textureSpeed[i] = translationBuffer.readByte();
            }
        }
    }

    decodeOld(data) {
        this.version = 0;
        let hasRenderType = false;
        let isTextured = false;
        const buf1 = new ByteBuffer(data);
        const buf2 = new ByteBuffer(data);
        const buf3 = new ByteBuffer(data);
        const buf4 = new ByteBuffer(data);
        const buf5 = new ByteBuffer(data);
        buf1.offset = data.length - 18;
        const vertexCount = buf1.readUnsignedShort();
        const faceCount = buf1.readUnsignedShort();
        const texTriangleCount = buf1.readUnsignedByte();
        const usesTextures = buf1.readUnsignedByte();
        const var13 = buf1.readUnsignedByte();
        const var14 = buf1.readUnsignedByte();
        const var15 = buf1.readUnsignedByte();
        const var16 = buf1.readUnsignedByte();
        const var17 = buf1.readUnsignedShort();
        const var18 = buf1.readUnsignedShort();
        const var19 = buf1.readUnsignedShort();
        const var20 = buf1.readUnsignedShort();
        let var21 = 0;
        let var45 = var21 + vertexCount;
        let var23 = var45;
        var45 += faceCount;
        const var24 = var45;
        if(var13 === 255) {
            var45 += faceCount;
        }

        const var25 = var45;
        if(var15 === 1) {
            var45 += faceCount;
        }

        const var26 = var45;
        if(usesTextures === 1) {
            var45 += faceCount;
        }

        const var27 = var45;
        if(var16 === 1) {
            var45 += vertexCount;
        }

        const var28 = var45;
        if(var14 === 1) {
            var45 += faceCount;
        }

        const var29 = var45;
        var45 += var20;
        const var30 = var45;
        var45 += faceCount * 2;
        const var31 = var45;
        var45 += texTriangleCount * 6;
        const var32 = var45;
        var45 += var17;
        const var33 = var45;
        var45 += var18;
        // const var10000 = var45 + var19;
        this.verticesCount = vertexCount;
        this.faceCount = faceCount;
        this.textureFaceCount = texTriangleCount;
        this.verticesX = new Int32Array(vertexCount);
        this.verticesY = new Int32Array(vertexCount);
        this.verticesZ = new Int32Array(vertexCount);
        this.indices1 = new Int32Array(faceCount);
        this.indices2 = new Int32Array(faceCount);
        this.indices3 = new Int32Array(faceCount);
        if(texTriangleCount > 0) {
            this.textureRenderTypes = new Int8Array(texTriangleCount);
            this.textureMappingP = new Int16Array(texTriangleCount);
            this.textureMappingM = new Int16Array(texTriangleCount);
            this.textureMappingN = new Int16Array(texTriangleCount);
        }

        if(var16 === 1) {
            this.vertexSkins = new Int32Array(vertexCount);
        }

        if(usesTextures === 1) {
            this.faceRenderTypes = new Int8Array(faceCount);
            this.textureCoords = new Int8Array(faceCount);
            this.faceTextures = new Int16Array(faceCount);
        }

        if(var13 === 255) {
            this.faceRenderPriorities = new Int8Array(faceCount);
        } else {
            this.priority = var13;
        }

        if(var14 === 1) {
            this.faceAlphas = new Int8Array(faceCount);
        }

        if(var15 === 1) {
            this.faceSkins = new Int32Array(faceCount);
        }

        this.faceColors = new Uint16Array(faceCount);
        buf1.offset = var21;
        buf2.offset = var32;
        buf3.offset = var33;
        buf4.offset = var45;
        buf5.offset = var27;
        let lastVertX = 0;
        let lastVertY = 0;
        let lastVertZ = 0;

        for(let i = 0; i < vertexCount; i++) {
            const flag = buf1.readUnsignedByte();
            let deltaVertX = 0;
            if((flag & 1) !== 0) {
                deltaVertX = buf2.readSmart2();
            }

            let deltaVertY = 0;
            if((flag & 2) !== 0) {
                deltaVertY = buf3.readSmart2();
            }

            let deltaVertZ = 0;
            if((flag & 4) !== 0) {
                deltaVertZ = buf4.readSmart2();
            }

            this.verticesX[i] = lastVertX + deltaVertX;
            this.verticesY[i] = lastVertY + deltaVertY;
            this.verticesZ[i] = lastVertZ + deltaVertZ;
            lastVertX = this.verticesX[i];
            lastVertY = this.verticesY[i];
            lastVertZ = this.verticesZ[i];
            if(var16 === 1 && this.vertexSkins) {
                this.vertexSkins[i] = buf5.readUnsignedByte();
            }
        }

        buf1.offset = var30;
        buf2.offset = var26;
        buf3.offset = var24;
        buf4.offset = var28;
        buf5.offset = var25;

        for(let i = 0; i < faceCount; i++) {
            this.faceColors[i] = buf1.readUnsignedShort();
            if(
                usesTextures === 1 &&
                this.faceRenderTypes &&
                this.textureCoords &&
                this.faceTextures
) {
                const flag = buf2.readUnsignedByte();
                if((flag & 1) === 1) {
                    this.faceRenderTypes[i] = 1;
                    hasRenderType = true;
                } else {
                    this.faceRenderTypes[i] = 0;
                }

                if((flag & 2) === 2) {
                    this.textureCoords[i] = flag >> 2;
                    this.faceTextures[i] = this.faceColors[i];
                    this.faceColors[i] = 127;
                    if(this.faceTextures[i] !== -1) {
                        isTextured = true;
                    }
                } else {
                    this.textureCoords[i] = -1;
                    this.faceTextures[i] = -1;
                }
            }

            if(var13 === 255) {
                this.faceRenderPriorities[i] = buf3.readByte();
            }

            if(var14 === 1) {
                this.faceAlphas[i] = buf4.readByte();
            }

            if(var15 === 1 && this.faceSkins) {
                this.faceSkins[i] = buf5.readUnsignedByte();
            }
        }

        buf1.offset = var29;
        buf2.offset = var23;
        let index1 = 0;
        let index2 = 0;
        let index3 = 0;
        let lastIndex = 0;

        this.usedVertexCount = -1;
        for(let i = 0; i < faceCount; i++) {
            const type = buf2.readUnsignedByte();
            if(type === 1) {
                index1 = buf1.readSmart2() + lastIndex;
                index2 = buf1.readSmart2() + index1;
                index3 = buf1.readSmart2() + index2;
                lastIndex = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index1 > this.usedVertexCount) {
                    this.usedVertexCount = index1;
                }
                if(index2 > this.usedVertexCount) {
                    this.usedVertexCount = index2;
                }
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 2) {
                index2 = index3;
                index3 = buf1.readSmart2() + lastIndex;
                lastIndex = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 3) {
                index1 = index3;
                index3 = buf1.readSmart2() + lastIndex;
                lastIndex = index3;
                this.indices1[i] = index1;
                this.indices2[i] = index2;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }

            if(type === 4) {
                const var44 = index1;
                index1 = index2;
                index2 = var44;
                index3 = buf1.readSmart2() + lastIndex;
                lastIndex = index3;
                this.indices1[i] = index1;
                this.indices2[i] = var44;
                this.indices3[i] = index3;
                if(index3 > this.usedVertexCount) {
                    this.usedVertexCount = index3;
                }
            }
        }
        this.usedVertexCount++;

        buf1.offset = var31;

        for(let i = 0; i < texTriangleCount; i++) {
            this.textureRenderTypes[i] = 0;
            this.textureMappingP[i] = buf1.readUnsignedShort();
            this.textureMappingM[i] = buf1.readUnsignedShort();
            this.textureMappingN[i] = buf1.readUnsignedShort();
        }

        if(this.textureCoords) {
            let hasValidTexFace = false;

            for(let i = 0; i < faceCount; i++) {
                const index = this.textureCoords[i] & 255;
                if(index !== 255) {
                    if(
                        this.indices1[i] === (this.textureMappingP[index] & 0xffff) &&
                        this.indices2[i] === (this.textureMappingM[index] & 0xffff) &&
                        this.indices3[i] === (this.textureMappingN[index] & 0xffff)
) {
                        this.textureCoords[i] = -1;
                    } else {
                        hasValidTexFace = true;
                    }
                }
            }

            if(!hasValidTexFace) {
                this.textureCoords = undefined;
            }
        }

        if(!isTextured) {
            this.faceTextures = undefined;
        }

        if(!hasRenderType) {
            this.faceRenderTypes = undefined;
        }
    }

    invalidate() {
        this.normals = undefined;
        this.mergedNormals = undefined;
        this.faceNormals = undefined;
        this.isBoundsCalculated = false;
    }

    calculateVertexNormals() {
        if (this.normals) return;
        this.normals = Array.from({length: this.usedVertexCount}, () => ({x: 0, y: 0, z: 0, magnitude: 0}));
        const heights = this.contourVerticesY ?? this.verticesY;
        for (let i = 0; i < this.faceCount; i++) {
            const a = this.indices1[i], b = this.indices2[i], c = this.indices3[i];
            const ux = this.verticesX[b] - this.verticesX[a], uy = heights[b] - heights[a];
            const uz = this.verticesZ[b] - this.verticesZ[a];
            const vx = this.verticesX[c] - this.verticesX[a], vy = heights[c] - heights[a];
            const vz = this.verticesZ[c] - this.verticesZ[a];
            let x = uy * vz - vy * uz, y = uz * vx - vz * ux, z = ux * vy - vx * uy;
            while (Math.max(Math.abs(x), Math.abs(y), Math.abs(z)) > 8192) {
                x >>= 1;
                y >>= 1;
                z >>= 1;
            }
            const length = Math.trunc(Math.sqrt(x * x + y * y + z * z)) || 1;
            x = Math.trunc(x * 256 / length);
            y = Math.trunc(y * 256 / length);
            z = Math.trunc(z * 256 / length);
            const type = this.faceRenderTypes?.[i] ?? 0;
            if (type === 0) {
                for (const vertex of [a, b, c]) {
                    const normal = this.normals[vertex];
                    normal.x += x;
                    normal.y += y;
                    normal.z += z;
                    normal.magnitude++;
                }
            } else if (type === 1) {
                this.faceNormals ??= new Array(this.faceCount);
                this.faceNormals[i] = {x, y, z};
            }
        }
    }

    light(ambient, contrast, lightX, lightY, lightZ) {
        this.calculateVertexNormals();
        const intensity = (Math.trunc(Math.hypot(lightX, lightY, lightZ)) * contrast) >> 8;
        const dot = n => lightX * n.x + lightY * n.y + lightZ * n.z;
        const smoothLight = vertex => {
            const n = this.mergedNormals?.[vertex] ?? this.normals[vertex];
            return ambient + ((dot(n) / (intensity * n.magnitude)) | 0);
        };
        const shade = (color, light, textured) => {
            if (textured) return Math.max(2, Math.min(126, light));
            const brightness = Math.max(2, Math.min(126, ((color & 127) * light) >> 7));
            return (light << 17) | (color & 0xff80) | brightness;
        };
        const faceColors1 = new Int32Array(this.faceCount);
        const faceColors2 = new Int32Array(this.faceCount);
        const faceColors3 = new Int32Array(this.faceCount);
        for (let i = 0; i < this.faceCount; i++) {
            let type = this.faceRenderTypes?.[i] ?? 0;
            const alpha = this.faceAlphas?.[i];
            if (alpha === -2) type = 3;
            if (alpha === -1) type = 2;
            const textured = (this.faceTextures?.[i] ?? -1) !== -1;
            const color = this.faceColors[i];
            if (type === 0) {
                faceColors1[i] = shade(color, smoothLight(this.indices1[i]), textured);
                faceColors2[i] = shade(color, smoothLight(this.indices2[i]), textured);
                faceColors3[i] = shade(color, smoothLight(this.indices3[i]), textured);
            } else if (type === 1) {
                const light = ambient + ((dot(this.faceNormals[i]) / (intensity + (intensity >> 1))) | 0);
                faceColors1[i] = shade(color, light, textured);
                faceColors3[i] = -1;
            } else if (type === 3 && !textured) {
                faceColors1[i] = 128;
                faceColors3[i] = -1;
            } else {
                faceColors3[i] = -2;
            }
        }
        // Keep the geometry and texture mappings for the instance upload stage.
        const {normals, faceNormals, mergedNormals, ...geometry} = this;
        return Object.assign(new Model(), geometry, {faceColors1, faceColors2, faceColors3,
            uvs: computeTextureCoords(this)});
    }

    rotate90() {
        for (let i = 0; i < this.verticesCount; i++) {
            const temp = this.verticesX[i];
            this.verticesX[i] = this.verticesZ[i];
            this.verticesZ[i] = -temp;
        }

        this.invalidate();
    }

    rotate180() {
        for (let i = 0; i < this.verticesCount; i++) {
            this.verticesX[i] = -this.verticesX[i];
            this.verticesZ[i] = -this.verticesZ[i];
        }

        this.invalidate();
    }

    rotate270() {
        for (let i = 0; i < this.verticesCount; i++) {
            const temp = this.verticesZ[i];
            this.verticesZ[i] = this.verticesX[i];
            this.verticesX[i] = -temp;
        }

        this.invalidate();
    }

    translate(x, y, z) {
        for (let i = 0; i < this.verticesCount; i++) {
            this.verticesX[i] += x;
            this.verticesY[i] += y;
            this.verticesZ[i] += z;
        }

        this.invalidate();
    }

    mirror() {
        for (let i = 0; i < this.verticesCount; i++) {
            this.verticesZ[i] = -this.verticesZ[i];
        }

        for (let i = 0; i < this.faceCount; i++) {
            const temp = this.indices1[i];
            this.indices1[i] = this.indices3[i];
            this.indices3[i] = temp;
        }

        this.invalidate();
    }

    resize(resizeX, resizeY, resizeZ) {
        for (let i = 0; i < this.verticesCount; i++) {
            this.verticesX[i] = ((this.verticesX[i] * resizeX) / 128) | 0;
            this.verticesY[i] = ((this.verticesY[i] * resizeY) / 128) | 0;
            this.verticesZ[i] = ((this.verticesZ[i] * resizeZ) / 128) | 0;
        }

        this.invalidate();
    }

    recolor(from, to) {
        for(let i = 0; i < this.faceCount; i++) {
            if(this.faceColors[i] === from) {
                this.faceColors[i] = to;
            }
        }
    }

    retexture(from, to) {
        if(this.faceTextures) {
            for(let i = 0; i < this.faceCount; i++) {
                if(this.faceTextures[i] === from) {
                    this.faceTextures[i] = to;
                }
            }
        }
    }

}

// Bridge native ModelData to the existing scenery and actor geometry inputs.
export function renderMesh(model, actor = false) {
    const mesh = { vertices: [], faces: [], materials: {} };
    if (actor) Object.assign(mesh, {skins: [], boneWeights: [], faceSkins: [], faceAlphas: []});
    if (model.faceBias) mesh.faceBias = model.faceBias;
    if (model.faceRenderPriorities) mesh.facePriorities = actor ? model.faceRenderPriorities : {};
    else if (!actor && model.priority) mesh.priority = model.priority;
    if (!actor && model.faceSkins) mesh.hasFaceSkins = true;
    for (let i = 0; i < model.verticesCount; i++) {
        mesh.vertices.push(model.verticesX[i], model.verticesY[i], model.verticesZ[i]);
        if (!actor) continue;
        mesh.skins.push(model.vertexSkins?.[i] ?? -1);
        const weights = model.animMayaScales?.[i];
        mesh.boneWeights.push(Array.from(model.animMayaGroups?.[i] ?? [], (bone, j) => [bone, weights[j]]));
    }
    for (let i = 0; i < model.faceCount; i++) {
        const a = model.indices1[i], b = model.indices2[i], c = model.indices3[i];
        const texture = model.faceTextures?.[i] ?? -1;
        const transparency = (model.faceAlphas?.[i] ?? 0) & 255;
        const kind = model.faceRenderTypes?.[i] ?? 0;
        let color = model.faceColors[i];
        if (transparency === 255 || (transparency === 254 && texture !== -1) || (transparency !== 254 && kind === 2))
            (mesh.hiddenFaces ??= {})[i] = true;
        if (kind === 1 || (transparency === 254 && texture === -1)) (mesh.flatFaces ??= {})[i] = true;
        if (transparency === 254 && texture === -1) color = 128;
        if (transparency > 1 && !mesh.hiddenFaces?.[i]) (mesh.faceOpacities ??= {})[i] = 256 - transparency;
        if (texture !== -1) {
            const coord = model.textureCoords?.[i] ?? -1;
            const index = coord & 255;
            mesh.materials[i] = coord !== -1 && model.textureRenderTypes[index] === 0
                ? [texture, model.textureMappingP[index] & 65535, model.textureMappingM[index] & 65535,
                    model.textureMappingN[index] & 65535] : [texture, a, b, c];
        }
        mesh.faces.push(a, b, c, color);
        if (actor) {
            mesh.faceAlphas.push(transparency);
            mesh.faceSkins.push(model.faceSkins?.[i] ?? -1);
        } else if (model.faceRenderPriorities?.[i]) {
            mesh.facePriorities[i] = model.faceRenderPriorities[i] & 255;
        }
    }
    return mesh;
}
