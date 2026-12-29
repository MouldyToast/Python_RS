import { viewportRect } from "../../../game/CameraViewport.js";
import { syncSceneryDetail } from "../../SceneryPolicy.js";
import { applyQueuedMap, applyReadyStreamGenerationBatch, takePreparedQueuedMap } from "../streaming.js";
import { resolveEffectiveLodThresholdTiles } from "../misc.js";
import { getRenderCullTile } from "../camera/roof.js";
import { drawNpcCombatOverlays } from "../overlays4.js";
import {
    initTextureFramebuffer, presentSceneFramebuffer, resolveSceneFramebuffer,
} from "../init/framebuffers.js";

export function render(host, time) {
    host.renderer.forceResize();
    const state = host.draw(time, host.renderer.getPlayerRawPlane());
    // Held frames still need to advance the uploads that will release the hold.
    const uploads = host.uploadHost;
    applyReadyStreamGenerationBatch(uploads);
    // TSPS gives queued instances (including decks) a turn after the grid batch.
    const map = takePreparedQueuedMap(uploads);
    if (map) {
        const id = map.batchId;
        let next = map;
        do {
            const tags = host.renderer.queuedLocReloadBatchByMap;
            if (id !== undefined && tags.get(next.key) === id) tags.delete(next.key);
            applyQueuedMap(next);
            next = id !== undefined && uploads.mapsToLoad[0]?.batchId === id
                ? uploads.mapsToLoad.shift() : undefined;
        } while (next);
    }
    if (uploads.mapsToLoad.length) uploads.scheduleDraw();
    host.spotAnimCache.endFrame();
    host.groundItems.endFrame();
    host.playerRenderer.endFrame();
    return state;
}

function bindViewport(gl, viewport, width, height) {
    const rect = viewportRect(viewport, width, height);
    gl.viewport(rect.x, height - rect.y - rect.height, rect.width, rect.height);
}

export function beginSceneFrame(host, gl, canvas, sceneProgram, squareReady, now, viewport) {
    if (host.sceneFrameGL !== gl) {
        host.clearSceneFrame();
        host.sceneFrameGL = gl;
    }
    const {width, height} = host.getSceneRenderSize(canvas);
    const frame = host.textureFramebuffer = initTextureFramebuffer(
        gl, host.textureFramebuffer, width, height, host.getRequestedMsaaSamples(), canvas.width, canvas.height,
    );
    if (host.sceneFrameHold.update(frame.heldFrameValid, squareReady, now)) {
        presentSceneFramebuffer(gl, frame);
        gl.useProgram(sceneProgram);
        return true;
    }
    if (frame.ready) {
        frame.heldFrameValid = false;
        gl.bindFramebuffer(gl.FRAMEBUFFER, frame.sceneFramebuffer ?? frame.sceneResolveFramebuffer ?? frame.textureFramebuffer);
        bindViewport(gl, viewport, frame.width, frame.height);
    } else {
        bindViewport(gl, viewport, gl.drawingBufferWidth, gl.drawingBufferHeight);
    }
    gl.useProgram(sceneProgram);
    return false;
}

export function finishSceneFrame(host, gl, sceneProgram, squareReady, viewport, drawOverlays) {
    const frame = host.textureFramebuffer;
    if (!frame.ready) {
        drawOverlays?.();
        return;
    }
    resolveSceneFramebuffer(gl, frame);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame.textureFramebuffer);
    bindViewport(gl, viewport, frame.outputWidth, frame.outputHeight);
    drawOverlays?.();
    frame.heldFrameValid = squareReady;
    presentSceneFramebuffer(gl, frame);
    gl.useProgram(sceneProgram);
}

export function checkFrameInteractions(host) {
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

export function updateMapStreaming(host, position, cameraX, cameraZ, inInstance, refresh, streamAroundPlayer = false) {
    // TSPS passes the projected player centre into MapManager. Camera position
    // only determines queue order.
    host.playerPosUni[0] = position.x + 0.5;
    host.playerPosUni[1] = position.z + 0.5;
    const renderDistance = host.getFrameRenderDistanceTiles();
    if (!inInstance) {
        const {x, y} = getRenderCullTile(host);
        const settings = host.osrsClient?.clientPlugins?.scenerySettings?.();
        host.syncMapStreamingPolicy?.(settings);
        host.mapManager.update({x, z: y, streamAroundPlayer}, refresh, cameraX, cameraZ, renderDistance,
            settings?.retainReducedSceneryUntil);
        syncSceneryDetail(host);
    }
    return renderDistance;
}

export function prepareWorldFrame(host, gl, renderDistance) {
    if (host.brightnessUniform) gl.uniform1f(host.brightnessUniform, host.osrsClient?.brightness ?? 0.8);
    if (host.colorBandingUniform) gl.uniform1f(host.colorBandingUniform, host.colorBanding ?? 255);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const lodDistance = resolveEffectiveLodThresholdTiles(host, renderDistance);
    return {cullTile: getRenderCullTile(host), renderDistance, lodDistance};
}
