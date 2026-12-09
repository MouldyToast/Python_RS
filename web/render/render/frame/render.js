import { drawNpcCombatOverlays } from "../overlays4.js";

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

export function appendNpcOverlays(draw, actor, cycle, project, height, npcEcs, type, texts, icons) {
    const stack = drawNpcCombatOverlays(draw, actor, cycle, project, height);
    const text = npcEcs.getOverheadText(actor.id, cycle);
    if (!text && !type?.headIconSpriteIds?.length) return;
    const point = project(height + 15 / 128);
    if (!point) return;
    const showText = text && texts.length < 256;
    if (showText) texts.push({text, point, stack: stack ?? -2});
    if (type?.headIconSpriteIds?.length) icons.push({type, point, stack: showText ? (stack ?? -2) + 12 : stack});
}

export function appendPlayerPrayer(icons, player, project, height) {
    const headIconPrayer = player.headIconPrayer;
    if (!(headIconPrayer >= 0)) return;
    const point = project(height + 15 / 128);
    if (point) icons.push({headIconPrayer, point});
}
