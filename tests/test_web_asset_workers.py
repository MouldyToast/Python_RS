import asyncio
from concurrent.futures import ThreadPoolExecutor
import gzip
from threading import Barrier, get_ident
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from websockets.datastructures import Headers

from net.browser_server import CacheScenes
from web.export_scene import SceneBuilder


class BrowserAssetWorkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_independent_builds_overlap_and_duplicate_requests_share_work(self):
        scenes = CacheScenes.__new__(CacheScenes)
        scenes.build_slots = asyncio.Semaphore(2)
        scenes.inflight = {}
        scenes.executor = ThreadPoolExecutor(max_workers=2)
        self.addAsyncCleanup(scenes.close)

        barrier = Barrier(2, timeout=5)
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        calls = []

        def build(asset):
            loop.call_soon_threadsafe(calls.append, asset)
            loop.call_soon_threadsafe(started.set)
            barrier.wait()
            return asset.encode()

        first = asyncio.create_task(scenes.get(build, "map"))
        await asyncio.wait_for(started.wait(), timeout=5)
        duplicate = asyncio.create_task(scenes.get(build, "map"))
        await asyncio.sleep(0)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first

        results = await asyncio.gather(duplicate, scenes.get(build, "npc"))
        self.assertEqual(results, [b"map", b"npc"])
        self.assertCountEqual(calls, ["map", "npc"])
        self.assertEqual(scenes.inflight, {})

    async def test_identity_response_decompresses_on_worker(self):
        scenes = CacheScenes.__new__(CacheScenes)
        scenes.build_slots = asyncio.Semaphore(1)
        scenes.inflight = {}
        scenes.executor = ThreadPoolExecutor(max_workers=1)
        self.addAsyncCleanup(scenes.close)

        payload = b'{"terrain":[]}'
        encoded = gzip.compress(payload)
        scenes.live_index_data = lambda: encoded
        connection = SimpleNamespace(respond=lambda status, body: SimpleNamespace(
            status=status, body=body, headers=Headers({"Content-Length": str(len(body))}),
        ))
        request = SimpleNamespace(path="/scene/manifest.json?indices", headers=Headers())
        threads = []
        decompress = gzip.decompress

        def record_decompression(data):
            threads.append(get_ident())
            return decompress(data)

        with patch("net.browser_server.gzip.decompress", record_decompression):
            identity = await scenes.respond(connection, request)
            request.headers["Accept-Encoding"] = "gzip"
            compressed = await scenes.respond(connection, request)

        self.assertEqual(identity.status_code, 200)
        self.assertEqual(identity.body, payload)
        self.assertEqual(identity.headers["Content-Length"], str(len(payload)))
        self.assertNotIn("Content-Encoding", identity.headers)
        self.assertEqual(compressed.body, encoded)
        self.assertEqual(compressed.headers["Content-Encoding"], "gzip")
        self.assertEqual(len(threads), 1)
        self.assertNotEqual(threads[0], get_ident())

    async def test_retired_json_asset_requests_do_not_start_builds(self):
        scenes = CacheScenes.__new__(CacheScenes)
        connection = SimpleNamespace(respond=lambda status, body: SimpleNamespace(status_code=status))
        for path in ("/scene/50/50.json", "/scene/renderer-assets.json", "/scene/floor-materials.json",
                     "/scene/loc/instance-types.json", "/scene/loc/24970/10/animations.json",
                     "/scene/npc/2790/model.json", "/scene/npc/2790/animations.json",
                     "/scene/npc/texture/42.json", "/scene/player/default.json", "/scene/player/seq/808.json",
                     "/scene/player/frames/7.json", "/scene/player/skeletal/65538.json"):
            with self.subTest(path=path):
                response = await scenes.respond(connection, SimpleNamespace(path=path, headers=Headers()))
                self.assertEqual(response.status_code, 404)

    def test_scene_builder_workers_share_definitions_and_isolate_caches(self):
        template = SceneBuilder.__new__(SceneBuilder)
        template.loc_defs = {1: b"definition"}
        template._reset_caches()
        first, second = template.fork(), template.fork()

        self.assertIs(first.loc_defs, second.loc_defs)
        for name in ("texture_layers", "loc_types", "meshes", "terrain_underlays", "shadow_corners"):
            with self.subTest(cache=name):
                getattr(first, name)[1] = "first worker"
                self.assertEqual(getattr(second, name), {})
                self.assertEqual(getattr(template, name), {})
