export class Bzip2 {
    static bzip2Header = Uint8Array.of(0x42, 0x5a, 0x68, 0x31);
    static wasmBzip;

    static initWasm(wasmBinary) {
        return this.wasmBzip ??= import("./wasm-bz2/module.js")
            .then(({default: createModule}) => createModule({ wasmBinary }))
            .catch(error => {
                this.wasmBzip = undefined;
                throw error;
            });
    }

    static async decompress(compressed, actualSize) {
        const module = await this.initWasm();
        const header = this.bzip2Header;
        const sourceSize = header.length + compressed.length;
        const source = module._malloc(sourceSize);
        const destination = module._malloc(actualSize);
        try {
            if (!source || !destination) throw new Error("Could not allocate Bzip2 buffers");
            module.HEAPU8.set(header, source);
            module.HEAPU8.set(compressed, source + header.length);
            const {code, error, buffer} = module.decompress(destination, actualSize, source, sourceSize, 0);
            if (code !== 0 || buffer === undefined) throw new Error(`Bzip2 decompression failed: ${code} (${error})`);
            // The returned view belongs to the WASM heap and is invalid after freeing.
            return new Uint8Array(buffer);
        } finally {
            module._free(destination);
            module._free(source);
        }
    }
}
