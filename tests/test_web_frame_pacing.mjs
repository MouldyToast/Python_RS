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

function schedulerFixture(t, limit, draw = () => {}) {
    const frames = new Map();
    const timers = new Map();
    const document = Object.assign(new EventTarget(), {hidden: false});
    let id = 0;
    const globals = {
        document,
        requestAnimationFrame(callback) {
            frames.set(++id, callback);
            return id;
        },
        cancelAnimationFrame: key => frames.delete(key),
        setTimeout(callback, delay) {
            timers.set(++id, {callback, delay});
            return id;
        },
        clearTimeout: key => timers.delete(key),
    };
    const previous = new Map(Object.keys(globals).map(key => [key, globalThis[key]]));
    Object.assign(globalThis, globals);
    const renderer = Object.create(Renderer.prototype);
    renderer.stats = new RenderStats();
    renderer.fpsLimit = limit;
    const times = [];
    const scheduler = renderer.createFrameScheduler(time => {
        times.push(time);
        return draw(time);
    });
    t.after(() => {
        scheduler.dispose();
        for (const [key, value] of previous) {
            if (value === undefined) delete globalThis[key];
            else globalThis[key] = value;
        }
    });
    function runRaf(time) {
        assert.equal(frames.size, 1);
        assert.equal(timers.size, 0);
        const [key, callback] = frames.entries().next().value;
        frames.delete(key);
        callback(time);
    }
    function visibility(hidden) {
        document.hidden = hidden;
        document.dispatchEvent(new Event("visibilitychange"));
    }
    return {renderer, scheduler, times, runRaf, visibility, frames, timers};
}

test("a quiet scene renders every foreground refresh without a timer or external wakeup", t => {
    const {scheduler, runRaf, times, frames} = schedulerFixture(t, 240, time => time + 20);
    scheduler.schedule();
    for (let i = 0; i < 144; i++) runRaf(i * 1000 / 144);
    assert.equal(times.length, 144);
    scheduler.dispose();
    scheduler.schedule();
    assert.equal(frames.size, 0);
});

test("a capped RAF keeps drawing queued work and a live cap change wakes it", t => {
    const {renderer, scheduler, runRaf, times} = schedulerFixture(t, 30, time => time);
    scheduler.schedule();
    for (let callback = 0; callback <= 91; callback++) runRaf(callback * 1000 / 90);
    assert.equal(times.length, 31);
    assert.ok(Math.abs(renderer.stats.frameTimeFps - 30) < 1);
    renderer.fpsLimit = 0;
    for (let callback = 92; callback <= 101; callback++) runRaf(callback * 1000 / 90);
    assert.equal(times.length, 41);
});

test("TSPS deadlines tolerate early refreshes and do not repay a long stall", t => {
    const {renderer, scheduler, runRaf, times} = schedulerFixture(t, 60, time => time);
    scheduler.schedule();
    for (const time of [0, 8, 16, 24, 32, 500, 508, 516]) runRaf(time);
    assert.deepEqual(times, [0, 16, 32, 500, 516]);
    renderer.fpsLimit = 30;
    for (const time of [520, 536, 553]) runRaf(time);
    assert.deepEqual(times.slice(-2), [520, 553]);
});

test("hidden tabs switch to one capped timer and cancel it on return or disposal", t => {
    const {renderer, scheduler, runRaf, visibility, frames, timers, times} = schedulerFixture(t, 15, time => time);
    scheduler.schedule();
    runRaf(0);
    visibility(true);
    scheduler.schedule();
    assert.equal(frames.size, 0);
    assert.equal(timers.size, 1);
    const [key, timer] = timers.entries().next().value;
    assert.equal(timer.delay, 1000 / 15);
    timers.delete(key);
    renderer.fpsLimit = 30;
    timer.callback();
    assert.equal(times.length, 2);
    assert.equal(timers.size, 1);
    assert.equal(timers.values().next().value.delay, 1000 / 30);
    visibility(false);
    runRaf(times[1] + 1);
    assert.equal(times.length, 3);
    visibility(true);
    scheduler.dispose();
    visibility(false);
    assert.equal(frames.size + timers.size, 0);
});

test("render errors, duplicate requests and disposal during draw leave at most one callback", t => {
    const {scheduler, runRaf, frames, timers} = schedulerFixture(t, 0, time => {
        if (!time) throw new Error("draw failed");
        scheduler.schedule();
        scheduler.schedule();
        if (time === 2) scheduler.dispose();
    });
    scheduler.schedule();
    assert.throws(() => runRaf(0), /draw failed/);
    runRaf(1);
    runRaf(2);
    assert.equal(frames.size + timers.size, 0);
});

test("a scene started in a hidden tab waits for startup and uses the TSPS uncapped timer", t => {
    const {scheduler, runRaf, visibility, frames, timers, times} = schedulerFixture(t, 0);
    visibility(true);
    assert.equal(frames.size + timers.size, 0);
    scheduler.schedule();
    assert.equal(timers.values().next().value.delay, 16);
    visibility(false);
    runRaf(1);
    assert.deepEqual(times, [1]);
});
