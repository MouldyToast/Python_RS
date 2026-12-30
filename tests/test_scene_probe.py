"""Regression controls for the opt-in scene capture, without launching a browser."""

import base64
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tools import scene_browser, scene_hooks, scene_probe


class SceneProbeTests(unittest.TestCase):
    def test_schedule_keeps_pilot_and_unchanged_repeats_separate(self):
        plan = list(scene_probe.schedule("all"))
        self.assertEqual(len(plan), 33)
        self.assertEqual(plan, sum((list(scene_probe.schedule(s)) for s in ("pilot", "series", "extra")), []))
        for target in (2732, 5249):
            orders = [order for _, order, loc in plan[4:28] if loc == target]
            self.assertEqual(orders, ["before"] * 2 + ["before", "after", "after", "before"] * 2
                             + ["before", "after"])
        self.assertEqual(plan[-1], ("extra", "expiry", 5249))

    def test_followup_retains_control_order_and_reopens_loss_account(self):
        followup = list(scene_probe.schedule("followup"))
        self.assertEqual(followup[:6], list(scene_probe.schedule("series"))[:6])
        self.assertEqual(followup[6:], [("picking", "before", 5249), ("picking", "after", 5249),
                                        ("recovery", "loss", 2732), ("return", "empty", 0),
                                        ("items", "surface", 2732)])

    def test_empty_handshake_filter_is_scoped_to_empty_request_lines(self):
        logger = logging.getLogger("websockets.server")
        before = list(logger.filters)
        info = {}
        error = scene_probe.InvalidMessage("did not receive a valid HTTP request")
        error.__cause__ = EOFError("connection closed while reading HTTP request line")
        entry = logging.makeLogRecord(dict(msg="opening handshake failed", exc_info=(type(error), error, None)))
        with self.assertRaises(TimeoutError), scene_probe.count_empty_handshakes(info):
            self.assertTrue(logger.filter(entry))
            error.__cause__.__cause__ = EOFError("stream ends after 1 bytes, before end of line")
            self.assertTrue(logger.filter(entry))
            error.__cause__.__cause__ = EOFError("stream ends after 0 bytes, before end of line")
            self.assertFalse(logger.filter(entry))
            entry.msg = "connection handler failed"
            self.assertTrue(logger.filter(entry))
            raise TimeoutError
        self.assertEqual(info["emptyHandshakes"], 1)
        self.assertEqual(logger.filters, before)

    def test_phase_uses_click_mesh_and_draw_not_pointer_or_requested_frame(self):
        sample = dict(desired=2, pointer=[100, 586, 241, 2, 8], pose=[475, 3, 10, 1], fireDraw=[2, 3, 0, 210],
                      draw=[9, 2, 1, 3, 120],
                      consume=dict(frame=9, serial=2, revision=1, point=[586, 241]),
                      current=True, opened=125, menu=[["Examine", 5249, 3222, 3218]], focus=True)
        self.assertEqual(scene_probe.traced_phase(sample), 3)
        for change in (dict(current=False), dict(focus=False), dict(menu=[]), dict(fireDraw=[1, 3]), dict(draw=[9, 1, 1, 3]),
                       dict(draw=[9, 2, 1, 2]), dict(pose=None), dict(pointer=[100, 584, 263, 2, 8])):
            self.assertIsNone(scene_probe.traced_phase({**sample, **change}))

    def test_recovery_keeps_unsent_job_separate_from_request_terminal(self):
        events = [dict(type="request", id=628, key="50,53"), dict(type="queue", op="map", id=629, parent=628,
                  key="50,53", snapshot={"private": True}), dict(type="terminal", id=628, reason="deferred"),
                  dict(type="send", op="npc", id=630), dict(type="browser", ua="private")]
        self.assertEqual(scene_probe.recovery_jobs(events),
                         [events[0], dict(type="queue", id=629, parent=628, key="50,53"), events[2]])

    def test_packet_whitelist(self):
        record = dict(packets=[], walks=[])
        page = scene_browser.Page(None, record)
        page.session = "test"

        def event(name, socket, **data):
            page.event(dict(sessionId="test", method="Network.webSocket" + name,
                            params=dict(requestId=socket, timestamp=1, **data)))

        def frame(direction, socket, **message):
            event("Frame" + direction, socket, response=dict(opcode=1, payloadData=json.dumps(message)))

        event("Created", "1", url="ws://localhost:8080/game")
        frame("Sent", "1", type="login", password="private")
        frame("Sent", "2", type="walk", x=1, z=1)
        frame("Sent", "1", type="walk", x=3222, z=3218)
        frame("Received", "1", serverPackets=[{}, dict(type="other"), dict(type="loc_del",
              bytes=base64.b64encode(bytes.fromhex("289e")).decode())])
        self.assertEqual(record, dict(packets=[[1000, "loc_del", "289e"]], walks=[[1000, 3222, 3218]]))

        record["group"] = "items"
        frame("Received", "1", groundItems=[dict(uid=4, x=3209, z=3217, count=1, level=1, itemId=1511),
                                            dict(level=0, itemId=1511), dict(level=1, itemId=592)])
        frame("Received", "1", groundItems=[])
        self.assertEqual(record["logSnapshots"], [[1000, [[4, 3209, 3217, 1]]], [1000, []]])

    def test_partial_archive_excludes_private_files(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / "scene"
            visit = folder / "visit"
            visit.mkdir(parents=True)
            for name in ["key.pem", "local.log", "sample-full.json.gz", "visit.json", "sample-compact.json"]:
                (visit / name).write_text("{}", encoding="utf-8")
            with zipfile.ZipFile(scene_probe.archive(folder, {"finished": False})) as output:
                self.assertEqual(set(output.namelist()), {"manifest.json", "visit/visit.json", "visit/sample-compact.json"})
                self.assertFalse(json.loads(output.read("manifest.json"))["finished"])

    def test_bad_delivery_and_incomplete_evidence_flagged(self):
        events = [[0, "setup", 0, 0, 3, False, "3060 Ti"], [1, "deliver", False], [2, "draw", 0, 0, 25, 23]]
        visit = dict(observed=dict(events=events, dpr=1, currentFocus=True, focusLog=[]), case="before",
                     errors=[], packets=[1], walkConfirmed=True)
        page = dict(final=True, counts={})
        data = dict(pages=[page], errors=0)
        self.assertEqual(scene_probe.quality(data, visit)["flags"], [])
        page.update(final=False, lostFrames=1)
        visit.update(case="after", walkConfirmed=False)
        flags = scene_probe.quality(data, visit)["flags"]
        self.assertTrue({"lostFrames", "incomplete report", "wrong delivery order", "walk unconfirmed"} <= set(flags))

    def test_fire_timer_matches_windows_and_unix_scene_responses(self):
        source = Path("web/scene.js").read_text(encoding="utf-8")
        request = SimpleNamespace(path="/scene.js")

        def render(case, newline):
            def serve(_, request):
                body = source.replace("\n", newline).encode()
                return SimpleNamespace(status_code=200, body=body, headers={"Content-Length": str(len(body))})

            hook = scene_hooks.hook(scene_probe.instrument_http(serve), case, 5249, "picking")
            response = hook(None, request)
            self.assertEqual(response.headers["Content-Length"], str(len(response.body)))
            self.assertEqual(response.body.count(b"gl.endQuery(timer.TIME_ELAPSED_EXT)"), 1)
            return response.body

        for case in ("before", "after"):
            with self.subTest(case=case):
                self.assertEqual(render(case, "\r\n"), render(case, "\n"))

    def test_hooks_match_current_sources_and_fail_on_drift(self):
        def serve(_, request):
            body = Path("web", request.path[1:]).read_bytes()
            return SimpleNamespace(status_code=200, body=body, headers={"Content-Length": str(len(body))})

        paths = ["game/OsrsClient.js", "scene.js", "render/render/locs2.js", "render/render/streaming2.js",
                 "render/render/map.js", "render/render/streaming.js", "game/worker/RenderDataWorkerPool.js"]
        for path in paths:
            request = SimpleNamespace(path="/" + path)
            response = scene_hooks.hook(serve, "before", 2732)(None, request)
            self.assertGreater(len(response.body), len(serve(None, request).body))
            self.assertEqual(response.headers["Content-Length"], str(len(response.body)))
        for path, group, marker in [("scene.js", "items", b"logDraws"), ("scene.js", "picking", b"traceClick"),
                                    ("game/scene/SceneRaycaster.js", "picking", b"selectingFire"),
                                    ("render/render/interact/check.js", "picking", b"audit.consume")]:
            request = SimpleNamespace(path="/" + path)
            control = scene_hooks.hook(serve, "before", 2732)(None, request)
            detail = scene_hooks.hook(serve, "after", 5249, group)(None, request)
            self.assertNotIn(marker, control.body)
            self.assertIn(marker, detail.body)
            self.assertEqual(detail.headers["Content-Length"], str(len(detail.body)))
        with self.assertRaises(ValueError):
            scene_hooks.hook(lambda *_: SimpleNamespace(body=b"", status_code=200), "after", 5249, "picking")(None, request)

    def test_missing_edge_is_explicit(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(FileNotFoundError):
                scene_browser.executable()


class SceneBrowserStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_enable_page_before_profile_and_navigation(self):
        calls = []

        async def call(method, **params):
            calls.append(method)
            if method == "SystemInfo.getInfo":
                return {"gpu": {"devices": []}}
            if method == "Target.getTargets":
                return {"targetInfos": [{"type": "page", "url": "about:blank", "targetId": "page1"}]}
            if method == "Target.attachToTarget":
                return {"sessionId": "test"}
            if method == "Runtime.evaluate":
                return {"result": {"value": True}}
            return {}

        page = scene_browser.Page(None, {})
        page.call = call
        await page.login()
        init = calls.index("Page.addScriptToEvaluateOnNewDocument")
        self.assertLess(calls.index("Page.enable"), init)
        self.assertLess(init, calls.index("Page.navigate"))
        self.assertEqual(page.session, "test")

    async def test_late_clicks_cover_all_poses_without_freezing_animation(self):
        from unittest.mock import AsyncMock
        import re

        page = AsyncMock()
        aims = []

        async def evaluate(expression):
            if "aimFor:" in expression:
                aims.append(int(re.search(r"aimFor:(\d+)", expression)[1]))
            if "return trace;" in expression:
                phase = (aims[-1] + 1) % 5
                return dict(aim=[100, aims[-1]], pointer=[120, 586, 241], current=True, focus=True,
                            pose=[475, phase, 10, 1], fireDraw=[2, phase, 0, 210],
                            draw=[9, 2, 1, phase], opened=140, menu=[["Walk here"]],
                            consume=dict(frame=9, serial=2, revision=1, point=[586, 241]))

        page.evaluate.side_effect = evaluate
        record = {}
        with patch("asyncio.sleep", new_callable=AsyncMock):
            await scene_probe.fire_clicks(page, Path("."), record)
        self.assertEqual(page.shot.await_count, 10)
        self.assertEqual(page.escape.await_count, len(aims))
        self.assertEqual(len(aims), 10)
        for start in (0, 5):
            phases = {scene_probe.traced_phase(s) for s in record["fireClicks"][start:start+5]}
            self.assertEqual(phases, set(range(5)))

    async def test_surface_edits_on_subscribed_plane_before_revisiting_logs(self):
        from unittest.mock import AsyncMock

        actions = []
        player = SimpleNamespace(visible_zone_keys=set())
        game = SimpleNamespace(_players={1: player})
        record = dict(case="surface", target=2732, menus=[], checks={}, walks=[])
        page = AsyncMock()
        page.evaluate.return_value = None

        def action(world, visit, name):
            actions.append(name)
            if name in ("upstairs", "return-upstairs"):
                player.visible_zone_keys = {(402, 402, 1)}
            elif name == "view":
                player.visible_zone_keys = {(402, 402, 0)}
            elif name in ("duplicate", "replace", "delete"):
                self.assertIn((402, 402, 0), player.visible_zone_keys)
            return {"pos": [3222, 3218, 0]}

        with patch.object(scene_probe, "action", action), patch("asyncio.sleep", new_callable=AsyncMock):
            await scene_probe.exercise(page, game, Path("."), record)
        self.assertEqual(actions, ["view", "position", "upstairs", "view", "duplicate", "replace", "delete",
                                   "return-upstairs"])
        self.assertIn("upstairs-after", record["checks"])
