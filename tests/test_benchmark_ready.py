"""B2B response hook, packet, deadline, replay and clean setup controls."""

import asyncio
import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from tools import benchmark_capture as capture, benchmark_modes as modes, benchmark_ready as ready
from tools.scene_browser import Page


class ReadinessTests(unittest.TestCase):
    def test_version_is_opt_in_and_cannot_drift(self):
        for mode in ("quick", "compare", "full", "calibration"):
            old, new = {}, {}
            modes.configure(old, modes.recipe(mode))
            modes.configure(new, modes.recipe(mode, ready=True))
            self.assertEqual((old["schema"], new["schema"]), (4, 5))
            self.assertEqual(old["plan"], new["plan"])
            for key in ("windowsSeconds", "focusSeconds", "stableMs", "retries", "budgetSeconds"):
                self.assertEqual(old["request"][key], new["request"][key])
            new["lifecycle"] = "shared-world"
            self.assertIn("tools/benchmark_ready.py", modes.Sequence(new).paths)
            for change in (dict(schema=4), dict(recipe=old["recipe"])):
                with patch.dict(new, change), self.assertRaises(ValueError):
                    modes.Sequence(new)
            new["request"]["readiness"]["travelMs"] = 1
            with self.assertRaises(ValueError):
                modes.Sequence(new)

    def test_response_waits_for_correct_interactive_frames_and_resets_on_loss(self):
        script = """
            import assert from "node:assert/strict";
            const window = globalThis, key0 = "50,50", level = 0, sums = [1], view = {};
            const position = {x:3220,z:3218}, square = {locRevision:1,auditSerial:1};
            const terrain = new Map([[key0,square]]);
            let frameNumber = 0, squareReady = false, menu, time = 0;
            const performance = {now:()=>time}, testWidgetsOverlay = ()=>({menu});
            const renderer = {worldImageMasked:false, followCamFocalXSub:3220.5*128,
                followCamFocalZSub:3218.5*128, locMapRevisions:new Map([[key0,1]]),
                activeLocReloads:new Set(), pendingLocReloadBatches:new Set(), interactionView:{view,rawPlane:0}};
            const mapManager = {gridRevision:1, targetMapKeys:new Set([key0]), visibleMaps:[square],
                isSceneReady:()=>true, getMapForWorldTile:()=>square};
            const R=renderer, M=mapManager;
            window.benchmarkGate = {pos:[3220,3218,0],menu:false,revision:1};
            function draw() {
                ++frameNumber; time += 100;
                DRAW
                return SAMPLE;
            }
            assert.equal(draw(),null);
            squareReady=true;
            assert.equal(draw().first[0],2);
            assert.equal(draw().first[0],2);
            ++frameNumber; // hold
            assert.equal(draw().first[0],5);
            ++M.gridRevision;
            assert.equal(draw().first[0],6);
            for (const [object, key, wrong] of [[R,'worldImageMasked',true],[R,'interactionView',{}],
                [R,'pendingInteractionClick',{}],[position,'z',3428],[square,'locRevision',0],
                [square,'auditSerial',2],[M,'visibleMaps',[]],[R,'followCamFocalXSub',0],
                [R,'activeLocReloads',new Set([1])],[M,'isSceneReady',()=>false]]) {
                const old = object[key];
                object[key]=wrong;
                assert.equal(draw(),null);
                object[key]=old;
                assert.equal(draw().first[0],frameNumber);
            }
            benchmarkGate.menu=true;
            assert.equal(draw(),null);
            menu={};
            assert.equal(draw().first[0],frameNumber);
            menu={};
            assert.equal(draw().first[0],frameNumber);
            R.locMapRevisions.set(key0,2);
            assert.equal(draw(),null);
        """
        body = ready.instrument_draw("const q0=terrain.get(key0);")
        subprocess.run(["node", "--input-type=module"], check=True, text=True,
                       input=script.replace("DRAW", body).replace("SAMPLE", ready.SAMPLE))
        with self.assertRaises(ValueError):
            ready.instrument_draw("missing")

    def test_position_requires_current_socket_login_sequence_and_tile(self):
        record = dict(group="reconnect", logins=[[10, False]], positionTicks=[])
        page = Page(None, record)
        page.session, page.game = "page", "current"
        for socket, tick in (("current", 1), ("old", 2), ("current", 3), ("current", 4)):
            msg = dict(type="tick", tick=tick, position=dict(x=3222, z=3218, level=0))
            page.event(dict(sessionId="page", method="Network.webSocketFrameReceived",
                            params=dict(timestamp=1, requestId=socket,
                                        response=dict(opcode=1, payloadData=json.dumps(msg)))))
        ticks = record["positionTicks"]
        self.assertEqual([p[1] for p in ticks], [1, 3, 4])
        self.assertTrue(ready.fresh(ticks, 1, 1, ready.TILE))
        self.assertFalse(ready.fresh(ticks, 2, 1, ready.TILE))
        self.assertFalse(ready.fresh(ticks[:2], 0, 1, ready.TILE))
        self.assertFalse(ready.fresh(ticks, 1, 2, ready.TILE))
        self.assertFalse(ready.fresh(ticks, 1, 1, ready.VIEW))
        self.assertFalse(ready.fresh(ticks + ticks[-2:], 3, 1, ready.TILE))

    def test_no_replacement_point_fails_before_generic_wait_mismatch(self):
        visit = dict(checks={}, positionTicks=[], observed=dict(events=[]), waits={},
                     menus=[["target", 2732, None], ["replacement", 1187, None]])
        with self.assertRaisesRegex(ValueError, "Missing replacement pick point"):
            ready.verify(visit)

    def test_setup_probes_do_not_outlive_failure(self):
        import game_server
        from api.parsers.dumps_loader import DumpsLoader
        original = DumpsLoader.load, game_server.GameMapLoader.prepare_world
        with capture.setup_timings({"schema": 4}):
            self.assertEqual(original, (DumpsLoader.load, game_server.GameMapLoader.prepare_world))
        with self.assertRaises(KeyboardInterrupt), capture.setup_timings({"schema": 5, "preflightMs": 2}):
            self.assertIsNot(original[0], DumpsLoader.load)
            raise KeyboardInterrupt
        self.assertEqual(original, (DumpsLoader.load, game_server.GameMapLoader.prepare_world))


class GateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.record = dict(waits={}, positionTicks=[], walks=[], logins=[[0, False]], focus=dict(pauses=[]))
        self.page = Page(None, self.record)
        self.page.check_focus = AsyncMock()
        self.player = SimpleNamespace(cur_x=3222, cur_z=3218, cur_level=0)
        self.game = SimpleNamespace(_players={1:self.player})
        self.enterContext(patch.dict(ready.POLICY, pollMs=1))
        self.sample = dict(first=[11, 50], last=[13, 220], at=250, grid=1, serial=1, revision=1)

    async def test_draw_then_delayed_wire_and_server(self):
        count = 0

        async def evaluate(script):
            nonlocal count
            if script != ready.SAMPLE:
                return 10
            count += 1
            self.record["positionTicks"].append([1, count, *ready.TILE])
            if count == 1:
                return None
            if count == 2:
                return dict(self.sample, last=[11, 50])
            if count == 3:
                return dict(self.sample, first=[10, 50])
            if count == 5:
                self.record["walks"].append([150, 3222, 3218])
                self.player.cur_x = 3221
            if count == 6:
                self.player.cur_x = 3222
            return self.sample

        self.page.evaluate = evaluate
        await ready.wait(self.page, self.game, "walk")
        self.assertEqual(count, 6)
        self.assertEqual(self.record["waits"]["walk"]["stop"], 6)

    async def test_missing_signal_and_wrong_destination_do_not_earn_retries(self):
        self.page.evaluate = AsyncMock(return_value=None)
        with patch.dict(ready.POLICY, timeoutSeconds=.02), self.assertRaisesRegex(TimeoutError, "walk"):
            await ready.wait(self.page, self.game, "walk")
        self.assertNotIn("sample", self.record["waits"]["walk"])
        self.record["walks"].append([100, 3221, 3218])
        with self.assertRaisesRegex(ValueError, "destination"):
            await ready.wait(self.page, self.game, "walk")
