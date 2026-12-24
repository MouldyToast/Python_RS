import { computeWidgetRoots } from "../web/widgets/gl/widgetsOverlayFactory.js";
import assert from "node:assert/strict";
import test from "node:test";
import { WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";
import { WidgetManager } from "../web/widgets/WidgetManager.js";
import { MINIMAP_DOTS_MS, MINIMAP_REFRESH_MS } from "../web/widgets/gl/minimapSignature.js";

test("minimap invalidates at 100 ms for moving dots, 200 ms at rest and immediately on local movement", () => {
    const manager = new WidgetManager({});
    const minimap = manager.minimapWidget = {uid: 1};
    manager.isEffectivelyHidden = () => false;
    const update = (signature, time, dots) => manager.updateMinimap(signature, time, MINIMAP_REFRESH_MS, dots, MINIMAP_DOTS_MS);
    assert.equal(update(1, 0, 1), 200);
    assert.deepEqual([...manager.preciseDirtyWidgets], [minimap]);
    manager.preciseDirtyWidgets.clear();
    assert.equal(update(1, 99, 2), 100);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
    assert.equal(update(1, 100, 2), 300);
    manager.preciseDirtyWidgets.clear();
    assert.equal(update(1, 299, 2), 300);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
    assert.equal(update(1, 300, 2), 500);
    manager.preciseDirtyWidgets.clear();
    assert.equal(update(2, 301, 2), 501);
    assert.deepEqual([...manager.preciseDirtyWidgets], [minimap]);
    manager.preciseDirtyWidgets.clear();
    manager.minimapState = 2;
    assert.equal(update(2, 302, 2), Infinity);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
});

test("partial HUD redraw clears only the minimap rectangle and preserves hit regions", () => {
    const mapContainer = {uid: (161 << 16) | 95, type: 0, x: 200, y: 0, width: 150, height: 150};
    const minimap = {uid: 1, x: 10, y: 10, width: 100, height: 100, type: 3, filled: true};
    const unrelated = {uid: 2, x: 115, y: 10, width: 30, height: 30, type: 3, filled: true};
    const manager = new WidgetManager({});
    manager.getWidgetByUid = uid => uid === mapContainer.uid ? mapContainer : undefined;
    manager.isEffectivelyHidden = () => false;
    manager.getStaticChildrenByParentUid = uid => uid === mapContainer.uid ? [minimap, unrelated] : [];
    manager.invalidateWidgetRect(minimap);
    const calls = [];
    const renderer = {begin: (...args) => calls.push(["begin", ...args]), clip() {},
        drawQuad: (_, x, y, width, height) => calls.push(["quad", x, y, width, height])};
    const overlay = new WidgetsOverlay({}, {}, renderer, {}, {}, {});
    const damage = {x0: 210, y0: 10, x1: 310, y1: 110};
    const hitRects = [{widget: minimap, ...damage}, {widget: unrelated}];
    manager.registerRootWidget(mapContainer);
    overlay.hitRects = hitRects;
    assert.equal(overlay.redrawDirtyRects(manager, {manager, hitRects, clip: {x0: 0, y0: 0, x1: 350, y1: 150}}, 350, 150), true);
    assert.deepEqual(calls, [["begin", 350, 150, damage], ["quad", 210, 10, 100, 100]]);
    assert.equal(overlay.hitRects, hitRects);
    assert.equal(hitRects.length, 2);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
});

test("the atmosphere paints once behind the gameframe on full and partial redraws", async () => {
    const top = 161 << 16, fade = 174 << 16;
    const group = widgets => ({widgets: new Map(widgets.map(w => [w.uid, w]))});
    const rect = (uid, parentUid, color) => ({uid, groupId: uid >>> 16, parentUid, color,
        type: color === undefined ? 0 : 3, filled: true, widthMode: 1, heightMode: 1});
    const frame = group([rect(top, -1), rect(top | 1, top), rect(top | 95, top, 95),
        rect(top | 96, top, 96), rect(top | 97, top, 97)]);
    const atmosphere = group([rect(fade, -1, 0)]);
    const manager = new WidgetManager({loadWidgetGroup: async id => id === 161 ? frame : atmosphere});
    manager.resize(512, 334);
    await manager.setRootInterface(161);
    await manager.openSubInterface(top | 1, 174, 1);
    const draws = [];
    const canvas = {dataset: {}, style: {}};
    const overlay = new WidgetsOverlay(canvas, {}, {
        begin() {}, clip() {}, drawQuad(...args) { draws.push(args[5]); },
    }, {getFont() {}}, {}, {widgetManager: manager, clientState: {}}, computeWidgetRoots);
    overlay.getOverlayRenderSize = () => ({width: 512, height: 334, bufferWidth: 512, bufferHeight: 334,
        cssScale: 1, renderScale: 1});
    overlay.draw();
    assert.deepEqual(draws.splice(0), [0, 97, 95, 96]);
    manager.invalidateWidgetRect(manager.getWidgetByUid(top | 95));
    overlay.lastDrawAt = -Infinity;
    overlay.draw();
    assert.deepEqual(draws, [0, 97, 95, 96]);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
});
