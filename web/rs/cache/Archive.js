export class Archive {
    static decode(fileIds, data) {
        if (fileIds.length === 1) return new Map([[fileIds[0], data]]);
        const chunks = data[data.length - 1];
        const count = fileIds.length;
        const table = data.length - 1 - chunks * count * 4;
        if (table < 0) throw new Error("Invalid archive chunk table");
        const sizes = new Uint32Array(count);
        const lengths = new Uint32Array(chunks * count);
        const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
        let total = 0;
        for (let chunk = 0; chunk < chunks; chunk++) {
            let size = 0;
            for (let i = 0; i < count; i++) {
                const slot = chunk * count + i;
                size += view.getInt32(table + slot * 4);
                total += size;
                if (size < 0 || total > table) throw new Error("Invalid archive file size");
                lengths[slot] = size;
                sizes[i] += size;
            }
        }
        if (total !== table) throw new Error("Archive sizes do not match data");
        let offset = 0;
        if (chunks === 1) return new Map(fileIds.map((id, i) => {
            const start = offset;
            offset += sizes[i];
            return [id, data.subarray(start, offset)];
        }));
        const files = fileIds.map((_, i) => new Uint8Array(sizes[i]));
        const written = new Uint32Array(count);
        for (let slot = 0; slot < lengths.length; slot++) {
            const i = slot % count;
            const end = offset + lengths[slot];
            files[i].set(data.subarray(offset, end), written[i]);
            written[i] += lengths[slot];
            offset = end;
        }
        return new Map(fileIds.map((id, i) => [id, files[i]]));
    }
}
