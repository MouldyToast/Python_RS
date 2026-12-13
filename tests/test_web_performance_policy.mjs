import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import { test } from "node:test";
import { getRenderPlayersForMap, shouldUseUnanimatedIdlePlayer } from "../web/render/player/PlayerRenderer.js";
import { MapManager } from "../web/game/MapManager.js";
import { SceneRaycaster } from "../web/game/scene/SceneRaycaster.js";
import { resolveEffectiveRenderDistanceTiles } from "../web/render/render/draw2.js";
import { resolveEffectiveLodThresholdTiles } from "../web/render/render/misc.js";
import { RuneLite } from "../web/runelite/client/RuneLite.js";
import { ConfigManager } from "../web/runelite/client/config/ConfigManager.js";
import { ClientPluginManager } from "../web/game/plugins/ClientPluginManager.js";
import { PerformanceConfig, PerformanceMode } from "../web/game/performance/PerformanceConfig.js";
import { PerformancePlugin } from "../web/game/performance/PerformancePlugin.js";
import { isDisplayFpsOn, toggleDisplayFps } from "../web/game/performance/DisplayFps.js";
import {
    computePerformancePolicy, getPerformancePolicy, resolveAutoTier, summarizeProbeSamples,
} from "../web/game/performance/PerformancePolicy.js";

const desktop = {
    handheld: false, ios: false, phone: false, coarsePointer: false,
    cores: 8, coresKnown: true, deviceMemoryGb: 8, signature: "desktop",
};
const phone = { ...desktop, handheld: true, phone: true, coarsePointer: true, signature: "phone" };

test("revision 243 follows TSPS desktop tiers and keeps the High handheld caps", () => {
    const config = new ConfigManager();
    const observed = [
        PerformanceMode.LOW, PerformanceMode.MEDIUM, PerformanceMode.HIGH,
    ].map(mode => {
        config.setConfigValue(PerformanceConfig, "mode", mode);
        const policy = computePerformancePolicy(config, { facts: desktop, probe: false });
        return [policy.sceneResolution, policy.drawDistanceCap, policy.lodThresholdCap,
            policy.fpsLimit, policy.sceneMsaaSamples, policy.workerCount];
    });
    assert.deepEqual(observed, [[0.5, 12, 6, 30, 0, 1], [1, 20, 20, 60, 0, 2], [1, 160, 160, 240, 4, 4]]);
    const high = computePerformancePolicy(config, { facts: phone });
    assert.deepEqual([high.workerCount, high.mapSquareCacheLimit, high.sceneChunkMaxSquares,
        high.sceneChunkMaxBytes, high.sceneMsaaSamples], [1, 64, 1, 24 << 20, 0]);
    assert.equal(high.cachePrefetch, false);
});

test("Auto uses hardware facts and excludes the first GPU sample", () => {
    assert.equal(resolveAutoTier(phone, 1), "low");
    assert.equal(resolveAutoTier({ ...desktop, cores: 2 }, 1), "low");
    assert.equal(resolveAutoTier(desktop, summarizeProbeSamples([100, 2, 1, 2.5])), "high");
    assert.equal(resolveAutoTier(desktop, 3.1), "medium");
    assert.equal(resolveAutoTier(desktop, 8.1), "low");
});

test("an explicit legacy setting migrates once and saved overrides win", () => {
    const config = new ConfigManager();
    assert.equal(computePerformancePolicy(config, { facts: phone }).preset, "auto-mobile");
    config.setConfiguration("runelite", "lowenddeviceplugin", "false");
    assert.equal(computePerformancePolicy(config, { facts: phone }).mode, "high");
    config.setConfiguration("runelite", "lowenddeviceplugin", "true");
    config.setConfigValue(PerformanceConfig, "sceneResolution", 80);
    config.setConfigValue(PerformanceConfig, "drawDistance", 45);
    config.setConfigValue(PerformanceConfig, "fpsLimit", 0);
    const policy = computePerformancePolicy(config, { facts: phone });
    assert.deepEqual([policy.mode, policy.sceneResolution, policy.explicitDrawDistance, policy.fpsLimit],
        ["high", 0.8, 45, 0]);
});

test("RuneLite registers Performance and applies live config through the plugin lifecycle", async () => {
    const applied = [];
    const client = {
        clientPlugins: new ClientPluginManager(),
        stateMachine: { subscribe() {} },
        worldRenderer: { applyPerformancePolicy: policy => applied.push(policy) },
    };
    const runeLite = new RuneLite(client, true);
    const { configManager, pluginManager } = runeLite;
    configManager.setConfigValue(PerformanceConfig, "mode", PerformanceMode.LOW);
    configManager.setConfiguration("runelite", "performanceplugin", "false");
    runeLite.load();
    assert.equal(getPerformancePolicy().workerCount, 1);
    assert.equal(MapManager.lowEnd, true);
    assert.equal(shouldUseUnanimatedIdlePlayer(26, true, false, false, 808, 808), true);
    assert.equal(shouldUseUnanimatedIdlePlayer(25, true, false, false, 808, 808), false);
    assert.equal(shouldUseUnanimatedIdlePlayer(26, false, false, false, 808, 808), false);
    assert.equal(shouldUseUnanimatedIdlePlayer(26, true, true, false, 808, 808), false);
    assert.equal(shouldUseUnanimatedIdlePlayer(26, true, false, true, 808, 808), false);
    const local = { id: 0, combatTargetPlayerIndex: 39 };
    const crowd = Array.from({length: 39}, (_, index) => ({id: index + 1}));
    const position = {x: 3200, z: 3200};
    const positions = new Map([[local, position], ...crowd.map(player => [player, {x: 3200 + player.id, z: 3200}])]);
    const selected = getRenderPlayersForMap([local, ...crowd], local, position, positions, 32);
    assert.equal(selected.length, 32);
    assert.deepEqual(selected.slice(0, 4).map(player => player.id), [0, 39, 1, 2]);
    assert.equal(selected.some(player => player.id === 38), false);
    const host = { osrsClient: { renderDistance: 25, lodDistance: 23 } };
    const raycaster = new SceneRaycaster(undefined, host.osrsClient);
    const distances = () => {
        const draw = resolveEffectiveRenderDistanceTiles(host);
        return [draw, resolveEffectiveLodThresholdTiles(host, draw), raycaster.drawDistance()];
    };
    assert.deepEqual(distances(), [12, 6, 25]);
    assert.equal(pluginManager.isEnabled(PerformancePlugin), true);
    await setImmediate();
    await pluginManager.setPluginEnabled(PerformancePlugin, false);
    assert.equal(pluginManager.isEnabled(PerformancePlugin), true);
    configManager.setConfigValue(PerformanceConfig, "mode", PerformanceMode.HIGH);
    assert.equal(applied.at(-1).sceneMsaaSamples, 4);
    assert.equal(MapManager.lowEnd, false);
    assert.deepEqual(distances(), [25, 23, 25]);
    configManager.setConfigValue(PerformanceConfig, "drawDistance", 40);
    assert.deepEqual(distances(), [40, 38, 40]);
    configManager.setConfigValue(PerformanceConfig, "drawDistance", 160);
    assert.deepEqual(distances(), [90, 90, 90]);
    assert.equal(toggleDisplayFps(configManager), true);
    assert.equal(isDisplayFpsOn(configManager), true);
    const plugin = pluginManager.getPlugin(PerformancePlugin);
    await pluginManager.stopPlugin(PerformancePlugin);
    const count = applied.length;
    configManager.setConfigValue(PerformanceConfig, "mode", PerformanceMode.MEDIUM);
    assert.equal(applied.length, count);
});
