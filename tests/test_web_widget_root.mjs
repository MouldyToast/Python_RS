import assert from "node:assert/strict";
import { test } from "node:test";
import { WidgetManager } from "../web/widgets/WidgetManager.js";

const rootUid = 378 << 16;
const childUid = rootUid | 2;

function createGroup() {
    const root = {
        uid: rootUid, parentUid: -1, type: 0, isIf3: true,
        widthMode: 1, heightMode: 1, onLoad: [312],
    };
    const content = {
        uid: childUid, parentUid: rootUid, type: 0, isIf3: true,
        rawX: 0, rawY: 10, rawWidth: 765, rawHeight: 493, xPositionMode: 1,
    };
    return { root, widgets: new Map([[rootUid, root], [childUid, content]]) };
}

test("root layouts before and after onLoad and does not rerun it on resize", async () => {
    const decoded = createGroup();
    const manager = new WidgetManager({ loadWidgetGroup: async () => decoded });
    let runs = 0;
    manager.onLoadListener = (scriptId, widget) => {
        runs++;
        assert.equal(scriptId, 312);
        assert.equal(widget.width, 1000);
        const content = manager.getWidgetByUid(childUid);
        assert.equal(content.x, 117);
        assert.equal(content.y, 10);
        content.rawY += 5;
    };

    await manager.setRootInterface(378);
    assert.equal(runs, 0);
    manager.resize(1000, 600);
    assert.equal(manager.getWidgetByUid(childUid).y, 15);
    manager.resize(1200, 700);
    assert.equal(manager.getWidgetByUid(childUid).x, 217);
    assert.equal(decoded.widgets.get(childUid).rawY, 10);
    assert.equal(runs, 1);
});

test("clearing a session discards a pending root even when its group is reopened", async () => {
    const loads = [];
    const manager = new WidgetManager({
        loadWidgetGroup: () => new Promise(resolve => loads.push(resolve)),
    });
    const previous = manager.setRootInterface(378);
    manager.clear();
    const current = manager.setRootInterface(378);
    loads[0](createGroup());
    assert.equal(await previous, undefined);
    assert.equal(manager.getWidgetByUid(rootUid), undefined);
    loads[1](createGroup());
    assert.equal((await current).groupId, 378);
    assert.equal(manager.getWidgetByUid(rootUid).uid, rootUid);
});
