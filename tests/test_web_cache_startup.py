import asyncio
import re
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import config
import main
from tools import browser_test_config
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE

from web import __main__ as launcher
from web.cache_transport import CACHE_ID, MAX_DAT2_RANGE_BYTES


class BrowserCacheStartupTests(unittest.IsolatedAsyncioTestCase):
    def test_cache_discovery_requires_dat2_and_honours_explicit_path(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", PYTHON_RS_TEST_CACHE=""):
            root = Path(directory)
            cache = root / "cache"
            cache.mkdir(parents=True)
            fallback = root / "data" / "cache"
            fallback.mkdir(parents=True)
            with patch.multiple(config, CACHE_DIR=cache, DATA_DIR=fallback.parent):
                self.assertEqual(config.default_cache_dir(), cache)
                self.assertIsNone(browser_test_config.find_test_cache())
                (fallback / "main_file_cache.dat2").touch()
                self.assertEqual(browser_test_config.find_test_cache(), fallback)
                (cache / "main_file_cache.dat2").touch()
                self.assertEqual(browser_test_config.find_test_cache(), cache)
                override = root / "explicit"
                with patch.dict("os.environ", PYTHON_RS_TEST_CACHE=str(override)):
                    self.assertEqual(browser_test_config.find_test_cache(), override)

    def test_web_default_and_override_from_another_directory(self):
        from contextlib import chdir
        from web import export_scene

        root = Path(__file__).resolve().parents[1]
        self.assertEqual(config.CACHE_DIR, root / "cache")
        with TemporaryDirectory() as directory, chdir(directory), patch.object(config, "DATA_DIR", Path(directory)):
            for args, expected in (([], root / "cache"), (["--cache", "explicit"], Path("explicit"))):
                with (
                    self.subTest(args=args), patch("sys.argv", ["web", *args]),
                    patch.object(launcher, "run", new_callable=AsyncMock) as run,
                    patch.object(launcher, "setup_logging"),
                ):
                    launcher.main()
                    self.assertEqual(run.await_args.args[0], expected if args else None)
                with (
                    patch("sys.argv", ["export", "--output", "out", *args]),
                    patch.object(export_scene, "export", return_value=0) as export,
                    patch("builtins.print"),
                ):
                    export_scene.main()
                    self.assertEqual(export.call_args.args[0], expected)

    def test_native_default_and_override(self):
        with (
            patch.object(main, "create_directories"), patch.object(main, "setup_logging"),
            patch.object(main, "prepare_cache", return_value=Path("ready")) as prepare,
            patch.object(main, "start_server", new_callable=AsyncMock, return_value=False) as start,
        ):
            for path in (None, "explicit"):
                with self.subTest(path=path), patch("asyncio.set_event_loop"):
                    main.run_server(path)
                    prepare.assert_called_with(path)
                    start.assert_awaited_with("ready", config.CURRENT_REVISION)

    async def test_placeholder_does_not_start_native_services(self):
        with TemporaryDirectory() as directory, patch.object(main, "load_or_generate_rsa_key") as key:
            with self.assertLogs("rsprox.main", "ERROR") as errors:
                self.assertFalse(await main.start_server(directory))
            self.assertIn("main_file_cache.dat2", errors.output[0])
            key.assert_not_called()

    async def test_invalid_cache_never_starts_native_listener(self):
        with (
            patch.object(launcher, "create_directories"),
            patch.object(launcher, "prepare_cache", side_effect=ValueError("wrong cache")),
            patch.object(launcher, "start_server", new_callable=AsyncMock) as start_server,
        ):
            with self.assertRaisesRegex(ValueError, "wrong cache"):
                await launcher.run(Path("cache"), 8080, None)
            start_server.assert_not_awaited()

    async def test_native_server_and_browser_start_after_cache_preparation(self):
        stages = []
        server = SimpleNamespace(
            port=43594, rsa_key=object(), stop=AsyncMock(),
            game=Mock(),
        )

        def prepare(cache):
            stages.append("cache")
            return cache

        async def start(cache):
            stages.append("native")
            return server

        @asynccontextmanager
        async def browser(*args, **kwargs):
            self.assertNotIn("scene_builder", kwargs)
            stages.append("browser")
            yield SimpleNamespace(wait_closed=AsyncMock())

        with (
            patch.object(launcher, "create_directories"),
            patch.object(launcher, "prepare_cache", side_effect=prepare),
            patch.object(launcher, "start_server", side_effect=start),
            patch.object(launcher, "serve_browser", browser),
            patch.object(launcher, "get_modulus_hex", return_value="1234"),
        ):
            await launcher.run(Path("cache"), 8080, None)

        self.assertEqual(stages, ["cache", "native", "browser"])
        server.stop.assert_awaited_once()

    async def test_browser_serves_startup_module_graph(self):
        async with launcher.serve_browser(0, 43594, 1) as endpoint:
            port = endpoint.sockets[0].getsockname()[1]
            await asyncio.to_thread(self.check_startup_modules, f"http://127.0.0.1:{port}")

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    async def test_browser_serves_dat2_sector_ranges(self):
        cache = TEST_CACHE
        async with launcher.serve_browser(0, 43594, 1, cache_dir=cache, cache_only=True) as endpoint:
            port = endpoint.sockets[0].getsockname()[1]
            await asyncio.to_thread(self.check_dat2_sector_ranges, f"http://127.0.0.1:{port}", cache)

    def check_dat2_sector_ranges(self, origin, cache):
        root = f"{origin}/scene/cache/{CACHE_ID}/"
        dat2 = root + "main_file_cache.dat2"
        size = (cache / "main_file_cache.dat2").stat().st_size
        with urlopen(Request(dat2, headers={"Range": "bytes=0-0"}), timeout=5) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(response.headers["Content-Range"], f"bytes 0-0/{size}")
            self.assertEqual(response.headers["Content-Length"], "1")
            self.assertEqual(response.headers["Accept-Ranges"], "bytes")
            etag = response.headers["ETag"]
            self.assertTrue(etag)
            self.assertEqual(len(response.read()), 1)

        for index in (255, 5, 7):
            filename = f"main_file_cache.idx{index}"
            with urlopen(root + filename, timeout=5) as response:
                self.assertEqual(response.status, 200)
                index_bytes = response.read()
                self.assertEqual(index_bytes, (cache / filename).read_bytes())
            if index == 255:
                continue

            # Match the map and model groups consumed by the existing visible-draw check.
            group = {5: 12850, 7: 1610}[index]
            offset = group * 6
            group_size = int.from_bytes(index_bytes[offset:offset + 3], "big")
            sector = int.from_bytes(index_bytes[offset + 3:offset + 6], "big")
            self.assertGreater(group_size, 0)
            self.assertGreater(sector, 0)

            assembled = bytearray()
            for chunk in range((group_size + 511) // 512):
                start = sector * 520
                end = start + 519
                with urlopen(Request(dat2, headers={"Range": f"bytes={start}-{end}"}), timeout=5) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(response.headers["Content-Range"], f"bytes {start}-{end}/{size}")
                    self.assertEqual(response.headers["ETag"], etag)
                    block = response.read()
                self.assertEqual(int.from_bytes(block[:2], "big"), group)
                self.assertEqual(int.from_bytes(block[2:4], "big"), chunk)
                self.assertEqual(block[7], index)
                sector = int.from_bytes(block[4:7], "big")
                assembled.extend(block[8:])
            with urlopen(f"{root}{index}/{group}.dat2", timeout=5) as response:
                self.assertEqual(assembled[:group_size], response.read())

        for byte_range in (None, "bytes=0-0,2-2", f"bytes={size}-{size}", f"bytes=0-{MAX_DAT2_RANGE_BYTES}"):
            headers = {} if byte_range is None else {"Range": byte_range}
            with self.subTest(byte_range=byte_range), self.assertRaises(HTTPError) as failure:
                urlopen(Request(dat2, headers=headers), timeout=5)
            with failure.exception as response:
                self.assertEqual(response.code, 416)
                self.assertEqual(response.headers["Content-Range"], f"bytes */{size}")
        with self.assertRaises(HTTPError) as failure:
            urlopen(root + "main_file_cache.idx999", timeout=5)
        with failure.exception as response:
            self.assertEqual(response.code, 404)

    def check_startup_modules(self, origin):
        pending = [
            f"{origin}/game/OsrsClientApp.js",
            f"{origin}/game/worker/RenderDataWorker.js",
            f"{origin}/game/audio/music/realtime/MusicWorkletProcessor.js",
        ]
        for agent, isolated in (("Chrome/158.0", True), ("Version/17 Safari/605.1", False)):
            with urlopen(Request(origin + "/", headers={"User-Agent": agent}), timeout=5) as response:
                policy = response.headers["Content-Security-Policy"]
                self.assertIn("img-src 'self' blob: data:;", policy)
                self.assertEqual(policy.count("blob:"), 1)
                self.assertIn("object-src 'none';", policy)
                self.assertEqual(response.headers.get("Cross-Origin-Opener-Policy"), "same-origin")
                self.assertEqual(response.headers.get("Cross-Origin-Embedder-Policy") == "require-corp", isolated)
        loaded = set()
        while pending:
            url = pending.pop()
            if url in loaded:
                continue
            with urlopen(url, timeout=5) as response:
                expected = "application/json" if url.endswith(".json") else "text/javascript"
                self.assertEqual(response.headers.get_content_type(), expected, url)
                source = response.read().decode("utf-8")
            loaded.add(url)
            for dependency in re.findall(r'''(?m)^import\s+(?:[^;]+?\s+from\s+)?["'](\.[^"']+)["']''', source):
                pending.append(urljoin(url, dependency))
