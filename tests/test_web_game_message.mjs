import test from "node:test";
import assert from "node:assert/strict";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { drawGameMessages, CHATBOX_PANE } from "../web/widgets/gl/chatbox.js";

test("revision 243 MESSAGE_GAME reads smart types, optional names and CP1252", () => {
    const bytes = Uint8Array.of(0x80, 0x81, 1, 65, 0, 0x80, 0);
    assert.deepEqual(decodeServerPacket("message_game", bytes), {
        type: "message_game", payload: {chatType: 129, from: "A", text: "€"},
    });
    assert.throws(() => decodeServerPacket("message_game", bytes.subarray(0, bytes.length - 1)), RangeError);
});

test("ordered server game messages reach session history and redraw the mounted chat area", async () => {
    const client = new OsrsClient();
    let redraws = 0;
    client.onWidgetRender = () => redraws++;
    client.widgetManager = {root: {renderVersion: 0}, clear() {},
        invalidateWidgetRender() { this.root.renderVersion++; }};
    const packet = {type: "message_game", bytes: Buffer.from([0, 0, 65, 0]).toString("base64")};
    await client.applyServerPacket(packet);
    await client.applyServerPacket(packet);
    assert.deepEqual(client.chatHistory.getMessagesOfType(0).map(message => message.text), ["A", "A"]);
    assert.equal(redraws, 2);
    assert.equal(client.clientState.inInstance, false);

    const pane = {x: 0, y: 475};
    const area = {x: 7, y: 6, width: 492, height: 114};
    const line = {fontId: 496, rawX: 3, rawWidth: 3, rawHeight: 14};
    const widgets = new Map([[CHATBOX_PANE, pane], [(162 << 16) | 59, area], [(162 << 16) | 60, line]]);
    const manager = {
        getWidgetByUid: uid => widgets.get(uid),
        getWidgetOffset: widget => widget === pane ? {x: 5, y: 0} : {x: 0, y: 0},
        isEffectivelyHidden: () => false,
    };
    const drawn = [];
    const renderer = {clip() {}, drawQuad: (texture, x, y, w, h, color) => drawn.push({x, y, color})};
    const font = {glyphs: {65: {texture: {}, x: 0, y: 0, frameWidth: 8, frameHeight: 9}},
        advances: {65: 8}, ascent: 9, maxAscent: 9, maxDescent: 2};
    drawGameMessages(renderer, manager, {getFont: () => font}, client.chatHistory,
        {x0: 0, y0: 0, x1: 1000, y1: 640});
    assert.deepEqual(drawn.filter(glyph => glyph.color === 0xffffff),
        [{x: 15, y: 581, color: 0xffffff}, {x: 15, y: 567, color: 0xffffff}]);
    client.resetWidgetSession();
    assert.equal(client.chatHistory.getMessagesOfType(0).length, 0);
});
