// TSPS uses the same step for action and movement, with separate finish rules.
export function stepNpcSequenceTrack(track, clearOnFinish) {
    const seq = track.type;
    const count = Math.max(1, seq?.skeletalDuration ?? seq?.frameIds?.length ?? 1);
    if (track.frameIndex >= count) track.frameIndex = 0;
    if (seq?.skeletalDuration) {
        track.frameIndex++;
        track.animTick = 0;
    } else if (++track.animTick > (seq?.frameLengths?.[track.frameIndex] ?? 0)) {
        track.animTick = 1;
        track.frameIndex++;
    }
    return track.frameIndex >= count && finishNpcSequenceLoop(track, count, clearOnFinish);
}

function finishNpcSequenceLoop(track, count, clearOnFinish) {
    const seq = track.type;
    if (seq?.frameStep > 0) {
        track.frameIndex -= seq.frameStep;
        // Revision 243 opcode 8 supplies maxLoops and sets SeqType.looping.
        const countLoop = clearOnFinish || seq.looping;
        if (countLoop) track.loopCount++;
        const exhausted = countLoop && track.loopCount >= (seq.maxLoops ?? 99);
        if (!exhausted && track.frameIndex >= 0 && track.frameIndex < count) return false;
    }
    if (clearOnFinish) return true;
    track.frameIndex = track.animTick = track.loopCount = 0;
    return false;
}

export function sampleNpcMovement(track) {
    const { type, frameIndex: index, animTick } = track;
    const count = type.skeletalDuration ?? type.frameIds.length;
    // Look ahead without advancing the actor. A limited loop can wrap to a
    // different frame on its final pass, including when prefetch crosses it.
    const preview = { ...track };
    if (++preview.frameIndex >= count) finishNpcSequenceLoop(preview, count, false);
    const next = preview.frameIndex;
    if (++preview.frameIndex >= count) finishNpcSequenceLoop(preview, count, false);
    const blend = type.skeletalDuration ? 0 : Math.min(1, animTick / Math.max(1, type.frameLengths[index]));
    return { index, next, following: preview.frameIndex, blend };
}

export function sampleNpcAction(actor) {
    const track = actor.sequenceTrack;
    if (!track || track.delay) return;
    const { type: sequence, seqId, frameIndex: frame, loopCount: loops, animTick } = track;
    const common = { sequence, seqId, frame, masks: sequence.masks, skeletalMasks: sequence.skeletalMasks };
    if (sequence.skeletalDuration) return { ...common, skeletalId: sequence.skeletalId };
    const count = sequence.frameIds.length;
    const next = frame + 1 < count ? frame + 1 :
        sequence.frameStep > 0 && sequence.frameStep <= count && loops + 1 < (sequence.maxLoops ?? 99)
            ? count - sequence.frameStep : frame;
    return { ...common, frameId: sequence.frameIds[frame], nextId: sequence.frameIds[next],
        alpha: Math.min(1, animTick / Math.max(1, sequence.frameLengths[frame])) };
}
