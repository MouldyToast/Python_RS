"""Serve the revision 239 RuneLite browser client on loopback."""
import asyncio
import errno
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import logging
from pathlib import Path
import re
import shutil
from threading import Thread
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from config import JavConfig
from game_server import OsrsServer
from net.http_server import HttpServer
from net.world_list import WorldList

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
HOST = "127.0.0.1"
HTTP_PORT = 43600
CONFIG_PORT = 43601
GAME_PORT = 43594
SOCKET_PORT = 8038

STATIC = {
    "/": HERE / "index.html",
    **{f"/{name}": HERE / name for name in (
        "boot.js", "profile.js", "render-bridge.js", "webgl2.js", "ui-diff.wasm", "runtime-worker.js", "game-socket.js",
    )},
    **{f"/{name}": ASSETS / name for name in ("bootstrap.jar", "runelite.jar", "cache.zip")},
}
CONFIG_OPENER = build_opener(ProxyHandler({}))
CONFIG = {
    "/jav_config.ws", "/javconfig.ws", "/worldlist.ws", "/config.json", "/worlds.js",
    "/rl-api/worlds.js", *HttpServer._DATA_FILE_ROUTES,
}
PLUGIN_HUB = "https://repo.runelite.net"
PLUGIN_HUB_MANIFEST_ALIASES = {
    f"/plugins/manifest/1.12.32-SNAPSHOT_{kind}.js": f"/plugins/manifest/1.12.32_{kind}.js"
    for kind in ("full", "lite")
}
PLUGIN_HUB_PATH = re.compile(
    r"/plugins/(?:manifest/1\.12\.32_(?:full|lite)\.js"
    r"|jar/[A-Za-z0-9_-]+_[A-Za-z0-9_-]+\.jar"
    r"|icon/[A-Za-z0-9_-]+_[A-Za-z0-9_-]+\.png)"
)


class PluginHubRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


PLUGIN_HUB_OPENER = build_opener(PluginHubRedirectHandler())


class BrowserHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.partition("?")[0] in ("/", "/boot.js"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        self.remaining = None
        if self.headers.get("Host") != f"{HOST}:{self.server.server_port}":
            self.send_error(400, "Open the advertised loopback URL")
            return None

        path = self.path.partition("?")[0]
        hub_path = PLUGIN_HUB_MANIFEST_ALIASES.get(path, path)
        if PLUGIN_HUB_PATH.fullmatch(hub_path):
            return self.open_plugin_hub(hub_path)
        if path == "/rl-api/pluginhub":
            # Usage counts are optional. The browser keeps account APIs local.
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "2")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return BytesIO(b"{}")

        if path in CONFIG:
            try:
                upstream = CONFIG_OPENER.open(f"http://{HOST}:{CONFIG_PORT}{path}", timeout=5)
            except HTTPError as error:
                self.send_error(error.code)
                return None
            except OSError:
                self.send_error(503, "Python_RS config service unavailable")
                return None
            self.send_response(200)
            for header in ("Content-Type", "Content-Length"):
                if header in upstream.headers:
                    self.send_header(header, upstream.headers[header])
            self.end_headers()
            return upstream

        asset = STATIC.get(path)
        if asset is None:
            self.send_error(404)
            return None
        self.asset = asset
        if asset.suffix not in (".jar", ".zip"):
            return super().send_head()

        try:
            source = asset.open("rb")
        except OSError:
            self.send_error(404)
            return None
        size = source.seek(0, 2)
        start, end = 0, size - 1
        code = 200
        if value := self.headers.get("Range"):
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", value)
            if match:
                start = int(match[1])
                if match[2]:
                    end = min(int(match[2]), end)
            if not match or start > end:
                source.close()
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            code = 206

        source.seek(start)
        self.remaining = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(self.remaining))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        return source

    def open_plugin_hub(self, path):
        # Serve the signed catalog and its assets from the browser's own origin.
        try:
            upstream = PLUGIN_HUB_OPENER.open(PLUGIN_HUB + path, timeout=20)
        except HTTPError as error:
            error.close()
            self.send_error(404 if error.code == 404 else 502, "RuneLite Plugin Hub request failed")
            return None
        except OSError:
            self.send_error(502, "RuneLite Plugin Hub unavailable")
            return None
        self.send_response(200)
        for header in ("Content-Type", "Content-Length"):
            if header in upstream.headers:
                self.send_header(header, upstream.headers[header])
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return upstream

    def translate_path(self, path):
        return str(self.asset)

    def copyfile(self, source, destination):
        if self.remaining is None:
            shutil.copyfileobj(source, destination)
            return
        while self.remaining:
            chunk = source.read(min(self.remaining, 65536))
            if not chunk:
                break
            destination.write(chunk)
            self.remaining -= len(chunk)


