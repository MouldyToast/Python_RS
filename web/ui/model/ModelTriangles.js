// Adapted from TSPS 336722dc. See web/LICENSE-cache-model-reader.
/** Floats a vertex takes: x, y (picture pixels), depth, r, g, b (0-255; shade in r when textured), alpha (0-1), u, v. */
export const MODEL_VERTEX_FLOATS = 9;

/**
 * An interface model's triangles as Model2DRenderer projects and orders them, for the GPU to fill
 * (GLRenderer.renderModelTexture) instead of its software fill. The memory is kept between models.
 */
export class ModelTriangles {
    width = 0;
    height = 0;
    data = new Float32Array(MODEL_VERTEX_FLOATS * 3 * 1024);
    vertexCount = 0;
    runs = [];

    begin(width, height) {
        this.width = width;
        this.height = height;
        this.vertexCount = 0;
        this.runs.length = 0;
    }

    /** Starts a triangle, whose three vertices follow. */
    triangle(texture) {
        const last = this.runs[this.runs.length - 1];
        if (last && last.texture === texture) last.count += 3;
        else this.runs.push({ texture, first: this.vertexCount, count: 3 });
        const needed = (this.vertexCount + 3) * MODEL_VERTEX_FLOATS;
        if (needed > this.data.length) {
            const grown = new Float32Array(Math.max(needed, this.data.length * 2));
            grown.set(this.data);
            this.data = grown;
        }
    }

    vertex(x, y, z, r, g, b, alpha, u, v) {
        const data = this.data;
        let at = this.vertexCount++ * MODEL_VERTEX_FLOATS;
        data[at++] = x;
        data[at++] = y;
        data[at++] = z;
        data[at++] = r;
        data[at++] = g;
        data[at++] = b;
        data[at++] = alpha;
        data[at++] = u;
        data[at] = v;
    }
}
