import assert from "node:assert/strict";
import { test } from "node:test";
import { GameRenderer } from "../web/game/GameRenderer.js";
import { Renderer } from "../web/game/render/Renderer.js";
import { RenderStats } from "../web/game/render/RenderStats.js";
import { PerformanceConfig, PerformanceMode } from "../web/game/performance/PerformanceConfig.js";
import { initPerformancePolicy, refreshPerformancePolicy } from "../web/game/performance/PerformancePolicy.js";
import { ConfigManager } from "../web/runelite/client/config/ConfigManager.js";

test("Performance FPS limit preserves the in-game target and hidden-tab ceiling", () => {
    const priorDocument = globalThis.document;
    const config = new ConfigManager();
    config.setConfigValue(PerformanceConfig, "mode", PerformanceMode.LOW);
    initPerformancePolicy(config);
    const renderer = Object.create(GameRenderer.prototype);
    renderer.osrsClient = { targetFps: 60 };
    globalThis.document = { hidden: false };
    try {
        assert.equal(renderer.getEffectiveFpsLimit(), 30);
        config.setConfigValue(PerformanceConfig, "fpsLimit", 0);
        refreshPerformancePolicy();
        assert.equal(renderer.getEffectiveFpsLimit(), 60);
        globalThis.document.hidden = true;
        assert.equal(renderer.getEffectiveFpsLimit(), 30);
        renderer.osrsClient.backgroundFpsLimit = 15;
        assert.equal(renderer.getEffectiveFpsLimit(), 15);
        renderer.osrsClient.backgroundFpsLimit = 0;
        assert.equal(renderer.getEffectiveFpsLimit(), 60);
    } finally {
        if (priorDocument === undefined) delete globalThis.document;
        else globalThis.document = priorDocument;
    }
});

test("a capped RAF keeps drawing queued work and a live cap change wakes it", () => {
    const previousRequest = globalThis.requestAnimationFrame;
    const previousCancel = globalThis.cancelAnimationFrame;
    const frames = new Map();
    let id = 0;
    globalThis.requestAnimationFrame = callback => {
        frames.set(++id, callback);
        return id;
    };
    globalThis.cancelAnimationFrame = frame => frames.delete(frame);
    const renderer = Object.create(Renderer.prototype);
    renderer.stats = new RenderStats();
    renderer.fpsLimit = 30;
    const times = [];
    const scheduler = renderer.createFrameScheduler(time => {
        times.push(time);
        return time;
    });
    function runRaf(time) {
        const [frame, callback] = frames.entries().next().value;
        frames.delete(frame);
        callback(time);
    }
    try {
        scheduler.schedule();
        for (let callback = 0; callback <= 91; callback++) runRaf(callback * 1000 / 90);
        assert.equal(times.length, 31);
        assert.ok(Math.abs(renderer.stats.frameTimeFps - 30) < 1);
        renderer.fpsLimit = 0;
        for (let callback = 92; callback <= 101; callback++) runRaf(callback * 1000 / 90);
        assert.equal(times.length, 41);
    } finally {
        scheduler.dispose();
        if (previousRequest === undefined) delete globalThis.requestAnimationFrame;
        else globalThis.requestAnimationFrame = previousRequest;
        if (previousCancel === undefined) delete globalThis.cancelAnimationFrame;
        else globalThis.cancelAnimationFrame = previousCancel;
    }
    assert.equal(frames.size, 0);
});
