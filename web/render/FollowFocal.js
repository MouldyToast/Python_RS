// Adapted from TSPS client/render/FollowFocal.ts. See web/runelite/LICENSE-TSPS.
const SNAP_DISTANCE = 500;
const MAX_CATCH_UP_CYCLES = 32;

// Fractional 20 ms client cycles: keep the camera's motion independent of FPS.
export function easeFollowFocal(state, targetX, targetZ, cycle) {
    if (!state.followCamFocalInitialized || state.followCamFocalLastClientCycle < 0) {
        state.followCamFocalXSub = targetX;
        state.followCamFocalZSub = targetZ;
        state.followCamFocalLastClientCycle = cycle;
        state.followCamFocalInitialized = true;
        return 0;
    }
    const elapsed = cycle - state.followCamFocalLastClientCycle;
    const wholeCycles = Math.floor(cycle) - Math.floor(state.followCamFocalLastClientCycle);
    state.followCamFocalLastClientCycle = cycle;
    if (elapsed < 0 || elapsed > MAX_CATCH_UP_CYCLES) {
        state.followCamFocalXSub = targetX;
        state.followCamFocalZSub = targetZ;
        return 1;
    }
    const dx = targetX - state.followCamFocalXSub;
    const dz = targetZ - state.followCamFocalZSub;
    if (Math.abs(dx) > SNAP_DISTANCE || Math.abs(dz) > SNAP_DISTANCE) {
        state.followCamFocalXSub = targetX;
        state.followCamFocalZSub = targetZ;
    } else {
        const factor = Math.min(1, elapsed / 16);
        state.followCamFocalXSub += dx * factor;
        state.followCamFocalZSub += dz * factor;
    }
    return wholeCycles;
}
