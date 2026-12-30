"""Run one benchmark schedule in the scene probe world with per-visit browser isolation."""

import asyncio
import gc
import os
from hashlib import sha256
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from urllib.parse import urlsplit

import websockets

import config
from browser_probe import BrowserProbe
from net import browser_server
from tools import scene_probe
from tools.benchmark_evidence import blob_id


class CaptureProbe(BrowserProbe):
    """Check the runtime response before the diagnostic hooks and record what was served."""

    def __init__(self, files, reference, index, observer=None):
        super().__init__("healthy-edit-b2" if observer else "healthy-edit-v1")
        self.observer = observer
        if observer == "detailed":
            from tools.benchmark_observer import collector
            self.script = collector(self.script)
            self.environment["collector"] = sha256(self.script.encode()).hexdigest()
        self.files = files
        self.environment.update(reference=reference, slot=index, gameplayGC=gc.get_threshold(),
                                websockets=websockets.__version__)
        self.sources = {}
        self.original = browser_server.handle_http

    def raw(self, connection, request, *args):
        response = self.original(connection, request, *args)
        path = urlsplit(request.path).path
        if path.endswith(".js") and response is not None and response.status_code == 200:
            name = (Path("web") / browser_server.ASSETS[path][0]).as_posix()
            body = response.body.replace(b"\r\n", b"\n")
            if blob_id(body) != self.files.get(name):
                raise ValueError(f"Unexpected runtime response for {path}")
            self.sources[path] = {"source": sha256(response.body).hexdigest()}
            if self.observer:
                self.sources[path]["normalised"] = sha256(body).hexdigest()
            response.body = body
            if len(body) != int(response.headers["Content-Length"]):
                del response.headers["Content-Length"]
                response.headers["Content-Length"] = str(len(body))
        return response

    def instrument(self, path, response):
        if self.observer in ("minimal", "detailed") and path in self.sources and response.status_code == 200:
            from tools.benchmark_observer import instrument
            body = instrument(path, response.body.decode()).encode()
            if body != response.body:
                response.body = body
                del response.headers["Content-Length"]
                response.headers["Content-Length"] = str(len(body))
        if self.observer in (None, "detailed"):
            super().instrument(path, response)
        if path in self.sources and response.status_code == 200:
            # The collector URL is per-visit. Keep it out of the reproducibility key.
            body = response.body.replace(self.path.encode(), b"/browser-probe/RUN")
            self.sources[path]["served"] = sha256(body).hexdigest()


def imports(files, driver):
    modules = {}
    for name, module in list(sys.modules.items()):
        if name.partition(".")[0] in ("config", "main", "browser_probe", "game_server", "api",
                                      "engine", "content", "web", "net", "tools", "tests"):
            if source := getattr(module, "__file__", None):
                path = Path(source).relative_to(config.PROJECT_ROOT).as_posix()
                if path not in files and path not in driver:
                    raise ValueError(f"Unverified module {name}")
                modules[name] = path
    return modules


def fixture(game, *, finished):
    """Only the expected 1187 tombstone may survive the two logouts."""
    world = game.loc_world
    tile = scene_probe.TILE
    key = (*tile, 2)
    expected = dict(id=1187, shape=10, angle=2, deleted=True) if finished else None
    marker = world._changes.get(key)
    collision = world.collision.get_static(*tile)
    if (game._players or marker != expected or key in world._revert_queue
            or key in world._visual_changes or collision != 0):
        raise ValueError("Unexpected player, edit, revert or collision at the benchmark tile")
    if finished:
        del world._changes[key]
    return dict(players=len(game._players), collision=collision, marker=marker)


async def capture(cache, folder, manifest, files, started):
    from api.parsers.dumps_loader import DumpsLoader

    thresholds = gc.get_threshold()
    scene_probe.prepare_gc()
    manifest["startupGC"] = list(gc.get_threshold())
    try:
        # Ignore the owner's derived pickle without writing a replacement.
        with (TemporaryDirectory(prefix="b1-") as work,
              patch.object(DumpsLoader, "_try_load_cache", return_value=False),
              patch.object(DumpsLoader, "_save_cache", return_value=None)):
            root = Path(work)
            async with scene_probe.local_world(cache, root) as server:
                game = server[0]
                manifest["worldReadyMs"] = round((monotonic() - started) * 1000, 1)
                print(f"World ready after {manifest['worldReadyMs']/1000:.2f}s. Keep the browser focused.",
                      flush=True)
                for index, item in enumerate(manifest["visits"], 1):
                    visit_start = monotonic()
                    case = item["case"]
                    item["status"] = "running"
                    out = folder / str(index)
                    out.mkdir()
                    temp = root / str(index)
                    temp.mkdir()
                    probe = CaptureProbe(files, item["reference"], index, item.get("observer"))
                    if probe.observer:
                        probe.environment.update(observer=probe.observer, block=item["block"],
                                                 arm=item["arm"], cores=os.cpu_count())
                        case_label = f'{case} {item["arm"]} {probe.observer}'
                    else:
                        case_label = case
                    info = dict(plan=[("reconnect", case, scene_probe.FLOWERS)], results={})
                    print(f"Visit {index}/{len(manifest['visits'])} {case_label}. Opening browser...", flush=True)
                    try:
                        info["before"] = fixture(game, finished=False)
                        item["startTick"] = game.tick
                        with (scene_probe.count_empty_handshakes(info),
                              patch.object(browser_server, "handle_http", probe.raw)):
                            async with asyncio.timeout(manifest.get("request", {}).get("timeoutSeconds", 600)):
                                await scene_probe.visits(*server, cache, out, info, temp, probe=probe)
                                await scene_probe.until(lambda: not game._players)
                        info["after"] = fixture(game, finished=True)
                        item["endTick"] = game.tick
                        info["imports"] = imports(files, manifest["driver"]["files"])
                        shutil.rmtree(temp)  # Browser and account have both closed.
                    finally:
                        if probe.observer:
                            item["elapsedMs"] = round((monotonic() - visit_start) * 1000, 1)
                        info.update(sources=probe.sources, environment=probe.environment)
                        scene_probe.save(out / "capture.json", info)
                    item["status"] = "recorded"
    finally:
        gc.set_threshold(*thresholds)
