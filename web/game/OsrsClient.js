// Movement enters the NPC path before its extended blocks are applied.
export function applyNpcBlocksBinary(actor, block, receivedAt, tick) {
    if (block.exactMove) {
        actor.exactMove = { ...block.exactMove, tileX: actor.x, tileY: actor.z, stepId: actor.stepId };
        actor.steps = [];
        actor.x += block.exactMove.endDeltaX;
        actor.z += block.exactMove.endDeltaY;
    }
    if (block.faceTile) {
        actor.faceTile = block.faceTile;
        actor.faceAngle = undefined;
    }
    if (block.faceAngle) {
        actor.faceTile = undefined;
        actor.faceAngle = block.faceAngle;
        if (block.faceAngle.instant) actor.instantFaceAngle = block.faceAngle;
    }
    if (block.faceEntity !== undefined) actor.interactionIndex = block.faceEntity;
    if (block.seq) {
        actor.action = { stamp: tick, seqId: block.seq.id, delay: block.seq.delay, receivedAt };
    }
}
