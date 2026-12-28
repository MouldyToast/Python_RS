import { INTERACTION_WORLD_ROOT, TileInteractionMode } from "../InteractionModes.js";
import { sendSetHeading } from "../../network/serverConnection/outgoing/movement.js";

const FINE_UNITS_PER_TILE = 128;

export function headingIndexToward(fromX, fromZ, toX, toZ) {
    const dx = toX - fromX, dz = toZ - fromZ;
    if (Math.abs(dx) < 64 && Math.abs(dz) < 64) return;
    return Math.round(Math.atan2(-dx, -dz) * (8 / Math.PI)) & 15;
}

export function isHeadingTile(client, tile) {
    return !!tile && client.interactionModes?.tileMode(tile.worldViewId ?? INTERACTION_WORLD_ROOT) === TileInteractionMode.Heading;
}

export function handleTileClick(client, socket, tile, seaPoint) {
    if (!tile) return true;
    const mode = client.interactionModes?.tileMode(tile.worldViewId ?? INTERACTION_WORLD_ROOT) ?? TileInteractionMode.Walk;
    const id = client.worldRenderer?.getControlledPlayerWorldViewId();
    if (mode === TileInteractionMode.Heading) steerFromHelm(client, socket, id, tile, seaPoint);
    // MOVE_GAMECLICK has no world id. Only the rider can walk in this deck scene.
    return mode !== TileInteractionMode.Walk || tile.worldViewId !== undefined && tile.worldViewId !== id;
}

function steerFromHelm(client, socket, id, tile, seaPoint) {
    const boat = client.worldViewManager.getWorldEntity(id);
    if (!boat?.hasPosition) return;
    let x = (tile.x + 0.5) * FINE_UNITS_PER_TILE, z = (tile.y + 0.5) * FINE_UNITS_PER_TILE;
    if (tile.worldViewId !== undefined) {
        const target = seaPoint ?? client.worldRenderer.projectDeckToWorld(tile.worldViewId, x, z);
        if (!target) return;
        ({x, z} = target);
    }
    const heading = headingIndexToward(boat.position.x, boat.position.z, x, z);
    if (heading === undefined) return;
    sendHelmHeading(client, socket, heading);
}

export function sendHelmHeading(client, socket, heading) {
    const id = client.worldRenderer?.getControlledPlayerWorldViewId();
    const boat = client.worldViewManager.getWorldEntity(id);
    if (!boat?.hasPosition) return;
    sendSetHeading(socket, heading);
    // pm displays the sent input for 30 client cycles.
    client.clientState.helmHeading = {heading, id, entity: boat, until: (Math.floor(performance.now() / 20) + 30) * 20};
    client.onMinimapRender?.();
}
