import assert from "node:assert/strict";
import { test } from "node:test";
import { CameraPlugin } from "../web/game/plugins/camera/CameraPlugin.js";
import { RuneLite } from "../web/runelite/client/RuneLite.js";
import { CLIENT_TOKEN } from "../web/runelite/client/plugins/PluginInjector.js";
import { CORE_PLUGINS } from "../web/runelite/client/plugins/index.js";
import { CameraViewport, cameraDistance, viewportRect } from "../web/game/CameraViewport.js";
import { projectOverlay } from "../web/ui/devoverlay/Overlay.js";
import { Frustum } from "../web/game/Frustum.js";
import { cameraView, installOrbit } from "../web/camera.js";
import { screenToRay } from "../web/render/render/interact/menu2.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { Cs2Vm } from "../web/rs/cs2/Cs2Vm.js";
import { getWidgetScrollWheelInput } from "../web/game/widgets/input/widgetScrollWheelInput.js";

function execute(vm, opcode, ...values) {
    vm.intStackSize = 0;
    for (const value of values) vm.pushInt(value);
    vm.handlers.get(opcode)(vm.createHandlerContext());
    return [...vm.intStack.slice(0, vm.intStackSize)];
}

test("rev243 viewport opcodes share a camera across calls and replace it on session reset", () => {
    const client = new OsrsClient();
    const widgetManager = {};
    const vm = client.cs2Vm = new Cs2Vm({widgetManager, cameraViewport: client.cameraViewport});
    assert.deepEqual(execute(vm, 5531), [50]);
    assert.deepEqual(execute(vm, 6204), [256, 320]);
    assert.deepEqual(execute(vm, 6203), [-1, -1]);
    widgetManager.viewportWidget = {width: 974, height: 640};
    execute(vm, 6200, 512, 487);
    assert.deepEqual(execute(vm, 6205), [512, 486]);
    execute(vm, 6201, 300, 400);
    assert.deepEqual(execute(vm, 6204), [300, 400]);
    execute(vm, 6201, -1, 65536);
    assert.deepEqual(execute(vm, 6204), [256, 320]);
    execute(vm, 5530, -5);
    assert.deepEqual(execute(vm, 5531), [0]);
    execute(vm, 5530, 75);
    assert.equal(client.cameraViewport.followHeight, 75);
    client.resetWidgetSession();
    execute(vm, 5530, 100);
    assert.deepEqual(execute(client.cs2Vm, 5531), [50]);
    assert.equal(client.cameraViewport.followHeight, 50);
});

test("ng.ci truncates interpolation before scaling and sy uses the effective height", () => {
    const camera = new CameraViewport();
    for (const [height, scale, distance] of [[334,256,1332],[384,265,1498],[434,266,1665]]) {
        const v = camera.shape(512, height);
        assert.equal(v.scale, scale);
        assert.equal(cameraDistance(0.75, v.zoom) * 128, distance);
    }
    camera.setFov(512, 512);
    assert.equal(camera.shape(974,640).scale, 981);
    camera.setClamp(512, 512, 512, 512);
    const wide = camera.shape(1000, 334);
    assert.deepEqual([wide.x, wide.width, wide.height, wide.scale], [244, 512, 334, 512]);
    const tall = camera.shape(512, 800);
    assert.deepEqual([tall.y, tall.height, tall.zoom], [233, 334, 256]);
    camera.setClamp(0, 0, 0, 0);
    assert.equal(camera.shape(1000, 334).width, 1000);
});

test("letterbox, widget offset, scaled picking and projection use the same viewport", () => {
    const camera = new CameraViewport();
    camera.setClamp(512, 512, 512, 512);
    const viewport = camera.scene({canvasWidth: 1100, canvasHeight: 500,
        viewportWidget: {x: 20, y: 15, width: 1000, height: 334}, getWidgetOffset: () => ({x: 30, y: 5})});
    assert.deepEqual(viewportRect(viewport, 2200, 1000), {x:588, y:40, width:1024, height:668});
    const view = cameraView({yaw: 0, pitch: 0, distance: 10}, [0,0,0], viewport);
    const host = {canvas: {getBoundingClientRect: () => ({left: 0, top: 0, width: 550, height: 250})},
        interactionView: {view, baseX:0, baseZ:0}};
    assert.equal(screenToRay(host, 146, 90), undefined);
    assert.equal(screenToRay(host, 403, 90), undefined);
    const ray = screenToRay(host, 339, 93.5);
    assert.equal(ray.focalPx, 256);
    assert.deepEqual(ray.direction, [-0.25, 0, -1]);
    assert.equal(view.projectionMatrix[0], 2);
    assert.equal(view.matrix[0], -2);
    const rect = viewportRect(viewport, 550, 250);
    const [x, y] = projectOverlay(view.matrix, -2.5, 0, 0, rect.width, rect.height);
    assert.deepEqual([rect.x + x, rect.y + y], [339, 93.5]);
    const frustum = new Frustum();
    frustum.setPlanes(view.matrix);
    const visible = x => frustum.intersectsBox({min:[x,0,0], max:[x,0,0]});
    assert.equal(visible(4.99), true);
    assert.equal(visible(5.01), false);
});

