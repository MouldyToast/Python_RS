import assert from "node:assert/strict";
import { test } from "node:test";
import { WidgetInputController } from "../web/game/widgets/WidgetInputController.js";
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

test("Welcome keeps prepared gameframe groups and runs the open listeners on replay", async () => {
    const loads = [];
    const prepares = [];
    const opens = [];
    const top = 161 << 16;
    const pane = top | 1;
    const chat = 162 << 16;
    const manager = new WidgetManager({loadWidgetGroup: async id => {
        loads.push(id);
        const uid = id << 16;
        const root = {uid, groupId: id, parentUid: -1, type: 0, onLoad: [id]};
        const widgets = new Map([[uid, root]]);
        if (id === 161) widgets.set(pane, {uid: pane, groupId: 161, parentUid: top, type: 0});
        return {root, widgets};
    }});
    manager.prepareOnLoad = async widgets => {
        prepares.push(widgets.values().next().value.groupId);
        return new Map();
    };
    manager.onLoadListener = id => opens.push(id);
    manager.resize(1000, 640);
    const gameframe = await manager.setRootInterface(161);
    const chatbox = await manager.openSubInterface(pane, 162, 1);

    await manager.setRootInterface(378);
    assert.deepEqual([...manager.groups.keys()], [378]);
    assert.equal(manager.interfaceParents.size, 0);
    assert.equal(manager.getWidgetByUid(chat), chatbox.widgets.get(chat));

    assert.equal(await manager.setRootInterface(161), gameframe);
    assert.equal(await manager.openSubInterface(pane, 162, 1), chatbox);
    assert.deepEqual(loads, [161, 162, 378]);
    assert.deepEqual(prepares, [161, 162, 378]);
    assert.deepEqual(opens, [161, 162, 378, 161, 162]);

    await manager.closeSubInterface(pane);
    assert.equal(manager.getWidgetByUid(chat), undefined);
    manager.clear();
    assert.equal(manager.getWidgetByUid(top), undefined);
});

test("replacing All Settings restores chat after the widget manager closes the old modal", async () => {
    const gameframe = 161 << 16;
    const chatPane = gameframe | 96;
    const mainModal = gameframe | 16;
    const manager = new WidgetManager({loadWidgetGroup: async groupId => {
        const uid = groupId << 16;
        const root = {uid, groupId, parentUid: -1, type: 0};
        const widgets = new Map([[uid, root]]);
        if (groupId === 161) {
            for (const pane of [chatPane, mainModal]) {
                widgets.set(pane, {uid: pane, groupId, parentUid: uid, type: 0});
            }
        }
        return {root, widgets};
    }});
    const scripts = [];
    const controller = Object.create(WidgetInputController.prototype);
    controller.client = {
        widgetManager: manager,
        runWidgetListener(widget, args) {
            assert.equal(manager.interfaceParents.has(mainModal), false);
            scripts.push([widget.uid, ...args]);
        },
    };
    manager.onInterfaceClose = groupId => controller.onInterfaceClosed(groupId);
    await manager.setRootInterface(161);
    await manager.openSubInterface(chatPane, 162, 1);
    await manager.openSubInterface(mainModal, 134, 0);
    await manager.openSubInterface(mainModal, 12, 0);
    await manager.closeSubInterface(mainModal);
    assert.deepEqual(scripts, [[162 << 16, 2158]]);
});
