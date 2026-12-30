import assert from "node:assert/strict";
import test from "node:test";
import { crc32 } from "node:zlib";
import { markerStroke } from "../web/game/plugins/groundmarkers/MinimapStroke.js";
import { createMinimapGeometry } from "../web/game/scene/minimapProjection.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { getUiRenderMetrics, setOsrsInterfaceScalingPercent, widgetPoint } from "../web/ui/UiScale.js";

test("239 mouse, RuneLite Perspective and Java2D BasicStroke across every zoom and UI percentage", () => {
    const renderer = new MinimapRenderer({setMask() {}});
    const widget = {width: 151, height: 149};
    const mask = {width: 149, height: 147, contains: () => true};
    const canvas = {getBoundingClientRect: () => ({left: 13, top: 19})};
    const clicks = new Int32Array(3), corners = new Int32Array(10);
    const alpha = new Uint8Array(32 * 32);
    let mouse = 0, overlay = 0, stroke = 0;
    for (let q = 8; q <= 32; q++) for (let p = 100; p <= 400; p++) for (let d = 1; d <= 3; d++) {
        setOsrsInterfaceScalingPercent(p);
        const {cssScale} = getUiRenderMetrics(3200, 2300, d, true);
        const yaw = (q * 503 + p * 137 + d * 601) & 16383;
        const x = 3200 + (((p * 23 + d) & 127) + 0.375) / 128;
        const z = 3200 + (((q * 13 + p * 19) & 127) + 0.625) / 128;
        renderer.begin(mask, yaw * Math.PI / 8192, q / 16);
        const frame = createMinimapGeometry({x, z}, renderer, widget, 3, 5, {baseX: 3152, baseY: 3152});
        const input = frame.clicks(mask, {x0: 3, y0: 5, x1: 154, y1: 154});
        const dx = (p * 7 + d * 17) % 99 - 49, dy = (q * 5 + p * 3 + d * 7) % 99 - 49;
        const press = widgetPoint(canvas, {clientX: 13 + (77 + dx + 0.3) * cssScale,
            clientY: 19 + (78 + dy + 0.8) * cssScale}, cssScale);
        const tile = input.tileAt(...press);
        clicks.set([tile.x, tile.y, input.headingAt(...press)]);
        mouse = crc32(clicks, mouse);
        const points = [[0, 0], [0, 1], [1, 1], [1, 0], [(p * 13 + d) % 87 - 43, (p + q * 13) % 51 - 25]]
            .map(([u, v], i) => {
                const pt = frame.worldToMinimap(3200 + u, 3200 + v);
                const local = pt ? [pt[0] - 62, pt[1] - 63] : [-999, -999];
                corners.set(local, i * 2);
                return local;
            });
        overlay = crc32(corners, overlay);
        const image = markerStroke(points.slice(0, 4));
        alpha.fill(0);
        for (let j = 0; j < image.height; j++) {
            const offset = j * image.width;
            alpha.set(image.alpha.subarray(offset, offset + image.width), (j + image.y) * 32 + image.x);
        }
        stroke = crc32(alpha, stroke);
    }
    // Java 21, little-endian int32 values in loop order. Last CRC covers
    // complete 32x32 TYPE_INT_ARGB alpha planes, antialiased drawPolygon.
    assert.deepEqual([mouse, overlay, stroke], [415824452, 2957247176, 3608673087]);
});

test("widget input dispatches the signed report, consumes wheel notches and steers from the pointer", async () => {
    const {WidgetInputController} = await import("../web/game/widgets/WidgetInputController.js");
    const {OsrsClient} = await import("../web/game/OsrsClient.js");
    const {WidgetManager} = await import("../web/widgets/WidgetManager.js");
    const {WheelNotchCounter} = await import("../web/game/InputManager.js");
    const client = new OsrsClient();
    const manager = client.widgetManager = new WidgetManager({});
    const widget = manager.minimapWidget = {contentType: 1338, width: 151, height: 151};
    const clip = {x0: 0, y0: 0, x1: 151, y1: 151};
    const canvas = Object.assign(new EventTarget(), {parentElement: new EventTarget(),
        getBoundingClientRect: () => ({left: 5, top: 7})});
    const frame = createMinimapGeometry({x: 3200.5, z: 3200.25},
        {zoom: 0.5, sin16: 65536, cos16: 0, yaw: 4096}, widget, 0, 0, {baseX: 3152, baseY: 3152});
    const clickGeometry = frame.clicks({...widget, contains: (x, y) => x >= 20 && x <= 130}, clip);
    const overlay = {client, canvas, cssScale: 1.75, point: e => widgetPoint(canvas, e, 1.75),
        minimap: {clickGeometry}, hitRects: [{widget, ...clip}]};
    const sent = [];
    const socket = {readyState: WebSocket.OPEN, send: data => sent.push(JSON.parse(data))};
    new WidgetInputController(client, overlay, () => socket, {wheelNotchCounter: new WheelNotchCounter()});
    const press = (button = 0) => canvas.dispatchEvent(Object.assign(new Event("pointerdown"),
        {clientX: 5 + 69.5 * 1.75, clientY: 7 + 78.25 * 1.75, button, ctrlKey: true, shiftKey: true}));
    press();
    assert.deepEqual(sent.pop(), {type: "walk", x: 3202, z: 3197, ctrl: true,
        minimap: {dx: -6, dy: 3, yaw: 512, fineX: 6208, fineY: 6176, shift: true}});
    assert.deepEqual(client.clientState.destination, {x: 3202, y: 3197});
    client.minimapZoomEnabled = true;
    client.minimapZoom = 2;
    const wheel = () => canvas.parentElement.dispatchEvent(Object.assign(new Event("wheel", {cancelable: true}),
        {clientX: 8, clientY: 9, deltaY: -3, deltaMode: 2}));
    assert.equal(wheel(), false);
    assert.equal(client.minimapZoom, 2.75);
    press(2);
    assert.equal(client.minimapZoom, 4);
    manager.minimapState = 1;
    press();
    client.interactionModes.set(-1, 0, 1);
    manager.minimapState = 3;
    press();
    assert.deepEqual(sent, []);
    client.interactionModes.set(-1, 2, 1);
    client.worldRenderer = {getControlledPlayerWorldViewId: () => 8};
    client.worldViewManager.worldEntities.set(8, {hasPosition: true});
    press();
    assert.deepEqual(sent, [{type: "set_heading", heading: 15}]);
    assert.equal(client.clientState.helmHeading.heading, 15);
});

test("rotated deck corners include the full miter and match Java at the bevel threshold", () => {
    const cases = [
        [[[24, 24], [23, 20], [26, 21], [24, 23]], 2361745571],
        [[[23, 24], [22, 31], [15, 32], [15, 23]], 1471333778],
        [[[24, 24], [23, 31], [16, 32], [15, 25]], 3543186420],
        [[[24, 24], [31, 25], [32, 32], [24, 32]], 2407967691],
        [[[24, 24], [23, 31], [16, 32], [16, 24]], 208085521],
    ];
    for (const [points, expected] of cases) {
        const {alpha, x, y, width, height} = markerStroke(points);
        const canvas = new Uint8Array(48 * 48);
        for (let row = 0; row < height; row++) {
            canvas.set(alpha.subarray(row * width, (row + 1) * width), (y + row) * 48 + x);
        }
        assert.equal(crc32(canvas), expected);
    }
});