test("the viewport listener receives wheel input only below unblocked widgets", () => {
    const widget = {uid: 1, type: 0, onScroll: [39, -2147483646]};
    const panel = {uid: 2, type: 3};
    const client = {widgetManager: {getWidgetByUid: id => id === 1 ? widget : panel, isEffectivelyHidden: () => false}};
    const hit = widget => ({x: 0, x0: 0, y0: 0, x1: 500, y1: 500, widget});
    const wheel = (...widgets) => getWidgetScrollWheelInput(client, widgets.map(hit), 42, 10);
    assert.deepEqual(wheel(widget), {blocked: true, listeners: [{widget, mouseX:42}]});
    assert.deepEqual(wheel(widget, panel).listeners, []);
    panel.onScroll = [100];
    assert.deepEqual(wheel(widget, panel).listeners.map(l => l.widget), [panel]);
});


test("the orbit reads back 14-bit pitch, and forcing an angle uses the same units", () => {
    const controls = installOrbit(new EventTarget(), () => {});
    assert.deepEqual(controls.getCameraAngles(), {pitch: 244, yaw: 256});
    // The distance calculation rounds in 11 bits. CS2 shifts the 14-bit result.
    controls.orbit.pitch = 244.75 * Math.PI / 1024;
    assert.equal(controls.getCameraAngles().pitch, 244);
    assert.equal(cameraDistance(controls.orbit.pitch, 256) * 128, 1335);
    for (const [requested, expected] of [[0,128], [128,128], [225,225], [310,310], [383,383], [512,383]]) {
        controls.setCameraAngles(requested, 1536);
        assert.deepEqual(controls.getCameraAngles(), {pitch:expected, yaw:1536});
        assert.ok(Math.abs(controls.orbit.pitch - expected * Math.PI / 1024) < 1e-7);
    }
    controls.setPitchRelaxed(true);
    controls.setCameraAngles(0, 0);
    assert.equal(controls.orbit.pitch, Math.fround(Math.PI / 8192));
    controls.setCameraAngles(521, 1024);
    assert.equal(controls.getCameraAngles().pitch, 520);
    controls.setPitchRelaxed(false);
    assert.deepEqual(controls.getCameraAngles(), {pitch:383, yaw:1024});
    controls.dispose();
});

test("middle drag, plugin changes and disposal keep one requested pitch", async () => {
    assert.ok(CORE_PLUGINS.includes(CameraPlugin));
    const canvas = new EventTarget();
    canvas.setPointerCapture = id => { canvas.captured = id; };
    const controls = installOrbit(canvas, () => {});
    const client = {renderer: controls};
    const {configManager, pluginManager} = new RuneLite(client);
    pluginManager.getInjector().provide(CLIENT_TOKEN, client);
    pluginManager.loadCorePlugins([CameraPlugin]);
    await new Promise(setImmediate);
    const pointer = (type, clientY, pointerId = 1) =>
        canvas.dispatchEvent(Object.assign(new Event(type), {button: 1, pointerId, clientX: 10, clientY}));
    const pitch = () => controls.getCameraAngles().pitch;
    pointer("pointerdown", 500);
    assert.equal(canvas.captured, 1);
    pointer("pointermove", 0, 2);
    assert.equal(pitch(), 244);
    pointer("pointermove", 0);
    assert.equal(pitch(), 128);
    pointer("pointermove", 10);
    assert.equal(pitch(), 138);
    pointer("pointermove", 500);
    assert.equal(pitch(), 383);
    configManager.setConfiguration("zoom", "relaxCameraPitch", "true");
    pointer("pointermove", 750);
    assert.equal(pitch(), 520);
    await pluginManager.setPluginEnabled(CameraPlugin, false);
    assert.equal(pitch(), 383);
    pointer("lostpointercapture", 750);
    pointer("pointermove", 0);
    assert.equal(pitch(), 383);
    controls.dispose();
    pointer("pointerdown", 500);
    pointer("pointermove", 0);
    assert.equal(pitch(), 383);
});
