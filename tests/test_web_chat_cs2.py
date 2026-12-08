"""Exercise the actual revision-243 chat history selector from cache 2777."""
from base64 import b64encode
import json
import os
from pathlib import Path
import subprocess
import unittest

from api.cache.cache_store import CacheStore, decompress


@unittest.skipUnless(os.environ.get("PYTHON_RS_CACHE_2777"), "Set PYTHON_RS_CACHE_2777")
class ChatScriptTests(unittest.TestCase):
    def test_history_selector_from_cache(self):
        cache = CacheStore(Path(os.environ["PYTHON_RS_CACHE_2777"]))
        try:
            scripts = {script_id: b64encode(decompress(cache.read_group(12, script_id))).decode("ascii")
                       for script_id in (553, 663, 925)}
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
const vm = new Cs2Vm({widgetManager: {ensureLayout() {}}, varManager: new VarManager(), getChatHistory: () => history});
vm.run(scripts.get(553));
assert.equal(vm.popInt(), -1);
history.addMessage(0, "It's a Tree.");
const latest = history.addMessage(5, "Next message in the same cycle");
vm.run(scripts.get(553));
assert.equal(vm.popInt(), latest);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(scripts)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_chatbox_init_and_rebuild_from_cache(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = Path(os.environ["PYTHON_RS_CACHE_2777"])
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
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 93, groupId:163, mode:1});
                    client.stopClientTickLoop();

                    const chatbox = manager.getWidgetByUid(162 << 16);
                    const area = manager.getWidgetByUid((162 << 16) | 59);
                    const findText = phrase => area.children.find(widget => !widget.hidden && widget.text?.includes(phrase));
                    cycle++;
                    await client.applyServerPacket({type:"message_game", bytes:btoa("\\0\\0It's a Tree.\\0")});
                    client.addGameMessage("A public message", 2, "Other player");
                    await client.widgetTransmitProcessor.processWidgetTransmits();
                    cycle++;
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    return {
                        chatTransmit: chatbox.onChatTransmit,
                        friendTransmit: chatbox.onFriendTransmit,
                        clanTransmit: !!chatbox.onClanTransmit,
                        examineFont: findText("It's a Tree.")?.fontId,
                        publicLine: !!findText("A public message"),
                        pmMounted: manager.interfaceParents.get((161 << 16) | 93)?.group,
                    };
                }""")
                self.assertEqual(result, {
                    "chatTransmit": [663], "friendTransmit": [663], "clanTransmit": True,
                    "examineFont": 495, "publicLine": True, "pmMounted": 163,
                })
            finally:
                browser.close()
