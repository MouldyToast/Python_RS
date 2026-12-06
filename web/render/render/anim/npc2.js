import { animationTrack, poseIndex } from "../../../scene_actor.js";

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
    const { type, frameIndex: index } = track;
    const count = type.skeletalDuration ?? type.frameIds.length;
    // Look ahead without advancing the actor. A limited loop can wrap to a
    // different frame on its final pass, including when prefetch crosses it.
    const preview = { ...track };
    if (++preview.frameIndex >= count) finishNpcSequenceLoop(preview, count, false);
    const next = preview.frameIndex;
    if (++preview.frameIndex >= count) finishNpcSequenceLoop(preview, count, false);
    return { index, next, following: preview.frameIndex };
}

export function sampleNpcAction(actor) {
    const track = actor.sequenceTrack;
    if (!track?.type || track.delay) return;
    const { type: sequence, seqId, frameIndex: frame } = track;
    const common = { sequence, seqId, frame, masks: sequence.masks, skeletalMasks: sequence.skeletalMasks };
    if (sequence.skeletalDuration) return { ...common, skeletalId: sequence.skeletalId };
    return { ...common, frameId: sequence.frameIds[frame] };
}

export function resolveUnbatchedNpcGeometry(actor, mesh) {
    const name = actor.movementName;
    const track = actor.movementTrack;
    let animation = track?.type && mesh.animations.get(name);
    if (mesh.animationReady && track?.type && animation?.sequenceId !== track.seqId) {
        const seq = track.type;
        const durations = seq.skeletalDuration ? Array(seq.skeletalDuration).fill(1) : seq.frameLengths;
        animation = animationTrack(durations, seq.frameStep > 0 ? Math.max(0, durations.length - seq.frameStep) : 0, seq.maxLoops, []);
        if (!seq.skeletalDuration) {
            const firstFrame = new Map();
            animation.poseIndices = seq.frameIds.map((id, index) => {
                if (!firstFrame.has(id)) firstFrame.set(id, index);
                return firstFrame.get(id);
            });
        }
        animation.sequenceId = track.seqId;
        animation.sequence = seq;
        mesh.animations.set(name, animation);
    }
    if (!animation) return;
    const sample = sampleNpcMovement(track);
    const current = animation.buffers[poseIndex(animation, sample.index)];
    return { animation, sample, current };
}
