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
            patch.object(launcher.CacheScenes, "prepare_builder", side_effect=ValueError("wrong cache")),
            patch.object(launcher, "start_server", new_callable=AsyncMock) as start_server,
        ):
            with self.assertRaisesRegex(ValueError, "wrong cache"):
                await launcher.run(Path("cache"), 8080, None)
            start_server.assert_not_awaited()

    async def test_native_server_and_browser_start_after_cache_preparation(self):
        stages = []
        builder = object()
        server = SimpleNamespace(
            port=43594, rsa_key=object(), stop=AsyncMock(),
            game=SimpleNamespace(_players={}, account_saving_service=Mock()),
        )

        def prepare(cache):
            stages.append("cache")
            return builder

        async def start(cache):
            stages.append("native")
            return server

        @asynccontextmanager
        async def browser(*args, scene_builder, **kwargs):
            self.assertIs(scene_builder, builder)
            stages.append("browser")
            yield SimpleNamespace(wait_closed=AsyncMock())

        with (
            patch.object(launcher, "create_directories"),
            patch.object(launcher.CacheScenes, "prepare_builder", side_effect=prepare),
            patch.object(launcher, "start_server", side_effect=start),
            patch.object(launcher, "serve_browser", browser),
            patch.object(launcher, "get_modulus_hex", return_value="1234"),
        ):
            await launcher.run(Path("cache"), 8080, None)

        self.assertEqual(stages, ["cache", "native", "browser"])
        server.stop.assert_awaited_once()
