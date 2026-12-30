"""Run one B1 visit inside a fresh runtime export. Invoked by tools.benchmark."""

import asyncio
import gc
from hashlib import sha256
import os
from pathlib import Path
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

import websockets

import config
from browser_probe import BrowserProbe
from net import browser_server
from tools import scene_probe


class CaptureProbe(BrowserProbe):
    """Check the runtime response before the diagnostic hooks and record what was served."""

    def __init__(self, revision):
        super().__init__("healthy-edit-v1")
        self.environment.update(commit=revision, startupGC=gc.get_threshold(),
                                websockets=websockets.__version__)
        self.sources = {}
        self.original = browser_server.handle_http

    def raw(self, connection, request, *args):
        response = self.original(connection, request, *args)
        path = urlsplit(request.path).path
        if path.endswith(".js") and response is not None and response.status_code == 200:
            source = browser_server.WEB_ROOT / browser_server.ASSETS[path][0]
            if response.body != source.read_bytes():
                raise ValueError(f"Unexpected runtime response for {path}")
            self.sources[path] = {"source": sha256(response.body).hexdigest()}
        return response

    def instrument(self, path, response):
        super().instrument(path, response)
        if path in self.sources and response.status_code == 200:
            # The collector URL is per-process. Keep it out of the reproducibility key.
            body = response.body.replace(self.path.encode(), b"/browser-probe/RUN")
            self.sources[path]["served"] = sha256(body).hexdigest()


async def monitor(stop, task):
    while not stop.exists():
        await asyncio.sleep(.2)
    task.cancel()


async def capture(out, revision, case):
    root = Path.cwd()
    if (not root.name.startswith("b1-") or (root / ".git").exists()
            or config.PROJECT_ROOT != root or browser_server.WEB_ROOT != root / "web"):
        raise ValueError("Incorrect runtime root")
    probe = CaptureProbe(revision)
    info = dict(plan=[("reconnect", case, scene_probe.FLOWERS)], results={})
    task = asyncio.current_task()
    watcher = asyncio.create_task(monitor(out / "stop", task))
    try:
        with scene_probe.count_empty_handshakes(info), patch.object(browser_server, "handle_http", probe.raw):
            await scene_probe.run(Path(os.environ["OSRS_CACHE_2796"]), out, info, root, probe=probe)
        # Include late imports, after both sessions and all shutdown handlers.
        modules = {}
        for name, module in list(sys.modules.items()):
            if name.partition(".")[0] in ("config", "main", "browser_probe", "game_server", "api",
                                          "engine", "content", "web", "net", "tools", "tests"):
                if source := getattr(module, "__file__", None):
                    modules[name] = Path(source).resolve().relative_to(root).as_posix()
        info["imports"] = modules
    finally:
        watcher.cancel()
        info.update(sources=probe.sources, environment=probe.environment)
        scene_probe.save(out / "capture.json", info)


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    try:
        asyncio.run(capture(destination, sys.argv[2], sys.argv[3]))
    except asyncio.CancelledError:
        if not (destination / "stop").exists():
            raise
        raise SystemExit(1)
