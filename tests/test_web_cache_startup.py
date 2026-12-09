import asyncio
import re
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from web import __main__ as launcher


class BrowserCacheStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_cache_never_starts_native_listener(self):
        with (
            patch.object(launcher, "create_directories"),
            patch.object(launcher, "validate_cache_directory", side_effect=ValueError("wrong cache")),
            patch.object(launcher, "start_server", new_callable=AsyncMock) as start_server,
        ):
            with self.assertRaisesRegex(ValueError, "wrong cache"):
                await launcher.run(Path("cache"), 8080, None)
            start_server.assert_not_awaited()

    async def test_native_server_and_browser_start_after_cache_preparation(self):
        stages = []
        server = SimpleNamespace(
            port=43594, rsa_key=object(), stop=AsyncMock(),
            game=SimpleNamespace(_players={}, account_saving_service=Mock()),
        )

        def prepare(cache):
            stages.append("cache")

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
            patch.object(launcher, "validate_cache_directory", side_effect=prepare),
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

    def check_startup_modules(self, origin):
        pending = [
            f"{origin}/game/OsrsClientApp.js",
            f"{origin}/game/worker/RenderDataWorker.js",
            f"{origin}/game/audio/music/realtime/MusicWorkletProcessor.js",
        ]
        for agent, isolated in (("Chrome/158.0", True), ("Version/17 Safari/605.1", False)):
            with urlopen(Request(origin + "/", headers={"User-Agent": agent}), timeout=5) as response:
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
