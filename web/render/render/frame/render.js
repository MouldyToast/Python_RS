export function checkFrameInteractions(host, view, baseX, baseZ, rawPlane) {
    host.interactionView = {view, baseX, baseZ, rawPlane};
    host.checkInteractions();
    host.osrsClient?.runMouseFollowingTimers();
}

// Clear only the presented world framebuffer while the widget overlay is above it.
export function maskWorldImage(gl) {
    const scissor = gl.isEnabled(gl.SCISSOR_TEST);
    if (scissor) gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    if (scissor) gl.enable(gl.SCISSOR_TEST);
}
