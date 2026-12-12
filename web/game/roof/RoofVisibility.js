import { TILE_FLAG_UNDER_ROOF, getTileRenderFlagAt } from "../scene/TileRenderFlags.js";
import { clampPlane } from "../utils/PlaneUtil.js";

/** Camera pitch (RS units, 128-383) below which the camera/line-of-sight roof checks apply. */
const LINE_OF_SIGHT_MAX_PITCH = 310;

const TOP_PLANE = 3;

export function computeRoofPlaneLimit(
    mapManager,
    maxLevel,
    input,
) {
    const playerPlane = clampPlane(input.playerRawPlane);
    return Math.min(computeTopVisiblePlane(mapManager, playerPlane, input), clampPlane(maxLevel));
}

function computeTopVisiblePlane(
    mapManager,
    playerPlane,
    input,
) {
    if (input.roofsHidden) {
        return playerPlane;
    }

    let topPlane = TOP_PLANE;

    if (input.cameraPitch < LINE_OF_SIGHT_MAX_PITCH) {
        if (
            isTileUnderRoof(mapManager, playerPlane, input.cameraTile.x, input.cameraTile.y) ||
            lineCrossesRoofTile(mapManager, playerPlane, input.cameraTile, input.targetTile)
        ) {
            topPlane = playerPlane;
        }
    }

    if (isTileUnderRoof(mapManager, playerPlane, input.playerTile.x, input.playerTile.y)) {
        topPlane = playerPlane;
    }

    return topPlane;
}

/**
 * Walks the tile grid from `from` to `to`, stepping one tile along the major
 * axis per iteration and advancing the minor axis on fixed-point accumulator
 * overflow. Returns true if any sampled tile is under a roof.
 */
function lineCrossesRoofTile(
    mapManager,
    plane,
    from,
    to,
) {
    let x = from.x | 0;
    let y = from.y | 0;
    const targetX = to.x | 0;
    const targetY = to.y | 0;
    const dx = Math.abs(targetX - x);
    const dy = Math.abs(targetY - y);

    if (dx > dy) {
        const minorStep = ((dy * 65536) / dx) | 0;
        let acc = 32768;
        while (x !== targetX) {
            x += x < targetX ? 1 : -1;
            if (isTileUnderRoof(mapManager, plane, x, y)) {
                return true;
            }
            acc += minorStep;
            if (acc >= 65536) {
                acc -= 65536;
                y += y < targetY ? 1 : -1;
                if (isTileUnderRoof(mapManager, plane, x, y)) {
                    return true;
                }
            }
        }
    } else if (dy > 0) {
        const minorStep = ((dx * 65536) / dy) | 0;
        let acc = 32768;
        while (y !== targetY) {
            y += y < targetY ? 1 : -1;
            if (isTileUnderRoof(mapManager, plane, x, y)) {
                return true;
            }
            acc += minorStep;
            if (acc >= 65536) {
                acc -= 65536;
                x += x < targetX ? 1 : -1;
                if (isTileUnderRoof(mapManager, plane, x, y)) {
                    return true;
                }
            }
        }
    }

    return false;
}

function isTileUnderRoof(
    mapManager,
    plane,
    tileX,
    tileY,
) {
    return (getTileRenderFlagAt(mapManager, plane, tileX, tileY) & TILE_FLAG_UNDER_ROOF) !== 0;
}
