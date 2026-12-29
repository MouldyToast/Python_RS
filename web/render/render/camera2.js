// TSPS render/render/camera2.ts: updateCameraFollow owns the follow focal point.
import { easeFollowFocal } from "../FollowFocal.js";
import { playerCameraFootprint } from "../../game/scene/ActorFootprint.js";
import { sampleCameraHeight } from "../../game/scene/BridgeHeightSampler.js";
import { followPitch } from "../CameraPitchFloor.js";
import { cameraDistance } from "../../game/CameraViewport.js";
import { cameraView } from "../../camera.js";

// client.ix takes the highest point in WebGL coordinates. Resolve the
// owning square and bridge independently for every sample.
function footprintHeight({meshes, plane, position, halfSize}) {
    const x = position.x + 0.5, z = position.z + 0.5;
    let height = sampleCameraHeight(meshes, plane, x, z);
    if (!halfSize) return height;
    const half = halfSize / 128;
    const left = x - half, right = x + half, bottom = z - half, top = z + half;
    for (let u = left + 1; u <= right; u++) {
        for (let v = bottom + 1; v <= top; v++) {
            height = Math.max(height, sampleCameraHeight(meshes, plane, u, v));
        }
    }
    return Math.max(height,
        sampleCameraHeight(meshes, plane, left, bottom), sampleCameraHeight(meshes, plane, left, top),
        sampleCameraHeight(meshes, plane, right, bottom), sampleCameraHeight(meshes, plane, right, top));
}

// client.ca(long), in model units. Only the actor gets the 8-unit adjustment.
// The hull is either the target itself or the parent of the followed actor.
export function cameraFocusHeight(root, rootPlane, hull, actor, followHeight) {
    const parent = hull ? sampleCameraHeight(root, rootPlane, hull.x / 128, hull.z / 128) : 0;
    return parent + (actor ? footprintHeight(actor) + 8 : 0) + followHeight;
}

export function resolveCameraFocusHeight({client, root, rootPlane, viewId, deck, player, position, target}, followHeight) {
    const views = client.worldViewManager;
    const parent = viewId >= 0 && views.getWorldEntity(viewId);
    const hull = parent?.hasPosition ? parent.position : undefined;
    const actor = target ? undefined : {
        meshes: player.onWorldEntity || viewId >= 0 ? deck?.meshes : root,
        position, plane: player.level, halfSize: playerCameraFootprint(player, client.npcTypeLoader) >> 1,
    };
    return cameraFocusHeight(root, views.rootLevel ?? rootPlane, hull, actor, followHeight);
}

export function updateCameraFollow(host, orbit, position, focusY, baseX, baseZ, viewport, cycle, fineTarget, terrain) {
    // Python_RS actorPosition is tile-centred (tile index rather than edge).
    // Convert to TSPS absolute fine coordinates before easing, independently
    // of the loaded map's render origin. Boat position is already projected
    // into the root world by the caller.
    const px = fineTarget?.x ?? Math.round((position.x + 0.5) * 128);
    const pz = fineTarget?.z ?? Math.round((position.z + 0.5) * 128);
    const cycles = easeFollowFocal(host, px, pz, cycle);
    const pitch = followPitch(host, orbit, cycles, terrain);
    const target = [
        host.followCamFocalXSub / 128 - baseX - 32,
        focusY,
        host.followCamFocalZSub / 128 - baseZ - 32,
    ];
    const distance = cameraDistance(pitch, viewport.zoom);
    return cameraView({yaw: orbit.yaw, pitch, distance}, target, viewport);
}
