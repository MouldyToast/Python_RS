// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
import { GroupMissingError } from "../js5/GroupMissingError.js";
import { CacheFiles } from "../CacheFiles.js";
import { MemoryStore } from "./MemoryStore.js";
import { Sector } from "./Sector.js";
import { SectorCluster } from "./SectorCluster.js";
function groupKey(indexId, archiveId) {
    return indexId + ":" + archiveId;
}
function readIdxEntry(indexFile, archiveId) {
    const offset = archiveId * SectorCluster.SIZE;
    if (offset < 0 || offset + SectorCluster.SIZE > indexFile.byteLength) {
        return undefined;
    }
    const u8 = new Uint8Array(indexFile, offset, SectorCluster.SIZE);
    const size = u8[0] << 16 | u8[1] << 8 | u8[2];
    const sector = u8[3] << 16 | u8[4] << 8 | u8[5];
    return {
        size,
        sector
    };
}
export function computeIndexRegion(indexFile) {
    const entryCount = Math.floor(indexFile.byteLength / SectorCluster.SIZE);
    let min = Number.MAX_SAFE_INTEGER;
    let max = 0;
    for (let archiveId = 0; archiveId < entryCount; archiveId++) {
        const entry = readIdxEntry(indexFile, archiveId);
        if (!entry || entry.sector <= 0 || entry.size <= 0) {
            continue;
        }
        const dataPerSector = archiveId > 0xffff ? Sector.EXTENDED_DATA_SIZE : Sector.DATA_SIZE;
        const end = entry.sector + Math.ceil(entry.size / dataPerSector);
        if (entry.sector < min) {
            min = entry.sector;
        }
        if (end > max) {
            max = end;
        }
    }
    if (max === 0) {
        return undefined;
    }
    return {
        startSector: min,
        endSector: max
    };
}
export class SparseMemoryStore extends MemoryStore {
    dat2;
    presence;
    onMiss;
    missCount = 0;
    overrides = new Map();
    static fromSparseFiles(cacheFiles, presence, dat2, indicesToLoad = []) {
        const files = cacheFiles.files;
        const indexFiles = [];
        const indicesSet = new Set(indicesToLoad);
        for (const [name, data] of files.entries()) {
            if (name !== CacheFiles.META_FILE_NAME && name.startsWith(CacheFiles.INDEX_FILE_PREFIX)) {
                const indexId = parseInt(name.slice(CacheFiles.INDEX_FILE_PREFIX.length));
                if (indicesSet.size === 0 || indicesSet.has(indexId)) {
                    indexFiles[indexId] = data;
                }
            }
        }
        const metaFile = files.get(CacheFiles.META_FILE_NAME);
        return new SparseMemoryStore(dat2, indexFiles, presence, metaFile);
    }
    constructor(dat2, indexFiles, presence, metaFile) {
        super(new ArrayBuffer(0), indexFiles, metaFile), this.dat2 = dat2, this.presence = presence;
    }
    hasSpan(span) {
        return this.presence.hasSectors(span.startSector, span.sectorCount) && this.dat2.hasRange(span.startByte, span.byteLength);
    }
    sectorBytes(offset, length) {
        const bytes = this.dat2.view(offset, length);
        if (!bytes) throw new Error(`[js5] dat2 sector at ${offset} is not loaded`);
        return bytes;
    }
    getGroupSpan(indexId, archiveId) {
        const indexFile = this.getIndexFile(indexId);
        if (!indexFile) {
            return undefined;
        }
        const entry = readIdxEntry(indexFile, archiveId);
        if (!entry || entry.sector <= 0 || entry.size <= 0) {
            return undefined;
        }
        const dataPerSector = archiveId > 0xffff ? Sector.EXTENDED_DATA_SIZE : Sector.DATA_SIZE;
        const sectorCount = Math.ceil(entry.size / dataPerSector);
        return {
            indexId,
            archiveId,
            startSector: entry.sector,
            sectorCount,
            startByte: entry.sector * Sector.SIZE,
            byteLength: sectorCount * Sector.SIZE,
            dataSize: entry.size
        };
    }
    isGroupPresent(indexId, archiveId) {
        if (this.getOverride(indexId, archiveId)) {
            return true;
        }
        const span = this.getGroupSpan(indexId, archiveId);
        if (!span) {
            return true;
        }
        return this.hasSpan(span);
    }
    setOverride(indexId, archiveId, data) {
        this.overrides.set(groupKey(indexId, archiveId), data);
    }
    getOverride(indexId, archiveId) {
        return this.overrides.get(groupKey(indexId, archiveId));
    }
    applyRange(byteOffset, bytes) {
        if (byteOffset % Sector.SIZE !== 0) {
            console.warn(`[js5] Ignoring unaligned range at ${byteOffset}`);
            return;
        }
        const end = Math.min(byteOffset + bytes.byteLength, this.dat2.byteLength);
        if (end <= byteOffset) {
            return;
        }
        this.dat2.write(byteOffset, bytes.subarray(0, end - byteOffset));
        const sectorCount = end >= this.dat2.byteLength ? Math.ceil((end - byteOffset) / Sector.SIZE) : Math.floor((end - byteOffset) / Sector.SIZE);
        this.presence.markSectors(byteOffset / Sector.SIZE, sectorCount);
    }
    read(indexId, archiveId) {
        const override = this.getOverride(indexId, archiveId);
        if (override) {
            return override;
        }
        const span = this.getGroupSpan(indexId, archiveId);
        if (span && !this.hasSpan(span)) {
            this.missCount++;
            this.onMiss?.(span);
            throw new GroupMissingError(indexId, archiveId, span.startByte, span.byteLength);
        }
        return super.read(indexId, archiveId);
    }
}
