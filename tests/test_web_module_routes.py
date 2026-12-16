import asyncio
import subprocess
import sys
import unittest
from urllib.request import urlopen

from tools.browser_test_config import requires_websockets
from net.browser_server import ASSETS, WEB_ROOT, serve_browser


class BrowserModuleRoutes(unittest.TestCase):
    def test_protocol_helpers_import_without_browser_transport(self):
        subprocess.run([sys.executable, "-c", """
import asyncio
import sys
sys.modules["websockets"] = None
from web.__main__ import serve_browser
from net.browser_server import browser_player_position, resolve_npc_type

async def check():
    try:
        async with serve_browser(0, 0, 0):
            raise AssertionError("Browser listener started without websockets")
    except ModuleNotFoundError as error:
        if not error.name.startswith("websockets"):
            raise

asyncio.run(check())
"""], cwd=WEB_ROOT.parent, check=True)

    def test_browser_modules_have_javascript_routes(self):
        for module in WEB_ROOT.rglob("*.js"):
            path = module.relative_to(WEB_ROOT).as_posix()
            with self.subTest(path=path):
                self.assertEqual(ASSETS.get("/" + path), (path, "text/javascript; charset=utf-8"))


@requires_websockets
class BrowserModuleHttpRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_camera_import_chain_is_served_with_javascript_mime_type(self):
        # A filesystem import test cannot catch missing allowlist entries.
        async with serve_browser(0, 0, 0) as server:
            port = server.sockets[0].getsockname()[1]

            def fetch_module(path):
                with urlopen(f"http://127.0.0.1:{port}/{path}", timeout=5) as response:
                    return response.status, response.headers.get_content_type(), response.read()

            for path in ("game/OsrsClientApp.js", "render/WebGLOsrsRenderer.js",
                         "scene.js", "render/render/camera2.js",
                         "render/FollowFocal.js", "camera.js"):
                with self.subTest(path=path):
                    status, content_type, body = await asyncio.to_thread(fetch_module, path)
                    self.assertEqual(status, 200)
                    self.assertEqual(content_type, "text/javascript")
                    self.assertEqual(body, (WEB_ROOT / path).read_bytes())