async def forward_game(websocket):
    if websocket.request.path != "/game":
        await websocket.close(code=1008)
        return
    try:
        reader, writer = await asyncio.open_connection(HOST, GAME_PORT)
    except OSError:
        logging.exception("Python_RS socket unavailable")
        await websocket.close(code=1013)
        return

    async def from_browser():
        async for data in websocket:
            if not isinstance(data, bytes):
                await websocket.close(code=1003)
                return
            writer.write(data)
            await writer.drain()

    async def from_game():
        while data := await reader.read(65536):
            await websocket.send(data)

    tasks = [asyncio.create_task(forward()) for forward in (from_browser, from_game)]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        for result in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(result, Exception) and not isinstance(result, (ConnectionClosed, OSError)):
                logging.error("Browser bridge failed", exc_info=result)
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


class LocalWorld:
    def __init__(self):
        self.world = WorldList.create_private_server(
            server_host=HOST, world_id=1, target_id=0, world_name="Offline Server",
        )

    def get(self):
        return self.world


def bind_browser_http():
    try:
        return ThreadingHTTPServer((HOST, HTTP_PORT), BrowserHandler)
    except OSError as error:
        if (error.errno not in (errno.EACCES, errno.EPERM, errno.EADDRINUSE)
                and getattr(error, "winerror", None) not in (10013, 10048)):
            raise
        logging.warning("Browser HTTP port %s is unavailable. Selecting a free loopback port.", HTTP_PORT)
        return ThreadingHTTPServer((HOST, 0), BrowserHandler)


async def main():
    if not (ASSETS / "cache" / "main_file_cache.dat2").is_file() or any(
        not path.is_file() for path in STATIC.values()
    ):
        raise SystemExit("Run setup_browser_runelite.py to prepare the browser assets first.")

    with bind_browser_http() as http:
        await serve_browser(http)


async def serve_browser(http):
    origin = f"http://{HOST}:{http.server_port}"
    endpoint = f"{origin}/"
    config = JavConfig.from_file(HERE.parent / "tools" / "jav_config_cached.ws").replace_codebase(endpoint)
    for index, value in {
        2: endpoint, 11: endpoint, 12: "1", 13: "", 17: endpoint + "worldlist.ws",
        20: endpoint, 22: endpoint, 25: "239", 28: endpoint,
    }.items():
        config = config.replace_param(index, value)

    game = OsrsServer(
        cache_dir=ASSETS / "cache", host=HOST, port=GAME_PORT, revision=239,
        rsa_key_path=HERE.parent / "rsprox-py" / "key.pem",
    )
    config_server = HttpServer(config, LocalWorld(), host=HOST, port=CONFIG_PORT)
    try:
        await game.start()
        await config_server.start()
        async with serve(forward_game, HOST, SOCKET_PORT, origins=[origin], compression=None):
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            logging.info("Open %s", origin)
            logging.info("WebGL2 %s?renderer=webgl2", endpoint)
            try:
                await asyncio.Future()
            finally:
                http.shutdown()
                thread.join()
    finally:
        await config_server.stop()
        await game.stop()


def run():
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run()
