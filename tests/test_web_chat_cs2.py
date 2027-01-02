"""Exercise the actual revision-243 chat history selector from cache 2796."""
from base64 import b64encode
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE

from api.cache.cache_store import CacheStore, decompress


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class ChatScriptTests(unittest.TestCase):
    def test_history_selector_from_cache(self):
        cache = CacheStore(TEST_CACHE)
        try:
            scripts = {script_id: b64encode(decompress(cache.read_group(12, script_id))).decode("ascii")
                       for script_id in (553, 663, 925, 2221)}
        finally:
            cache.close()
        script = """
import assert from "node:assert/strict";
import { parseScriptFromBytes } from "./web/rs/cs2/Script.js";
import { Cs2Vm } from "./web/rs/cs2/Cs2Vm.js";
import { Opcodes } from "./web/rs/cs2/Opcodes.js";
import { VarManager } from "./web/rs/config/vartype/VarManager.js";
import { ChatHistoryStore } from "./web/rs/cs2/ChatHistory.js";

const scripts = new Map(Object.entries(JSON.parse(process.argv[1])).map(([id, bytes]) =>
    [Number(id), parseScriptFromBytes(Number(id), Buffer.from(bytes, "base64"))]));
assert(scripts.get(925).instructions.includes(Opcodes.IF_SETONCHATTRANSMIT));
assert(scripts.get(663).instructions.includes(Opcodes.CHAT_GETHISTORYEX_BYUID));
const history = new ChatHistoryStore(() => 123);
const vm = new Cs2Vm({widgetManager: {beginBatch() {}, endBatch() {}}, varManager: new VarManager(), getChatHistory: () => history});
vm.run(scripts.get(553));
assert.equal(vm.popInt(), -1);
history.addMessage(0, "It's a Tree.");
const latest = history.addMessage(5, "Next message in the same cycle");
vm.run(scripts.get(553));
assert.equal(vm.popInt(), latest);
assert.equal(vm.renderSelf, true);
vm.run(scripts.get(2221), [0]);
assert.equal(vm.renderSelf, false);
vm.run(scripts.get(2221), [1]);
assert.equal(vm.renderSelf, true);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(scripts)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_chatbox_init_and_rebuild_from_cache(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = TEST_CACHE
        with cache_server(cache) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async () => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { InputManager } = await import("/game/InputManager.js");
                    const { processWidgetKeyboardInput } = await import("/game/widgets/input/widgetKeyboardInput.js");
                    const { sendChat, sendChatFilter } = await import("/network/serverConnection/outgoing/inventoryChat.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    client.localPlayerName = "Local player";
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    let cycle = 100;
                    client.cs2Vm.context.getClientClock = () => cycle;
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    client.cs2Vm.varManager.setVarbit(4608, 1);
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 96, groupId:162, mode:1});
                    const gameTabOnOp = manager.getWidgetByUid((162 << 16) | 7).onOp;
                    const pmLookup = manager.getWidgetByUid(163 << 16);
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 93, groupId:163, mode:1});
                    const pmUsesLookup = pmLookup === manager.getWidgetByUid(163 << 16);
                    client.stopClientTickLoop();

                    const chatbox = manager.getWidgetByUid(162 << 16);
                    const sent = [];
                    const socket = {readyState: WebSocket.OPEN, send: packet => sent.push(JSON.parse(packet))};
                    client.sendChat = (...args) => sendChat(socket, ...args);
                    client.sendChatFilter = (...args) => sendChatFilter(socket, ...args);
                    const inputManager = new InputManager(document.createElement("canvas"));
                    const input = (key, keyCode) => processWidgetKeyboardInput(client,
                        inputManager.keyDown(new KeyboardEvent("keydown", {key, keyCode, cancelable: true})));
                    client.cs2Vm.varManager.setVarbit(8119, 1);
                    const prepare = client.clientScripts.prepareScripts.bind(client.clientScripts);
                    const keyScripts = new Set([...manager.groups.values()].flatMap(group =>
                        [...group.widgets.values()].map(widget => widget.onKey?.[0]).filter(id => id > 0)));
                    let typingScriptRequests = 0;
                    client.clientScripts.prepareScripts = ids => {
                        if (ids.some(id => keyScripts.has(id))) typingScriptRequests++;
                        return prepare(ids);
                    };
                    // A mounted key handler keeps its dependencies even if
                    // unrelated scripts fill the loader's 1024-entry cache.
                    client.clientScripts.cache.clear();
                    for (const ch of "pattern1z:wave:hello X") await input(ch, ch.toUpperCase().charCodeAt(0));
                    await input("Backspace", 8);
                    const keyScriptRequests = typingScriptRequests;
                    const draft = client.cs2Vm.varManager.getVarcString(335);
                    await input("Enter", 13);
                    for (const command of ['::msg "a command"', "::bank"]) {
                        for (const ch of command) await input(ch, ch.toUpperCase().charCodeAt(0));
                        await input("Enter", 13);
                    }
                    await client.applyServerPacket({type:"player_public_chat",
                        messages:[{name:"Other player", text:"hello <img=1>"}]});

                    const area = manager.getWidgetByUid((162 << 16) | 59);
                    const findText = phrase => area.children.find(widget => !widget.hidden && widget.text?.includes(phrase));
                    cycle++;
                    await client.applyServerPacket({type:"message_game", bytes:btoa("\\0\\0It's a Tree.\\0")});
                    client.addGameMessage("A public message", 2, "Other player");
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    cycle++;
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    await client.processScriptEvents();
                    const chat = {
                        gameTabOnOp, keyScriptRequests,
                        pmUsesLookup,
                        chatTransmit: chatbox.onChatTransmit,
                        friendTransmit: chatbox.onFriendTransmit,
                        clanTransmit: !!chatbox.onClanTransmit,
                        examineFont: findText("It's a Tree.")?.fontId,
                        publicLine: !!findText("A public message"),
                        normalizedLine: !!findText("Hello <lt>img=1<gt>"),
                        draft,
                        draftAfterSend: client.cs2Vm.varManager.getVarcString(335),
                        sent,
                        pmMounted: manager.interfaceParents.get((161 << 16) | 93)?.group,
                    };
                    // Public button onOp runs 175 -> 184 -> CHAT_SETFILTER.
                    for (const op of [5, 6, 4, 2, 3]) await client.runClientScript(175, [op, 2]);
                    await client.runClientScript(3983, []);
                    const effectsOff = client.cs2Vm.varManager.getVarp(171);
                    await client.runClientScript(3983, []);
                    return {...chat, effects: [effectsOff, client.cs2Vm.varManager.getVarp(171)]};
                }""")
                self.assertEqual(result, {
                    "gameTabOnOp": [175, -2147483644, 1], "pmUsesLookup": True, "keyScriptRequests": 0,
                    "chatTransmit": [663], "friendTransmit": [663], "clanTransmit": True,
                    "examineFont": 495, "publicLine": True, "pmMounted": 163,
                    "normalizedLine": True, "draft": "pattern1z:wave:hello ", "draftAfterSend": "",
                    "sent": [
                        {"type": "chat", "payload": {"text": "hello", "colorId": 14, "effectId": 1,
                                                     "pattern": [1, 35], "messageType": "public", "chatType": 0}},
                        *({"type": "chat", "payload": {"text": text, "colorId": 0, "effectId": 0,
                                                      "messageType": "public", "chatType": 0}}
                          for text in ('::msg "a command"', "::bank")),
                        *({"type": "chat_filter", "publicMode": mode, "privateMode": 0, "tradeMode": 0}
                          for mode in (2, 3, 1, 4, 0)),
                    ],
                    "effects": [1, 0],
                })
            finally:
                browser.close()

    def test_keyboard_owners_and_chat_draft_from_cache(self):
        from playwright.sync_api import sync_playwright
        from net import interface_codecs, interface_output
        from net.script_codecs import run_client_script
        from tools.profile_terrain_draw import cache_server

        # Replay the revision-243 build packet shape for Big dead tree.
        packets = [
            ("if_open_sub", interface_codecs.open_sub(458, 161, 16, 0)),
            ("run_client_script", run_client_script(1404, 1, 5880, 5, "1 x Bagged dead tree|", 1)[1]),
            ("run_client_script", run_client_script(1406, 1, 0)[1]),
            ("if_set_events_v2", interface_codecs.set_events(458, 2, 1, 1, 1)),
            ("run_client_script", run_client_script(2158)[1]),
            ("if_close_sub", interface_output.close_sub(161, 16)[1]),
        ]
        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                                                 args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async packets => {
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const {processWidgetKeyboardInput} = await import("/game/widgets/input/widgetKeyboardInput.js");
                    const client = new OsrsClient();
                    client.localPlayerName = "Builder";
                    await client.initCache(await (await fetch("/scene/manifest.json")).json(),
                        {initCache() {}, queueLoad() {}});
                    client.startClientTickLoop = () => {};
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    const vars = client.cs2Vm.varManager;
                    vars.setVarbit(4608, 1);
                    vars.setVarbit(8119, 1);
                    const main = (161 << 16) | 16, floater = (161 << 16) | 18;
                    const open = (groupId, targetUid = main, mode = 0) =>
                        client.handleWidgetPayload({action:"open_sub", groupId, targetUid, mode});
                    await open(162, (161 << 16) | 96, 1);
                    const chat = manager.getWidgetByUid(162 << 16);
                    const type = char => processWidgetKeyboardInput(client, [{keyTyped:-1, keyPressed:char.charCodeAt(0)}]);
                    const state = () => [vars.getVarcInt(11), chat.onKey?.[0] ?? null, vars.getVarcString(335)];
                    const results = {};
                    const send = i => client.applyServerPacket(packets[i]);
                    const build = async () => { for (let i = 0; i < 4; i++) await send(i); };
                    const picks = [];
                    client.sendResumePauseButton = (...args) => picks.push(args);
                    await type("z");
                    await build();
                    await type("1");
                    results.menu = [state(), picks];
                    await send(4);
                    await send(5);
                    await type("a");
                    results.pick = state();
                    await build();
                    await client.runClientScript(29, []);  // Local IF_CLOSE, before the server echo.
                    await type("b");
                    results.local = state();
                    await send(4);
                    await send(5);
                    results.echo = state();
                    await build();
                    await open(212);
                    await type("c");
                    results.replace = state();
                    await send(5);
                    await open(17);
                    results.nexus = state();
                    await manager.closeSubInterface(main);
                    await type("d");
                    results.nexusClosed = state();
                    await build();
                    await open(134, floater);
                    vars.setVarbit(16074, 1);
                    await client.runClientScript(2157, []);
                    await manager.closeSubInterface(main);
                    await send(4);
                    await type("e");
                    results.search = state();
                    vars.setVarbit(16074, 0);
                    await manager.closeSubInterface(floater);
                    await type("f");
                    results.searchClosed = state();
                    await build();
                    await client.runClientScript(108, ["How many?"]);
                    await manager.closeSubInterface(main);
                    await send(4);
                    await type("2");
                    results.prompt = [state(), vars.getVarcInt(5), vars.getVarcString(359)];
                    await client.handleWidgetPayload({action:"trigger_ondialogabort"});
                    await type("g");
                    results.promptClosed = state();
                    results.restored = [];
                    for (const [id, script, args] of [
                        [590, 1685, [3, "Jewellery Box", 15]], [187, 217, ["Choose", "One|Two", 1]],
                        [947, 9142, [1, -1, 0, 0, "Choose", "One|Two"]], [934, 8621, []],
                        [952], [953], [608], [879], [72], [888], [156], [558],
                    ]) {
                        if (id === 952 || id === 953) vars.setVarbit(20259, Number(id === 952));
                        await open(id);
                        if (script) await client.runClientScript(script, args);
                        const stopped = vars.getVarcInt(11) === 1 && !chat.onKey;
                        await manager.closeSubInterface(main);
                        if (stopped && vars.getVarcInt(11) === 0 && chat.onKey?.[0] === 73) results.restored.push(id);
                    }
                    results.searches = [];
                    for (const [id, child] of [[134, 11], [621, 78], [716, 2], [657, 45]]) {
                        vars.setVarbit(16073, 0);
                        vars.setVarbit(16074, 0);
                        await open(id, floater);
                        const field = manager.getWidgetByUid((id << 16) | child);
                        // The non-league fixture has no task list. Bind its cache
                        // search operation with the same components as proc 3204.
                        if (id === 657) {
                            const resize = manager.getWidgetByUid(id << 16).onResize;
                            await client.executeScriptListener(field, [2441, ...resize.slice(2, -1), 0xffffff, 0]);
                        }
                        await client.executeScriptListener(field, field.onOp, {opIndex:1}, undefined, "onOp");
                        const stopped = vars.getVarcInt(11) === 1 && !chat.onKey;
                        await manager.closeSubInterface(floater);
                        if (stopped && vars.getVarcInt(11) === 0 && chat.onKey?.[0] === 73) results.searches.push(id);
                    }
                    results.errors = [...client.widgetListenerErrors];
                    return results;
                }""", [dict(type=name, bytes=b64encode(data).decode()) for name, data in packets])
                self.maxDiff = None
                self.assertEqual(result, {
                    "menu": [[1, None, "z"], [[458 << 16 | 2, 1]]],
                    "pick": [0, 73, "za"], "local": [0, 73, "zab"], "echo": [0, 73, "zab"],
                    "replace": [0, 73, "zabc"], "nexus": [1, None, "zabc"],
                    "nexusClosed": [0, 73, "zabcd"], "search": [1, None, "zabcd"],
                    "searchClosed": [0, 73, "zabcdf"], "prompt": [[0, None, "zabcdf"], 7, "2"],
                    "promptClosed": [0, 73, "zabcdfg"], "errors": [],
                    "searches": [134, 621, 716, 657],
                    "restored": [590, 187, 947, 934, 952, 953, 608, 879, 72, 888, 156, 558],
                })
            finally:
                browser.close()

    def test_incoming_messages_rebuild_without_full_layout(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate(r"""async () => {
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    client.cs2Vm.varManager.setVarbit(4608, 1);
                    for (const [slot, groupId] of [[96, 162], [93, 163]]) {
                        await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | slot, groupId, mode:1});
                    }
                    client.stopClientTickLoop();
                    await client.widgetPacketQueue;
                    let cycle = 100, passes = 0;
                    client.cs2Vm.context.getClientClock = () => cycle;
                    const layout = manager.layoutRoot.bind(manager);
                    manager.layoutRoot = () => { passes++; layout(); };
                    const area = manager.getWidgetByUid((162 << 16) | 59);
                    const lines = ["You pick the man's pocket.", "You pick the man's pocket.",
                        "You get some logs.", "It's a tree.", "You eat the shrimp."];
                    const packet = text => ({type:"message_game", bytes:btoa("\0\0" + text + "\0")});
                    const rows = [];
                    for (let count = 1; count <= 125; count++, cycle++) {
                        const text = lines[cycle % lines.length] + " " + count;
                        const start = performance.now();
                        await client.applyServerPacket(packet(text));
                        client.widgetTransmitProcessor.processWidgetTransmits();
                        await client.processScriptEvents();
                        manager.validateAllLayouts();
                        manager.flushChildRebuilds();
                        const ms = performance.now() - start;
                        const visible = area.children.some(w => !w.hidden && w.text?.includes(text) && w.width > 0);
                        if (!visible || passes || [5, 10, 25, 50, 75, 100, 125].includes(count)) {
                            rows.push({count, passes, ms, visible, length:client.chatHistory.getLength(0)});
                        }
                    }
                    // Keep the full game channel and grow cross-channel history past 100.
                    for (let i = 1; i <= 25; i++, cycle++) {
                        const start = performance.now();
                        client.addGameMessage("Public line " + i, 2, "Other player");
                        client.widgetTransmitProcessor.processWidgetTransmits();
                        await client.processScriptEvents();
                        manager.validateAllLayouts();
                        manager.flushChildRebuilds();
                        const ms = performance.now() - start;
                        if (i === 25) rows.push({count:125, passes, ms,
                            visible:area.children.some(w => !w.hidden && w.text?.includes("Public line 25") && w.width > 0),
                            length:client.chatHistory.getLength(0), publicLength:client.chatHistory.getLength(2)});
                    }
                    const burst = ["You pick the man's pocket.", "You pick the man's pocket.",
                        "You get some logs.", "It's a tree.", "You eat the shrimp.",
                        "You defeat the goblin.", "You receive some coins."];
                    const run = client.cs2Vm.runScriptEvent.bind(client.cs2Vm);
                    let rebuilds = 0;
                    client.cs2Vm.runScriptEvent = (event, ...args) => {
                        if (event.args[0] === 663) rebuilds++;
                        return run(event, ...args);
                    };
                    for (const text of burst) await client.applyServerPacket(packet(text));
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    manager.validateAllLayouts();
                    manager.flushChildRebuilds();
                    const rendered = area.children.filter(w => !w.hidden && w.width > 0 && burst.includes(w.text))
                        .sort((a, b) => a.y - b.y).map(w => w.text);
                    return {rows, rebuilds, burst, rendered, passes, bottom:area.scrollY + area.height === area.scrollHeight};
                }""")
                self.assertEqual(result["rebuilds"], 1)
                self.assertEqual(result["rendered"], result["burst"])
                self.assertEqual(result["passes"], 0)
                self.assertTrue(result["bottom"])
                rows = result["rows"]
                for row in rows:
                    self.assertEqual(row["passes"], 0, row)
                    self.assertTrue(row["visible"], row)
                    self.assertEqual(row["length"], min(row["count"], 100))
                self.assertEqual([row["count"] for row in rows], [5, 10, 25, 50, 75, 100, 125, 125])
                self.assertEqual(rows[-1]["publicLength"], 25)
                print("Chat transmit and layout (ms)", rows)
            finally:
                browser.close()

    def test_chatbox_scrollbar_pointer_input_from_cache(self):
        from PIL import Image
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = TEST_CACHE
        with cache_server(cache) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page(viewport={"width": 1000, "height": 640})
                url = f"http://127.0.0.1:{port}/"
                page.route(url, lambda route: route.fulfill(content_type="text/html", body="""
                    <link rel="stylesheet" href="/game/GameContainer.css">
                    <style>body { margin: 0; background: #200020; }</style>
                    <div class="game-viewport">
                        <div class="game-canvas-stage" id="stage" style="width:1000px;height:640px">
                            <canvas id="world" width="1000" height="640"></canvas>
                        </div>
                        <canvas id="title" width="20" height="20" style="position:absolute;top:0;right:0"></canvas>
                    </div>
                """))
                page.goto(url)
                points = page.evaluate("""async () => {
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const {InputManager} = await import("/game/InputManager.js");
                    const {WidgetInputController} = await import("/game/widgets/WidgetInputController.js");
                    const {createWidgetsOverlay} = await import("/widgets/gl/widgetsOverlayFactory.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    await client.runClientScript(626, []);
                    manager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    client.cs2Vm.varManager.setVarbit(4608, 1);
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 96, groupId:162, mode:1});
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 93, groupId:163, mode:1});
                    client.stopClientTickLoop();
                    let cycle = 100;
                    client.cs2Vm.context.getClientClock = () => cycle;
                    for (let i = 0; i < 30; i++) client.addGameMessage("Scroll test line " + i);
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    cycle++;
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    await client.processScriptEvents();

                    const world = document.querySelector("#world");
                    const overlay = createWidgetsOverlay(document.querySelector("#stage"), client, manifest);
                    new WidgetInputController(client, overlay, () => undefined,
                        new InputManager(world, client, () => undefined, () => false));
                    client.onWidgetRender = overlay.scheduleDraw;
                    overlay.setVisible(true);
                    overlay.draw();
                    const area = manager.getWidgetByUid((162 << 16) | 59);
                    const bar = manager.getWidgetByUid((162 << 16) | 560);
                    const point = widget => {
                        const rect = overlay.hitRects.find(hit => hit.widget === widget);
                        return [(rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2];
                    };
                    window.scrollState = () => ({y: area.scrollY, thumb: bar.children[1].y});
                    window.visibleChatLine = text => {
                        const rect = overlay.hitRects.find(r => r.widget.parentUid === area.uid &&
                            r.widget.text?.includes(text));
                        if (!rect || !overlay.textures.fonts.get(495)) return null;
                        return {x: rect.x0, y: rect.y0, width: Math.min(200, rect.x1 - rect.x0), height: rect.y1 - rect.y0};
                    };
                    window.thumbPoint = () => point(bar.children[1]);
                    // The world wheel now reaches the viewport script through the
                    // widget queue. No second zoom may reach the scene canvas.
                    await client.runClientScript(2234, [512, 512]);
                    window.worldWheel = 0;
                    window.canvasWheel = 0;
                    window.followHeight = () => client.cameraViewport.followHeight;
                    world.addEventListener("wheel", () => window.canvasWheel++);
                    const previous = client.cs2Vm.context.onScriptPre;
                    client.cs2Vm.context.onScriptPre = (id, ...args) => {
                        if (id === 39) window.worldWheel++;
                        previous(id, ...args);
                    };
                    window.contextClicks = [];
                    document.addEventListener("contextmenu", event => contextClicks.push({
                        prevented: event.defaultPrevented,
                        surface: event.target === overlay.canvas ? "widget" : event.target.id,
                    }));
                    return {area: point(area), up: point(bar.children[4]), initial: scrollState(),
                        input: point(manager.getWidgetByUid((162 << 16) | 58))};
                }""")
                page.mouse.click(*points["input"], button="right")
                page.mouse.click(750, 250, button="right")
                page.mouse.click(990, 10, button="right")
                self.assertEqual(page.evaluate("contextClicks"), [
                    {"prevented": True, "surface": "widget"},
                    {"prevented": True, "surface": "world"},
                    {"prevented": True, "surface": "title"},
                ])

                def assert_drawn_line(message):
                    clip = page.wait_for_function("message => visibleChatLine(message)", arg=message).json_value()
                    self.assertTrue(page.evaluate("({x, y}) => document.elementFromPoint(x + 28, y + 6)?.id === 'world'", clip))
                    pixels = Image.open(BytesIO(page.screenshot(clip=clip))).convert("RGB")
                    self.assertTrue(any(color == (255, 255, 255) for _, color in pixels.getcolors(10_000)))

                assert_drawn_line("Scroll test line 29")
                self.assertIsNone(page.evaluate("visibleChatLine('Scroll test line 0')"))
                page.mouse.move(*points["area"])
                page.mouse.wheel(0, -200)
                page.wait_for_function("initial => scrollState().y === initial.y - 45 && scrollState().thumb < initial.thumb",
                                       arg=points["initial"])
                self.assertEqual(page.evaluate("worldWheel"), 0)
                scrolled = page.evaluate("scrollState().y")
                x, y = points["area"]
                page.dispatch_event("#world", "wheel", {
                    "clientX": x, "clientY": y, "deltaMode": 1, "deltaY": -6,
                    "bubbles": True, "cancelable": True,
                })
                page.wait_for_function("scrolled => scrollState().y === scrolled - 90", arg=scrolled)
                self.assertEqual(page.evaluate("worldWheel"), 0)
                scrolled = page.evaluate("scrollState().y")
                page.mouse.move(*points["up"])
                page.mouse.down()
                page.wait_for_function("scrolled => scrollState().y <= scrolled - 12", arg=scrolled)
                page.mouse.up()

                page.mouse.click(points["up"][0], points["up"][1] + 13)
                page.wait_for_function("scrollState().y === 0 && scrollState().thumb === 16")
                assert_drawn_line("Scroll test line 0")
                thumb_x, thumb_y = page.evaluate("thumbPoint()")
                page.mouse.move(thumb_x, thumb_y)
                page.mouse.down()
                page.mouse.move(thumb_x, thumb_y + 24, steps=5)
                page.wait_for_function("scrollState().y > 0")
                page.mouse.up()
                page.wait_for_function("scrollState().thumb > 16")

                self.assertEqual(page.evaluate("[worldWheel, canvasWheel, followHeight()]"), [0, 0, 75])
                page.mouse.move(600, 250)
                page.mouse.wheel(0, 100)
                page.wait_for_function("worldWheel === 1")
                self.assertEqual(page.evaluate("[worldWheel, canvasWheel, followHeight()]"), [1, 0, 72])
            finally:
                browser.close()
