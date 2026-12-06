export function deriveRegionsFromTemplates(templateChunks) {
    const regions = new Set();
    for (const plane of templateChunks) {
        for (const column of plane) {
            for (const packed of column) {
                if (packed === -1) continue;
                const chunkX = (packed >>> 14) & 1023;
                const chunkY = (packed >>> 3) & 2047;
                regions.add(((chunkX >>> 3) << 8) | (chunkY >>> 3));
            }
        }
    }
    return [...regions];
}
