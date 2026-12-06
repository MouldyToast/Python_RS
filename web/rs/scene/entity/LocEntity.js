export class LocEntity {
    constructor(id, type, rotation, level, tileX, tileY, seqId, seqRandomStart,
                seqOverride, seqRandomStartOverride) {
        Object.assign(this, { id, type, rotation, level, tileX, tileY, seqId,
            seqRandomStart, seqOverride, seqRandomStartOverride });
    }
}
