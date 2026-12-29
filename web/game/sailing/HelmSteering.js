import { INTERACTION_WORLD_ROOT, TileInteractionMode } from "../InteractionModes.js";
import { sendSetHeading } from "../../network/serverConnection/outgoing/movement.js";

export function headingIndexToward(fromX, fromZ, toX, toZ) {
    const dx = toX - fromX, dz = toZ - fromZ;
    if (!dx && !dz) return;
    // rev243 dp: convert the signed float angle to client units before
    // rounding. Rounding sectors directly changes negative boundary clicks.
    const angle = Math.fround(Math.atan2(-dx, -dz));
    const units = Math.trunc(angle / (Math.PI * 2) * 2048);
    return ((units + 64) & 2047) >> 7;
}

export function isHeadingTile(client, tile) {
    return !!tile && client.interactionModes?.tileMode(tile.worldViewId ?? INTERACTION_WORLD_ROOT) === TileInteractionMode.Heading;
}

// Resolve action 60 once. A menu can stay open while the boat moves.
export function headingAction(client, point) {
    if (!point) return;
    const id = client.worldRenderer.getControlledPlayerWorldViewId();
    const entity = client.worldViewManager.getWorldEntity(id);
    if (!entity?.hasPosition || entity !== client.clientState.cameraTarget) return;
    const heading = headingIndexToward(entity.position.x, entity.position.z, point.x, point.z);
    if (heading !== undefined) return {heading, entity};
}

// MOVE_GAMECLICK has no world id. Only the rider can walk in this deck scene.
export function canWalkHere(client, tile, currentDeck) {
    const mode = client.interactionModes?.tileMode(tile?.worldViewId ?? INTERACTION_WORLD_ROOT) ?? TileInteractionMode.Walk;
    return mode === TileInteractionMode.Walk && (tile?.worldViewId === undefined || tile.worldViewId === currentDeck);
}

export function sendHelmHeading(client, socket, heading, expectedEntity) {
    const id = client.worldRenderer?.getControlledPlayerWorldViewId();
    const boat = client.worldViewManager.getWorldEntity(id);
    if (!boat?.hasPosition || !Number.isInteger(heading) || heading < 0 || heading > 15) return;
    if (expectedEntity && (expectedEntity !== boat || client.clientState.cameraTarget !== boat)) return;
    sendSetHeading(socket, heading);
    client.clientState.helmHeading = {heading, id, entity: boat, until: (Math.floor(performance.now() / 20) + 30) * 20};
    client.onMinimapRender?.();
    client.renderer?.requestEffectDraw?.();
}
