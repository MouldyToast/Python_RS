// TSPS stepNpcSequenceTrack, action track (clearOnFinish).
export function stepNpcSequenceTrack(actor) {
    const track = actor.sequenceTrack;
    const seq = track.type;
    const count = seq.skeletalDuration ?? seq.frameIds.length;
    if (seq.skeletalDuration) {
        track.frame++;
        track.animTick = 0;
    } else if (++track.animTick > seq.frameLengths[track.frame]) {
        track.animTick = 1;
        track.frame++;
    }
    if (track.frame < count) return;
    track.frame -= seq.frameStep;
    if (!(seq.frameStep > 0) || ++track.loops >= (seq.maxLoops ?? 99) || track.frame < 0 || track.frame >= count) {
        actor.sequenceTrack = undefined;
    }
}

export function sampleNpcAction(actor) {
    const track = actor.sequenceTrack;
    if (!track || track.delay) return;
    const { type: sequence, seqId, frame, loops, animTick } = track;
    const common = { sequence, seqId, frame, masks: sequence.masks, skeletalMasks: sequence.skeletalMasks };
    if (sequence.skeletalDuration) return { ...common, skeletalId: sequence.skeletalId };
    const count = sequence.frameIds.length;
    const next = frame + 1 < count ? frame + 1 :
        sequence.frameStep > 0 && sequence.frameStep <= count && loops + 1 < (sequence.maxLoops ?? 99)
            ? count - sequence.frameStep : frame;
    return { ...common, frameId: sequence.frameIds[frame], nextId: sequence.frameIds[next],
        alpha: Math.min(1, animTick / Math.max(1, sequence.frameLengths[frame])) };
}
