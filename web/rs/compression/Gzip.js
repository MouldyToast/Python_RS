export class Gzip {
    static async decompress(compressed) {
        const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("gzip"));
        return new Uint8Array(await new Response(stream).arrayBuffer());
    }
}
