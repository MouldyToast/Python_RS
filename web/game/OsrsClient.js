import { NpcUpdateDecoder } from "./sync/NpcUpdateDecoder.js";

// NPC slots in revision 243 belong to the active world. Keep root ids compatible
// with player interactions and give deck slots distinct keys in the shared scene.
export function npcActorId(slot, worldViewId = -1) {
    return worldViewId < 0 ? slot : (worldViewId + 1) * 65536 + slot;
}

export function applyNpcPacket(decoders, ecs, packet, receivedAt, tick) {
    if (packet.resetWorldView !== undefined) {
        const view = packet.resetWorldView;
        const decoder = decoders.get(view);
        if (decoder) {
            for (const slot of decoder.npcIndices) ecs.actors.delete(npcActorId(slot, view));
            decoders.delete(view);
        }
        return;
    }
    const view = packet.worldViewId ?? -1;
    if (!decoders.has(view)) decoders.set(view, new NpcUpdateDecoder());
    const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
    const frame = decoders.get(view).decode(bytes, { ...packet, clientCycle: Math.floor(receivedAt / 20) });
    ecs.applyNpcInfoFrame(frame, receivedAt, tick, view);
}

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
