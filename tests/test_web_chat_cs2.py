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
