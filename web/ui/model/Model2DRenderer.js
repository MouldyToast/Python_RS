// Widget model projection adapted from TSPS. See web/LICENSE-cache-model-reader.
import { Model } from "../../rs/model/Model.js";
import { renderMesh } from "../../rs/model/ModelData.js";
import { animationModel, copyAnimated } from "../../rs/model/ModelAnimation.js";
import { animateFrame } from "../../rs/model/seq/FrameInterpolation.js";
import { HSL_RGB_MAP } from "../../rs/util/ColorUtil.js";

const SCALE = Math.PI / 1024;
const sine = angle => Math.trunc(Math.sin((angle & 2047) * SCALE) * 65536);
const cosine = angle => Math.trunc(Math.cos((angle & 2047) * SCALE) * 65536);
const edge = (a, b, x, y) => (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
const paletteRgb = hsl => {
    const rgb = HSL_RGB_MAP[hsl & 65535];
    return [rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255];
};

function rasterizeFaces(image, faces, model, left, top) {
    for (const {a, b, c, index} of faces) {
        const area = edge(a, b, c[0], c[1]);
        const alpha = (255 - ((model.faceAlphas?.[index] ?? 0) & 255)) / 255;
        const first = model.faceColors1[index];
        const third = model.faceColors3[index];
        const second = third === -1 ? first : model.faceColors2[index];
        const colors = [first, second, third === -1 ? first : third].map(paletteRgb);
        const x0 = Math.min(a[0], b[0], c[0]), x1 = Math.max(a[0], b[0], c[0]);
        const y0 = Math.min(a[1], b[1], c[1]), y1 = Math.max(a[1], b[1], c[1]);
        for (let y = y0; y < y1; y++) {
            for (let x = x0; x < x1; x++) {
                const wa = edge(b, c, x + 0.5, y + 0.5) / area;
                const wb = edge(c, a, x + 0.5, y + 0.5) / area;
                const wc = 1 - wa - wb;
                if (wa < 0 || wb < 0 || wc < -1e-10) continue;
                const pixel = ((y - top) * image.width + x - left) * 4;
                const back = image.data[pixel + 3] / 255 * (1 - alpha);
                const out = alpha + back;
                if (out <= 0) continue;
                for (let channel = 0; channel < 3; channel++) {
                    const shade = colors[0][channel] * wa + colors[1][channel] * wb + colors[2][channel] * wc;
                    image.data[pixel + channel] = (shade * alpha + image.data[pixel + channel] * back) / out;
                }
                image.data[pixel + 3] = out * 255;
            }
        }
    }
}

// Draw far bins first, inserting the two special priority bands at the
// average depths of bands 1/2, 3/4 and 6/8 (TSPS Model2DRenderer).
function orderFaces(faces, model) {
    faces.sort((a, b) => b.depth - a.depth);
    const priorities = model.faceRenderLayers ?? model.faceRenderPriorities;
    if (!priorities) return faces;
    const bands = Array.from({length: 12}, () => []);
    for (const face of faces) bands[priorities[face.index] & 255].push(face);
    const average = (i, j) => {
        const pair = bands[i].concat(bands[j]);
        return pair.reduce((sum, f) => sum + f.depth, 0) / (pair.length || 1);
    };
    const thresholds = {0: average(1, 2), 3: average(3, 4), 5: average(6, 8)};
    const overlays = bands[10].concat(bands[11]);
    const ordered = [];
    let at = 0;
    for (let p = 0; p < 10; p++) {
        while (at < overlays.length && overlays[at].depth > thresholds[p]) ordered.push(overlays[at++]);
        ordered.push(...bands[p]);
    }
    return ordered.concat(overlays.slice(at));
}

function fillTriangles(triangles, model, faces, left, top) {
    for (const {a, b, c, index} of faces) {
        const alpha = (255 - ((model.faceAlphas?.[index] ?? 0) & 255)) / 255;
        const texture = model.textures?.get(model.faceTextures[index]);
        const first = model.faceColors1[index];
        const third = model.faceColors3[index];
        triangles.triangle(texture);
        const vertex = (p, shade, offset) => {
            const rgb = HSL_RGB_MAP[shade & 65535];
            const uv = index * 6 + offset;
            triangles.vertex(p[0] - left, p[1] - top, p[2],
                texture ? shade : rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, alpha,
                model.uvs?.[uv] ?? 0, model.uvs?.[uv + 1] ?? 0);
        };
        vertex(a, first, 0);
        vertex(b, third === -1 ? first : model.faceColors2[index], 2);
        vertex(c, third === -1 ? first : third, 4);
    }
}

export class Model2DRenderer {
    constructor(loader, renderer, requestRender) {
        this.loader = loader;
        this.renderer = renderer;
        this.requestRender = requestRender;
        this.models = new Map();
        this.textures = new Map();
        this.animatedModelMemo = new Map();
        this.rigs = new WeakMap();
    }

    invalidatePaletteCaches() {
        for (const {texture} of this.textures.values()) this.renderer.gl.deleteTexture(texture);
        this.textures.clear();
        for (const {image} of this.animatedModelMemo.values()) this.renderer.gl.deleteTexture(image.texture);
        this.animatedModelMemo.clear();
    }

    renderToCanvasExtents(widget, modelId) {
        if (modelId < 0) return;
        if (!this.models.has(modelId)) {
            this.models.set(modelId, null);
            this.loader.getModel(modelId).then(data => {
                if (data) this.models.set(modelId, data.light(64, 768, -50, -10, -50));
                this.requestRender();
            }).catch(error => console.warn("Could not load widget model", modelId, error));
        }
        const model = this.models.get(modelId);
        if (!model) return;
        return this.renderModelExtents(model, widget, modelId);
    }

    renderModelInstanceToCanvasExtents(model, widget) {
        return this.renderModelExtents(model, widget, [widget.sequenceId, widget.modelFrame].join(":"), true);
    }

    applySequence(model, sequenceId, frame) {
        if (!(sequenceId >= 0)) return model;
        const seq = this.seqTypeLoader.load(sequenceId);
        if (!seq) return model;
        let rig = this.rigs.get(model);
        if (!rig) {
            rig = animationModel(renderMesh(model, true));
            this.rigs.set(model, rig);
        }
        const animated = copyAnimated(rig, false);
        if (seq.skeletalId >= 0) {
            const skeletal = this.skeletalSeqLoader.load(seq.skeletalId);
            if (!skeletal) return model;
            animated.animateSkeletal(skeletal.frameAt(frame % seq.skeletalDuration));
        } else {
            if (!seq.frameIds?.length) return model;
            const index = frame >= 0 && frame < seq.frameIds.length ? frame : 0;
            const base = this.seqFrameLoader.load(seq.frameIds[index]);
            const overlayId = seq.chatFrameIds?.[index];
            const overlay = overlayId != null && (overlayId & 65535) !== 65535
                ? this.seqFrameLoader.load(overlayId) : undefined;
            if (!base) return model;
            animateFrame(animated, base);
            if (overlay) {
                animated.resetAnimateOrigin();
                animateFrame(animated, overlay);
            }
        }
        const {vertices, faces} = animated.finish();
        const pose = Model.copyAnimated(model);
        for (let i = 0; i < pose.verticesCount; i++) {
            pose.verticesX[i] = vertices[3 * i];
            pose.verticesY[i] = vertices[3 * i + 1];
            pose.verticesZ[i] = vertices[3 * i + 2];
        }
        pose.faceAlphas = animated.faceAlphas;
        if (faces !== rig.mesh.faces) {
            for (const field of ["faceColors1", "faceColors2", "faceColors3"]) {
                pose[field] = model[field].slice();
                for (let i = 0; i < pose.faceCount; i++) {
                    const hsl = faces[4 * i + 3];
                    if (hsl === model.faceColors[i] || pose[field][i] < 0) continue;
                    const light = pose[field][i] >> 17;
                    pose[field][i] = (hsl & 0xff80) | Math.max(2, Math.min(126, ((hsl & 127) * light) >> 7));
                }
            }
        }
        return pose;
    }

    renderModelExtents(model, widget, modelId, portrait = false) {
        const angles = [widget.rotationX ?? 0, widget.rotationY ?? 0, widget.rotationZ ?? 0];
        const zoom = widget.modelZoom || 2000;
        const ox = widget.modelOffsetX ?? 0, oy = widget.modelOffsetY ?? 0;
        const key = [modelId, ...angles, zoom, ox, oy, Number(widget.modelOrthog)].join(":");
        if (!portrait && this.textures.has(key)) return this.textures.get(key);
        const previous = portrait && this.animatedModelMemo.get(widget.uid);
        if (previous?.base === model && previous.key === key) return previous.image;
        const base = model;
        if (portrait) model = this.applySequence(base, widget.sequenceId, widget.modelFrame ?? 0);

        const [sinX, sinY, sinZ] = angles.map(sine);
        const [cosX, cosY, cosZ] = angles.map(cosine);
        const translateY = ((zoom * sinX) >> 16) + oy;
        const translateZ = ((zoom * cosX) >> 16) + oy;
        const originDepth = (translateY * sinX + translateZ * cosX) >> 16;
        const projected = Array.from({length: model.verticesCount ?? model.verticesX.length}, (_, index) => {
            let x = model.verticesX[index], y = model.verticesY[index], z = model.verticesZ[index];
            [x, y] = [(y * sinZ + x * cosZ) >> 16, (y * cosZ - x * sinZ) >> 16];
            [x, z] = [(z * sinY + x * cosY) >> 16, (z * cosY - x * sinY) >> 16];
            x += ox;
            y += translateY;
            z += translateZ;
            const screenY = (y * cosX - z * sinX) >> 16;
            const depth = (y * sinX + z * cosX) >> 16;
            if (!widget.modelOrthog && depth <= (portrait ? 1 : 50)) return null;
            const denominator = widget.modelOrthog ? Math.max(100, zoom) : depth;
            return [Math.trunc(x * 512 / denominator), Math.trunc(screenY * 512 / denominator), depth];
        });
        const points = projected.filter(Boolean);
        if (!points.length) return;
        const left = Math.min(...points.map(point => point[0]));
        const top = Math.min(...points.map(point => point[1]));
        const width = Math.max(...points.map(point => point[0])) - left + 1;
        const height = Math.max(...points.map(point => point[1])) - top + 1;
        if (width > 1024 || height > 1024) return;

        let faces = [];
        for (let index = 0; index < model.faceCount; index++) {
            const a = projected[model.indices1[index]], b = projected[model.indices2[index]], c = projected[model.indices3[index]];
            if (!a || !b || !c || model.faceColors3[index] === -2) continue;
            if ((a[0] - b[0]) * (c[1] - b[1]) - (a[1] - b[1]) * (c[0] - b[0]) <= 0) continue;
            const depth = a[2] + b[2] + c[2];
            faces.push({a, b, c, index, depth: portrait ? Math.trunc((depth - originDepth * 3) / 3) : depth});
        }
        if (portrait) faces = orderFaces(faces, model);
        else faces.sort((a, b) => b.depth - a.depth);
        let target;
        const triangles = portrait && this.renderer.modelTriangles;
        if (triangles) {
            triangles.begin(width, height);
            fillTriangles(triangles, model, faces, left, top);
            target = this.renderer.renderModelTexture(previous?.target, triangles);
        }
        let texture = target?.tex;
        if (!texture) {
            const pixels = new ImageData(width, height);
            rasterizeFaces(pixels, faces, model, left, top);
            texture = this.renderer.texture(pixels);
        }
        const image = {texture, x: left, y: top, width, height, premultiplied: !!target};
        if (portrait) {
            const memo = this.animatedModelMemo;
            if (previous && previous.image.texture !== texture) this.renderer.gl.deleteTexture(previous.image.texture);
            memo.set(widget.uid, {key, base, image, target});
            if (memo.size > 16) {
                const oldest = memo.keys().next().value;
                this.renderer.gl.deleteTexture(memo.get(oldest).image.texture);
                memo.delete(oldest);
            }
        } else {
            if (this.textures.size >= 64) {
                const oldest = this.textures.keys().next().value;
                this.renderer.gl.deleteTexture(this.textures.get(oldest).texture);
                this.textures.delete(oldest);
            }
            this.textures.set(key, image);
        }
        return image;
    }
}
