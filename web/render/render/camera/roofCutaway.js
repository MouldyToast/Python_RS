import { clampPlane } from "../../../game/utils/PlaneUtil.js";
import { getTileRenderFlagAt } from "../../../game/scene/TileRenderFlags.js";
import { pickSceneTerrain } from "../terrain/pick.js";

export function selectRoofCutaway(host, playerTile, playerPlane) {
    const client = host.osrsClient;
    if (!client.stateMachine.isLoggedIn() || client.roofsHidden) return undefined;
    return client.clientPlugins.roofCutaway({
        playerTile: playerTile && {...playerTile, plane: clampPlane(playerPlane)},
        playerPlane: clampPlane(playerPlane),
        hoverTile: () => pickRoofHover(host),
        tileFlags: (x, y, plane) => {
            const map = host.mapManager.getMapForWorldTile(x, y);
            return map && !map.farOnly ? getTileRenderFlagAt(host.mapManager, plane, x, y) : 0;
        },
        columnGeometryAt(x, y) {
            const map = host.mapManager.getMapForWorldTile(x, y);
            return !map || map.farOnly ? {surfacePlanes: 0, attachmentPlanes: 0}
                : map.getRoofColumnGeometry(x - map.getRenderBaseTileX(), y - map.getRenderBaseTileY());
        },
    });
}

function pickRoofHover(host) {
    // InputManager only publishes pointers over the world canvas. Widgets and
    // other UI surfaces own their own input above it.
    const pointer = host.inputManager?.getWorldPointer();
    if (!pointer || document.pointerLockElement ||
        document.elementFromPoint(pointer.clientX, pointer.clientY) !== host.canvas) return undefined;
    const ray = host.screenToRay(pointer.clientX, pointer.clientY);
    if (!ray) return undefined;

    // Pick the same geometry on both sides of the cutaway.
    const terrain = pickSceneTerrain(host, ray, true);
    const loc = host.sceneRaycaster?.pickRoofHover(ray, terrain?.t);
    if (loc) return {x: loc.tileX, y: loc.tileY, plane: loc.locLevel};
    return terrain && {x: terrain.tileX, y: terrain.tileY, plane: terrain.plane};
}
