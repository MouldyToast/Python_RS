// TSPS MinimapData writes opaque RGB PNG rows directly, without canvas idle encoding.
const crcTable = Uint32Array.from({length: 256}, (_, value) => {
    for (let bit = 0; bit < 8; bit++) value = (value >>> 1) ^ ((value & 1) ? 0xedb88320 : 0);
    return value;
});
const encoder = new TextEncoder();

function pngChunk(type, bytes) {
    const chunk = new Uint8Array(bytes.length + 12);
    const view = new DataView(chunk.buffer);
    view.setUint32(0, bytes.length);
    chunk.set(encoder.encode(type), 4);
    chunk.set(bytes, 8);
    let crc = -1;
    for (let i = 4; i < chunk.length - 4; i++) {
        crc = (crc >>> 8) ^ crcTable[(crc ^ chunk[i]) & 255];
    }
    view.setUint32(chunk.length - 4, ~crc);
    return chunk;
}

export async function loadMinimapBlob(renderer, square, level, neighbors, borderSize = 0, zoom = 4) {
    const endRaster = globalThis.sceneProbe?.span("raster");
    const pixels = await renderer.renderMinimap(square, level, neighbors, zoom, borderSize);
    endRaster?.();
    const endPng = globalThis.sceneProbe?.span("png");
    const width = (square.size ?? 64) * zoom;
    const border = Math.ceil(borderSize * zoom);
    const size = ((square.size ?? 64) - borderSize * 2) * zoom;
    const stride = size * 3 + 1;
    const rows = new Uint8Array(size * stride);
    for (let y = 0; y < size; y++) {
        let dest = y * stride + 1;
        let source = (y + border) * width + border;
        for (let x = 0; x < size; x++) {
            const pixel = pixels[source++];
            rows[dest++] = pixel >>> 16;
            rows[dest++] = pixel >>> 8;
            rows[dest++] = pixel;
        }
    }
    const header = new Uint8Array(13);
    const view = new DataView(header.buffer);
    view.setUint32(0, size);
    view.setUint32(4, size);
    header[8] = 8;
    header[9] = 2;
    const compressed = await new Response(new Blob([rows]).stream().pipeThrough(new CompressionStream("deflate"))).arrayBuffer();
    const result = new Blob([new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), pngChunk("IHDR", header),
        pngChunk("IDAT", new Uint8Array(compressed)), pngChunk("IEND", new Uint8Array())], {type: "image/png"});
    endPng?.();
    return result;
}
