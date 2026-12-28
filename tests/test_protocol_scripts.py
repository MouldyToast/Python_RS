"""Independent revision 243 vectors from RsProt e780c51 and rsprox ff7f31d0."""
from pathlib import Path
import subprocess
import unittest

from net.script_codecs import ScriptLong, ScriptStrings, run_client_script


class ScriptOutput(unittest.TestCase):
    def test_script_order(self):
        self.assertEqual(run_client_script(42), ((86, -2), bytes.fromhex("00 0000002a")))
        args = (42, "Hi", -2, [0, -1, 64], ["A", ""], ScriptLong(-3))
        expected = bytes.fromhex("73695758cf00 fffffffffffffffd 02410000 0300018001 fffffffe 486900 0000002a")
        self.assertEqual(run_client_script(*args), ((86, -2), expected))

    def test_invalid_script_arguments(self):
        for arg in (["A", 1], [1 << 31], "a\0b", [None]):
            with self.assertRaises((TypeError, ValueError, OverflowError)):
                run_client_script(1, arg)

    def test_browser_script_roundtrip(self):
        _, payload = run_client_script(123, -7, "é", [-(1 << 31), (1 << 31) - 1],
                                       ["abc", ""], ScriptLong(-(1 << 63)), [], ScriptStrings(),
                                       [1] * 128)
        script = """
import assert from "node:assert/strict";
import {decodeServerPacket} from "./web/network/packet/ServerBinaryDecoder.js";
const read = bytes => decodeServerPacket("run_client_script", bytes).payload;
const bytes = Buffer.from(process.argv[1], "hex");
assert.deepEqual(read(bytes), {action:"run_script", scriptId:123,
    args:[-7, "é", [-2147483648, 2147483647], ["abc", ""], -9223372036854775808n, [], [], Array(128).fill(1)]});
assert.throws(() => read(bytes.subarray(0, -1)), RangeError);
assert.throws(() => read(Buffer.from("5700ffffff7f00000000", "hex")), RangeError);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, payload.hex()],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_browser_trigger_ops_flush_before_layout_even_on_error(self):
        script = """
import assert from "node:assert/strict";
import {Cs2Vm} from "./web/rs/cs2/Cs2Vm.js";
import {Script} from "./web/rs/cs2/Script.js";
const calls = [], item = {uid: 149 << 16, childIndex: 3, actions: {2:"Wear", 6:"Drop"}};
const vm = new Cs2Vm({
    widgetManager: {beginBatch() {}, endBatch() { calls.push("layout"); }},
    sendWidgetOp(widget, op) { assert.equal(widget, item); calls.push(op); },
});
vm.activeWidget = item;
const run = (instructions, intOperands) => vm.run(Object.assign(new Script(), {instructions, intOperands}));
// ICONST, CC_TRIGGEROP, ICONST, CC_TRIGGEROP, RETURN.
run([0, 1928, 0, 1928, 21], [7, 0, 3, 0, 0]);
assert.deepEqual(calls, [7, 3, "layout"]);
assert.throws(() => run([0, 1928, 0, 1928, 21], [7, 0, 11, 0, 0]), /Invalid widget operation/);
run([21], [0]);
assert.deepEqual(calls, [7, 3, "layout", 7, "layout", "layout"]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script],
                       cwd=Path(__file__).resolve().parents[1], check=True)
