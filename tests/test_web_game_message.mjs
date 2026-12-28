import test from "node:test";
import assert from "node:assert/strict";
import { WidgetManager } from "../web/widgets/WidgetManager.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";

test("revision 243 MESSAGE_GAME reads smart types, optional names and CP1252", () => {
    const bytes = Uint8Array.of(0x80, 0x81, 1, 65, 0, 0x80, 0);
    assert.deepEqual(decodeServerPacket("message_game", bytes), {
        type: "message_game", payload: {chatType: 129, from: "A", text: "€"},
    });
    assert.throws(() => decodeServerPacket("message_game", bytes.subarray(0, bytes.length - 1)), RangeError);
});

test("revision 243 chat filter updates keep public, private and trade fields separate", () => {
    assert.deepEqual(decodeServerPacket("chat_filter_settings", Uint8Array.of(255, 2)),
        {type: "chat_filter_settings", payload: {publicChatMode: 1, tradeChatMode: 2}});
    assert.deepEqual(decodeServerPacket("chat_filter_private", Uint8Array.of(2)),
        {type: "chat_filter_settings", payload: {privateChatMode: 2}});
});

test("ordered server game messages reach session history without repainting before transmit", async () => {
    const client = new OsrsClient();
    let redraws = 0;
    client.onWidgetRender = () => redraws++;
    client.widgetManager = new WidgetManager();
    client.widgetManager.root = {};
    client.widgetManager.consumeAllRootDirty();
    const packet = {type: "message_game", bytes: Buffer.from([0, 0, 65, 0]).toString("base64")};
    await client.applyServerPacket(packet);
    await client.applyServerPacket(packet);
    assert.deepEqual(client.chatHistory.getMessagesOfType(0).map(message => message.text), ["A", "A"]);
    assert.equal(redraws, 0);
    assert.equal(client.clientState.inInstance, false);

    client.resetWidgetSession();
    assert.equal(client.chatHistory.getMessagesOfType(0).length, 0);
});

test("CS2 chat listeners coalesce a batch and catch up when a hidden widget becomes visible", async () => {
    const {Cs2Vm} = await import("../web/rs/cs2/Cs2Vm.js");
    const {Opcodes} = await import("../web/rs/cs2/Opcodes.js");
    const client = new OsrsClient();
    const widget = {uid: (162 << 16), groupId: 162, hidden: true};
    const group = {groupId: 162, widgets: new Map([[widget.uid, widget]])};
    const manager = client.widgetManager = {
        root: {initialized: true},
        groups: new Map([[162, group]]),
        rootInterface: 162,
        getAllGroupRoots: id => id === 162 ? [widget] : [],
        getStaticChildrenByParentUid: () => [],
        interfaceParents: new Map(),
        getWidgetByUid: uid => group.widgets.get(uid),
        isEffectivelyHidden: () => widget.hidden,
        beginBatch() {}, endBatch() {},
        isAnyRootDirty: () => false, preciseDirtyWidgets: new Set(), childRebuilds: new Map(),
        invalidateWidgetRender() {},
    };
    const vm = new Cs2Vm({widgetManager: manager, getChatHistory: () => client.chatHistory});
    const bind = {
        id: -1, localIntCount: 0, localObjCount: 0, localLongCount: 0,
        instructions: [Opcodes.ICONST, Opcodes.SCONST, Opcodes.ICONST, Opcodes.IF_SETONCHATTRANSMIT, Opcodes.RETURN],
        intOperands: [663, 0, widget.uid, 0, 0],
        stringOperands: [null, ""],
    };
    vm.run(bind);
    assert.deepEqual(widget.onChatTransmit, [663]);

    const messagesSeen = [];
    client.runWidgetListener = (target, args, context, scripts, eventType) => {
        assert.equal(target, widget);
        assert.deepEqual(args, [663]);
        assert.equal(eventType, "onChatTransmit");
        messagesSeen.push(client.chatHistory.getLength(0));
        if (messagesSeen.length === 1) client.addGameMessage("Added during the listener");
    };
    client.initWidgetTransmitProcessor();
    for (const message of ["First", "Second"]) {
        const payload = Buffer.concat([Buffer.from([0, 0]), Buffer.from(message), Buffer.from([0])]);
        await client.applyServerPacket({type: "message_game", bytes: payload.toString("base64")});
    }
    const {widgetTransmitProcessor: processor} = client;
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(messagesSeen, []);
    widget.hidden = false;
    manager.onWidgetsLoaded();
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(messagesSeen, [2]);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(messagesSeen, [2, 3]);
});

test("chat history walks across types and evicts only the oldest line in a full type", async () => {
    const {ChatHistoryStore} = await import("../web/rs/cs2/ChatHistory.js");
    const history = new ChatHistoryStore(() => 123);
    const evicted = history.addMessage(0, "Old game message");
    const other = history.addMessage(5, "Other type");
    let newest;
    for (let i = 0; i < 100; i++) newest = history.addMessage(0, String(i));
    assert.equal(history.getLength(0), 100);
    assert.equal(history.getByUid(evicted), undefined);
    assert.equal(history.getLength(5), 1);
    assert.equal(history.getPrevUid(other), -1);
    assert.equal(history.getNextUid(other), other + 1);
    assert.equal(history.getPrevUid(newest), newest - 1);
    assert.equal(history.getFullByTypeAndLine(0, 0).uid, newest);
    assert.equal(history.getFullByTypeAndLine(0, 100), undefined);
});
