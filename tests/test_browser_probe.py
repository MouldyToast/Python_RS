import asyncio
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from browser_probe import BrowserProbe, match
from net.browser_server import serve_browser
from tools.browser_report import Page, Samples, Worker


class ReportTests(unittest.TestCase):
    def test_rank_thresholds_and_rollover(self):
        samples = Samples(3)
        for value in (200, 16.67, 50, 100):
            samples.add(value)
        summary = samples.summary()
        self.assertEqual(summary["above"], {"16.67": 3, "33.33": 3, "50": 2, "100": 1})
        self.assertEqual((summary["count"], summary["window"], summary["p50"], summary["max"]),
                         (4, 3, 50, 200))

    def test_clock_uncertainty_and_overlapping_intervals(self):
        worker = Worker()
        worker.record(0, 11, 15, 6)
        worker.record(0, 13, 18, 10)
        worker.record(0, 10, 20, 10)
        data = worker.summary(20)
        self.assertEqual(data["effortMs"], 19)
        self.assertEqual(data["busyMs"], 10)
        self.assertEqual(data["occupancy"], 0.5)
        self.assertEqual(data["clock"], {"offsetMs": 10, "uncertaintyMs": 0})

    def test_evicted_return_and_cancelled_attempt(self):
        page = Page()
        key = "50,50"
        def event(t, kind, **fields):
            page.add(dict(type=kind, t=t, **fields))
        event(0, "evict", key=key)
        event(1, "grid", key=key, id=1, resident=[], required=[key], carried=[])
        event(2, "request", id=2, key=key, transition=1, priority="player")
        event(3, "queue", id=3, op="square", depth=0, parent=2)
        event(4, "queueEnd", id=3, reason="aborted")
        event(5, "queue", id=4, op="terrain", depth=1, parent=2)
        event(7, "send", id=4, op="terrain", parent=2, epoch=1007)
        event(11, "reply", id=4, op="terrain", parent=2, epoch=1011, received=1008,
              sent=1010, worker=0, counts={"mesh.accepted": 1})
        event(12, "install", parent=2)
        event(13, "terminal", id=2, reason="ready")
        event(14, "publish", id=1, missing=[])
        self.assertNotIn("viewDraw", page.samples)
        event(18, "viewDraw", id=1, yaw=1, pitch=0, zoom=2, residentBytes=400)
        result = page.summary()
        self.assertEqual(result["openJobs"], 0)
        self.assertEqual(result["counts"]["evictedReturn"], 1)
        self.assertEqual(result["transitions"][0]["lastRequired"]["path"], "restored")
        self.assertEqual(result["ms"]["viewDraw"]["p50"], 17)
        self.assertEqual(result["ms"]["queue.player.terrain"]["max"], 2)

    def test_pair_only_one_matching_control_and_preserve_it(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        page = Page()
        page.add(dict(type="grid", id=1, t=1, tile=[50, 50], required=[], resident=[]))
        page.add(dict(type="viewDraw", id=1, t=2, zoom=20, yaw=0, pitch=200, residentBytes=0))
        page.final = True
        data = dict(schema=1, environment={"commit": "test"}, errors=0, pages=[page.summary()])
        first = folder / "browser-scene-1.json"
        content = json.dumps(data)
        first.write_text(content, encoding="utf-8")
        self.assertEqual(match(data, folder)["file"], first.name)
        data["environment"]["commit"] = "other"
        self.assertEqual(match(data, folder)["status"], "no exact match")
        data["environment"]["commit"] = "test"
        (folder / "browser-scene-2.json").write_text(content, encoding="utf-8")
        self.assertEqual(match(data, folder)["status"], "ambiguous")
        self.assertEqual(first.read_text(encoding="utf-8"), content)

    def test_incomplete_capture_is_not_a_control(self):
        data = dict(environment={"commit": "abc"}, errors=0, pages=[Page().summary()])
        self.assertEqual(match(data, None)["status"], "insufficient evidence")


class ProbeTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_origin_check_and_final_drain(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        probe = BrowserProbe()
        origin = f"http://127.0.0.1:{port}"
        url = f"ws://127.0.0.1:{port}{probe.path}"
        module = probe.path + "/probe.mjs"

        def fetch(path):
            with urlopen(origin + path, timeout=3) as response:
                return response.read()

        async with serve_browser(port, 0, 0):
            with self.assertRaises(HTTPError) as error:
                await asyncio.to_thread(fetch, module)
            self.assertEqual(error.exception.code, 404)
            plain = await asyncio.to_thread(fetch, "/game/OsrsClientApp.js")
            self.assertNotIn(probe.path.encode(), plain)
        folder = Path(self.enterContext(TemporaryDirectory()))
        probe.start()
        try:
            async with serve_browser(port, 0, 0, probe=probe):
                body = await asyncio.to_thread(fetch, "/game/OsrsClientApp.js")
                self.assertTrue(body.endswith(plain))
                self.assertIn(module.encode(), body)
                self.assertEqual((await asyncio.to_thread(fetch, module)).decode(), probe.script)
                for bad in (None, "http://elsewhere.invalid", f"http://localhost:{port}"):
                    with self.assertRaises(InvalidStatus):
                        async with connect(url, origin=bad):
                            self.fail("Unexpected cross-origin connection")
                async with connect(url, origin=origin) as ws:
                    await ws.send("invalid")
                    drain = asyncio.create_task(probe.drain())
                    self.assertEqual(await ws.recv(), "flush")
                    await ws.send('{"seq":1,"dropped":0,"final":true,"batch":[{"type":"grid","t":1,"id":2,"resident":[]}]}')
                    await drain
        finally:
            path = probe.finish(folder)
        report = json.loads(path.read_text())
        self.assertEqual(report["errors"], 1)
        self.assertTrue(report["pages"][0]["final"])
        self.assertEqual(report["pages"][0]["transitions"][0]["status"], "unfinished")
        self.assertEqual(len(list(folder.iterdir())), 2)
        self.assertTrue(path.name.endswith("-compact.json"))
