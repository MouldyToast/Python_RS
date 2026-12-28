// TSPS render/render/camera2.ts: updateCameraFollow owns the follow focal point.
import { easeFollowFocal } from "../FollowFocal.js";
import { cameraView } from "../../camera.js";

export function updateCameraFollow(host, orbit, position, groundHeight, baseX, baseZ, aspect, cycle, fineTarget) {
    // Python_RS actorPosition is tile-centred (tile index rather than edge).
    // Convert to TSPS absolute fine coordinates before easing, independently
    // of the loaded map's render origin. Boat position is already projected
    // into the root world by the caller.
    const px = fineTarget?.x ?? Math.round((position.x + 0.5) * 128);
    const pz = fineTarget?.z ?? Math.round((position.z + 0.5) * 128);
    easeFollowFocal(host, px, pz, cycle);
    const target = [
        host.followCamFocalXSub / 128 - baseX - 32,
        groundHeight + 0.75,
        host.followCamFocalZSub / 128 - baseZ - 32,
    ];
    return cameraView(orbit, target, aspect);
}
