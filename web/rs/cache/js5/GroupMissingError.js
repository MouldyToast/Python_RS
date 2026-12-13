// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export class GroupMissingError extends Error {
    indexId;
    archiveId;
    startByte;
    byteLength;
    constructor(indexId, archiveId, startByte, byteLength) {
        super(`Cache group not downloaded yet: index=${indexId} archive=${archiveId}`);
        this.indexId = indexId;
        this.archiveId = archiveId;
        this.startByte = startByte;
        this.byteLength = byteLength;
        this.name = "GroupMissingError";
    }
}
export function isGroupMissingError(e) {
    return e instanceof GroupMissingError;
}
