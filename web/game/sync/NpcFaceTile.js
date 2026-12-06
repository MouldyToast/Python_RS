import { computeFacingRotation } from "../utils/rotation.js";

export function applyNpcFaceTile(ecs, id, tile) {
    const actor = ecs.actors.get(id);
    const offset = Math.max(1, actor.size ?? 1) * 64;
    const rotation = computeFacingRotation(actor.path.x - (tile.x * 128 + offset),
        actor.path.z - (tile.y * 128 + offset));
    if (rotation !== undefined) ecs.setTargetRot(id, rotation);
}
