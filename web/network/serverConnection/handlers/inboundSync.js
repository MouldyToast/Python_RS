// The native bridge decodes the revision-243 rebuild before relaying player sync.
export function handleInboundSync(msg, state) {
    if (msg.type !== "login_ok" && msg.type !== "tick") return false;
    if (msg.position && state.cameraTarget && msg.position.worldViewId !== state.cameraTarget.worldViewId) {
        state.cameraTarget = state.helmHeading = undefined;
    }
    if (msg.type === "tick" && msg.buildBase === undefined) return false;
    [state.baseX, state.baseY] = msg.buildBase ?? [-1, -1];
    return true;
}
