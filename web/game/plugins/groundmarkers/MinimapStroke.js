// A one-pixel BasicStroke around four integer minimap corners. Intersect
// offset edges at miter joins, then integrate the two contours together
// on Java2D's 256 by 8 antialias grid. Each pixel blends once.
export function markerStroke(points) {
    const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
    // BasicStroke miter limit 10 times the half-width can extend five pixels.
    const x = Math.min(...xs) - 5, y = Math.min(...ys) - 5;
    const width = Math.max(...xs) - x + 6, height = Math.max(...ys) - y + 6;
    const edges = [];
    points.forEach(([u, v], i) => {
        let dx = xs[(i + 1) & 3] - u;
        const dy = ys[(i + 1) & 3] - v;
        if (!dx && !dy) {
            if (i) return;
            dx = 1;
        }
        const len = Math.sqrt(dx * dx + dy * dy);
        edges.push([u + 0.5, v + 0.5, dy / len, -dx / len, dx, dy]);
    });
    const rows = Array.from({length: height * 8}, () => []);
    for (const side of [-0.5, 0.5]) {
        const contour = [];
        edges.forEach(([u, v, c, d, dx, dy], i) => {
            const [, , a, b, prevX, prevY] = edges[(i || edges.length) - 1];
            contour.push([u + side * a, v + side * b]);
            if (side * (a * d - b * c) > 0) {
                // Intersect the offset lines in canvas coordinates. Marlin
                // tests the squared length after rounding this intersection.
                const ax = u - prevX + side * a, ay = v - prevY + side * b;
                const bx = u + dx + side * c, by = v + dy + side * d;
                const ex = u + side * a - ax, ey = v + side * b - ay;
                const fx = u + side * c - bx, fy = v + side * d - by;
                const t = (fx * (ay - by) - fy * (ax - bx)) / (ex * fy - fx * ey);
                const mx = ax + t * ex, my = ay + t * ey;
                const dist = (mx - u) ** 2 + (my - v) ** 2;
                // Marlin omits the miter below half-width + 0.125.
                if (dist >= 0.625 ** 2 && dist < 25) contour.push([mx, my]);
            } else contour.push([u, v]);
            contour.push([u + side * c, v + side * d]);
        });
        let [a, b] = contour.at(-1);
        for (const [c, d] of contour) {
            const end = Math.ceil(Math.max(b, d) * 8 - 0.5);
            for (let row = Math.ceil(Math.min(b, d) * 8 - 0.5); row < end; row++) {
                const col = Math.floor((a + ((row + 0.5) / 8 - b) * (c - a) / (d - b)) * 256 + 0.5);
                rows[row - y * 8].push([col - x * 256, side * Math.sign(d - b)]);
            }
            a = c;
            b = d;
        }
    }
    const coverage = new Uint16Array(width * height);
    rows.forEach((edges, row) => {
        edges.sort((a, b) => a[0] - b[0]);
        let winding = 0, u;
        for (const [col, dir] of edges) {
            if (!winding) u = col;
            winding += dir;
            if (winding) continue;
            while (u < col) {
                const end = Math.min((u | 255) + 1, col);
                coverage[(row >> 3) * width + (u >> 8)] += end - u;
                u = end;
            }
        }
    });
    const alpha = Uint8Array.from(coverage, value => (value * 255 + 512) >> 11);
    return {x, y, width, height, alpha};
}

// Use one alpha ramp for all colours and zooms. Sampling its texel centres
// keeps a fractional display scale from rounding into the adjacent mask row.
export class MinimapStrokes {
    masks = new Map();
    vertices = new Float32Array(1024 * 24);
    length = 0;

    constructor(renderer) {
        this.renderer = renderer;
        const pixels = new ImageData(256, 1);
        pixels.data.fill(255);
        for (let i = 0; i < 256; i++) pixels.data[i * 4 + 3] = i;
        this.texture = renderer.texture(pixels);
    }

    add(points, color) {
        if (this.color !== color) this.flush();
        this.color = color;
        const key = points.join();
        let spans = this.masks.get(key);
        if (!spans) {
            spans = [];
            const mask = markerStroke(points);
            for (let i = 0; i < mask.alpha.length;) {
                const alpha = mask.alpha[i], start = i++;
                if (!alpha) continue;
                while (i % mask.width && mask.alpha[i] === alpha) i++;
                spans.push([mask.x + start % mask.width, mask.y + Math.floor(start / mask.width),
                    i - start, (alpha + 0.5) / 256]);
            }
            if (this.masks.size === 256) this.masks.delete(this.masks.keys().next().value);
            this.masks.set(key, spans);
        }
        const {scaleX, scaleY} = this.renderer;
        for (const [x, y, width, u] of spans) {
            if (this.length === this.vertices.length) this.flush();
            const l = pixelEdge(x, scaleX), r = pixelEdge(x + width, scaleX);
            const t = pixelEdge(y, scaleY), b = pixelEdge(y + 1, scaleY);
            this.vertices.set([
                l, t, u, 0.5, r, t, u, 0.5, r, b, u, 0.5,
                l, t, u, 0.5, r, b, u, 0.5, l, b, u, 0.5,
            ], this.length);
            this.length += 24;
        }
    }

    flush() {
        if (!this.length) return;
        const c = this.color;
        this.renderer.drawTextureBatch(this.texture, this.vertices.subarray(0, this.length),
            [(c >>> 16 & 255) / 255, (c >>> 8 & 255) / 255, (c & 255) / 255, (c >>> 24) / 255]);
        this.length = 0;
    }
}

// Include pixel centres on the near edge. Cancel canvas / viewport roundoff.
function pixelEdge(value, scale) {
    return Math.ceil(value * scale - 0.5 - 1e-9) / scale;
}
