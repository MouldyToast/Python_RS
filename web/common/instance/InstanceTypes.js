export const INSTANCE_CHUNK_COUNT = 13;
export const CHUNK_SIZE = 8;
export const INSTANCE_SIZE = INSTANCE_CHUNK_COUNT * CHUNK_SIZE;
export const PLANE_COUNT = 4;
export function unpackTemplateChunk(packed) {
    return {
        plane: packed >> 24 & 3,
        chunkX: packed >> 14 & 0x3ff,
        chunkY: packed >> 3 & 0x7ff,
        rotation: packed >> 1 & 3
    };
}
export function rotateChunkX(x, y, rotation) {
    rotation &= 3;
    if (rotation === 0) return x;
    if (rotation === 1) return y;
    if (rotation === 2) return 7 - x;
    return 7 - y;
}
export function rotateChunkY(x, y, rotation) {
    rotation &= 3;
    if (rotation === 0) return y;
    if (rotation === 1) return 7 - x;
    if (rotation === 2) return 7 - y;
    return x;
}
export function deriveRegionsFromTemplates(templateChunks) {
    const regions = new Set();
    for (const plane of templateChunks) {
        for (const column of plane) {
            for (const packed of column) {
                if (packed === -1) continue;
                const { chunkX, chunkY } = unpackTemplateChunk(packed);
                regions.add(chunkX >>> 3 << 8 | chunkY >>> 3);
            }
        }
    }
    return [...regions];
}

export function rotateObjectChunkX(
    x,
    y,
    rotation,
    sizeX,
    sizeY,
    orientation,
) {
    if ((orientation & 1) === 1) {
        const tmp = sizeX;
        sizeX = sizeY;
        sizeY = tmp;
    }
    rotation &= 3;
    if (rotation === 0) return x;
    if (rotation === 1) return y;
    if (rotation === 2) return 7 - x - (sizeX - 1);
    return 7 - y - (sizeY - 1);
}

/**
 * Rotate an object's Y coordinate within an 8×8 chunk,
 * accounting for object dimensions and orientation.
 */
export function rotateObjectChunkY(
    x,
    y,
    rotation,
    sizeX,
    sizeY,
    orientation,
) {
    if ((orientation & 1) === 1) {
        const tmp = sizeX;
        sizeX = sizeY;
        sizeY = tmp;
    }
    rotation &= 3;
    if (rotation === 0) return y;
    if (rotation === 1) return 7 - x - (sizeX - 1);
    if (rotation === 2) return 7 - y - (sizeY - 1);
    return x;
}
