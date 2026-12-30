"""Regression controls for the opt-in scene capture, without launching a browser."""

import base64
import json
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
        with self.assertRaises(ValueError):
            scene_hooks.hook(lambda *_: SimpleNamespace(body=b"", status_code=200), "after", 5249)(None, request)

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
