// Movement enters the NPC path before its extended blocks are applied.
export function applyNpcBlocksBinary(actor, block, receivedAt, tick) {
    if (block.faceAngle) {
        actor.faceAngle = block.faceAngle;
        if (block.faceAngle.instant) actor.instantFaceAngle = block.faceAngle;
    }
    if (block.faceEntity !== undefined) actor.interactionIndex = block.faceEntity;
    if (block.seq) {
        actor.action = { stamp: tick, seqId: block.seq.id, delay: block.seq.delay, receivedAt };
    }
}
