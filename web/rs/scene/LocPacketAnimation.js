// OBSTICAL_ROPESWING1/2 prepare ROPESWING_LONG for a later packet.
export function preparedLocSequence(locId, shape) {
    if (shape === 10 && (locId === 23131 || locId === 23132)) return 497;
}

// Ordinary-square types normalize an absent cache sequence to null.
export function scenerySequence(placedId, shape, type, placed, seqOverride) {
    const seqId = seqOverride ?? type.seqId ?? placed.seqId;
    if (seqId != null) return {seqId, seqRandomStart: seqOverride === undefined
        ? (type.seqId != null ? type : placed).seqRandomStart : false};
    const prepared = preparedLocSequence(placedId, shape);
    if (prepared !== undefined) return {seqId: prepared, seqRandomStart: false, prepared: true};
    return {seqId: -1};
}
