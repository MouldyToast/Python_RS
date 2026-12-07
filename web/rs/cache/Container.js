import { Bzip2 } from "../compression/Bzip2.js";
import { CompressionType } from "../compression/CompressionType.js";
import { Gzip } from "../compression/Gzip.js";

export class Container {
    static async decode(buffer) {
        const compression = buffer.readUnsignedByte();
        const size = buffer.readInt();
        if (compression === CompressionType.None) {
            return new Container(compression, buffer.readUnsignedBytes(size));
        }
        if (compression !== CompressionType.Bzip2 && compression !== CompressionType.Gzip) {
            throw new Error(`Unsupported cache compression: ${compression}`);
        }
        const actualSize = buffer.readInt();
        const payload = buffer.readUnsignedBytes(size);
        if (actualSize < 0) throw new Error("Invalid cache decompressed size");
        const data = compression === CompressionType.Bzip2
            ? await Bzip2.decompress(payload, actualSize)
            : await Gzip.decompress(payload);
        if (data.length !== actualSize) {
            throw new Error(`Cache container size mismatch: expected ${actualSize}, got ${data.length}`);
        }
        return new Container(compression, data);
    }

    constructor(compression, data) {
        this.compression = compression;
        this.data = data;
    }
}
