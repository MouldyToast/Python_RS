import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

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
