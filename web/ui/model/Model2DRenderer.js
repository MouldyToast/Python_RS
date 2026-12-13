// Widget model projection adapted from TSPS. See web/LICENSE-cache-model-reader.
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

export class Model2DRenderer {
    constructor(loader, renderer, requestRender) {
        this.loader = loader;
        this.renderer = renderer;
        this.requestRender = requestRender;
        this.models = new Map();
        this.textures = new Map();
    }

    invalidatePaletteCaches() {
        for (const {texture} of this.textures.values()) this.renderer.gl.deleteTexture(texture);
        this.textures.clear();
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
        const angles = [widget.rotationX ?? 0, widget.rotationY ?? 0, widget.rotationZ ?? 0];
        const zoom = widget.modelZoom || 2000;
        const ox = widget.modelOffsetX ?? 0, oy = widget.modelOffsetY ?? 0;
        const key = [modelId, ...angles, zoom, ox, oy, Number(widget.modelOrthog)].join(":");
        if (this.textures.has(key)) return this.textures.get(key);

        const [sinX, sinY, sinZ] = angles.map(sine);
        const [cosX, cosY, cosZ] = angles.map(cosine);
        const translateY = ((zoom * sinX) >> 16) + oy;
        const translateZ = ((zoom * cosX) >> 16) + oy;
        const projected = Array.from(model.verticesX, (originalX, index) => {
            let x = originalX, y = model.verticesY[index], z = model.verticesZ[index];
            [x, y] = [(y * sinZ + x * cosZ) >> 16, (y * cosZ - x * sinZ) >> 16];
            [x, z] = [(z * sinY + x * cosY) >> 16, (z * cosY - x * sinY) >> 16];
            x += ox;
            y += translateY;
            z += translateZ;
            const screenY = (y * cosX - z * sinX) >> 16;
            const depth = (y * sinX + z * cosX) >> 16;
            if (!widget.modelOrthog && depth <= 50) return null;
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

        const faces = [];
        for (let index = 0; index < model.faceCount; index++) {
            const a = projected[model.indices1[index]], b = projected[model.indices2[index]], c = projected[model.indices3[index]];
            if (!a || !b || !c || model.faceColors3[index] === -2) continue;
            if ((a[0] - b[0]) * (c[1] - b[1]) - (a[1] - b[1]) * (c[0] - b[0]) <= 0) continue;
            faces.push({a, b, c, index, depth: a[2] + b[2] + c[2]});
        }
        faces.sort((a, b) => b.depth - a.depth);
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const image = new ImageData(width, height);
        rasterizeFaces(image, faces, model, left, top);
        canvas.getContext("2d").putImageData(image, 0, 0);
        if (this.textures.size >= 64) {
            const oldest = this.textures.keys().next().value;
            this.renderer.gl.deleteTexture(this.textures.get(oldest).texture);
            this.textures.delete(oldest);
        }
        const texture = {texture: this.renderer.texture(canvas), x: left, y: top, width, height};
        this.textures.set(key, texture);
        return texture;
    }
}
