"""Launch the normal browser server and collect a local scene baseline until Ctrl+C."""

import argparse
import asyncio
from datetime import datetime
from http import HTTPStatus
import json
import logging
from pathlib import Path
import platform
from queue import Full, Queue
import secrets
import subprocess
import sys
from threading import Thread

from websockets.exceptions import ConnectionClosed

from config import GAME_CACHE, LOGS_DIR, PROJECT_ROOT
from main import setup_logging
from net.browser_server import asset_logger
from tools.browser_report import Page, Samples
from tools.browser_summary import read_full, write_reports
from web.__main__ import run


def revision():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT,
                                       stderr=subprocess.DEVNULL, text=True, timeout=3).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def match(report, folder):
    """Only pair one complete repeat with identical conditions and observed route."""
    def signature(data):
        if data["errors"] or len(data["pages"]) != 1 or not data["environment"]["commit"]:
            return
        page = data["pages"][0]
        if (not page["final"] or page["dropped"] or page["lostTransitions"] or not page["transitions"]
                or page["counts"].get("sequenceGaps") or page["counts"].get("correlationOverflow")
                or not page["counts"].get("viewDraw")):
            return
        settings = [{k: v for k, v in s.items() if k not in ("t", "timeOrigin")}
                    for s in page["settings"] if s["type"] != "storage"]
        route = [(g["tile"], g.get("plane"), g["required"], g["resident"], g["status"], g.get("camera"), g.get("resolutionScale"))
                 for g in page["transitions"]]
        paths = {k: v for k, v in page["counts"].items()
                 if k.startswith(("path.", "range.", "recent.", "evictedReturn", "frame.background", "backgroundSamples"))}
        return data["schema"], data["environment"], settings, route, paths

    current = signature(report)
    if not current:
        return {"status": "insufficient evidence"}
    candidates = []
    for path in folder.glob("browser-scene-*"):
        if path.name.endswith("-compact.json") or not path.name.endswith((".json", "-full.json.gz")):
            continue
        try:
            other = read_full(path)
            if signature(other) == current:
                candidates.append((path.name, other["pages"][0]["ms"]))
        except (OSError, EOFError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            continue
    if len(candidates) != 1:
        return {"status": "ambiguous" if candidates else "no exact match"}
    name, samples = candidates[0]
    return {"status": "matched repeat", "file": name,
            "previousMs": {k: samples.get(k) for k in ("renderSpacing", "callbackGap", "playerDraw", "viewDraw")}}


class BrowserProbe(logging.Handler):
    def __init__(self, scenario="interactive"):
        super().__init__()
        self.run_id = secrets.token_hex(16)
        self.path = "/browser-probe/" + self.run_id
        self.script = (PROJECT_ROOT / "tools/browser_probe.mjs").read_text(encoding="utf-8")
        self.environment = dict(commit=revision(), game=GAME_CACHE, platform=platform.platform(),
                                python=sys.version, gil=getattr(sys, "_is_gil_enabled", lambda: True)(),
                                scenario=scenario)
        self.clients = {}
        self.pages = []
        self.assets = {}
        self.errors = 0
        self.queue = Queue(512)
        self.consumer = Thread(target=self.consume, daemon=True)

    def start(self):
        self.consumer.start()
        self.previous = asset_logger.level, asset_logger.propagate
        asset_logger.propagate = False
        asset_logger.addHandler(self)
        asset_logger.setLevel(logging.DEBUG)

    def ready(self, port, game, asset_workers):
        self.environment.update(worldWorkers=game.world_workers, workerSource=game.world_worker_source,
                                assetWorkers=asset_workers)
        print(f"Open http://localhost:{port}/ in your usual browser. Play normally, then press Ctrl+C here.", flush=True)

    def emit(self, record):
        if len(record.args) == 4:
            name, _, wait, work = record.args
            for phase, ms in (("queue", wait), ("work", work)):
                key = f"{name}.{phase}"
                if key not in self.assets:
                    self.assets[key] = Samples()
                self.assets[key].add(ms)

    def instrument(self, path, response):
        if path in ("/game/OsrsClientApp.js", "/game/worker/RenderDataWorker.js") and response.status_code == 200:
            response.body = f'import "{self.path}/probe.mjs";\n'.encode() + response.body
            del response.headers["Content-Length"]
            response.headers["Content-Length"] = str(len(response.body))

    def module(self, connection):
        response = connection.respond(HTTPStatus.OK, self.script)
        del response.headers["Content-Type"]
        response.headers["Content-Type"] = "text/javascript; charset=utf-8"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        return response

    def handshake(self, connection, request, origins):
        if (request.headers.get("Upgrade", "").lower() != "websocket" or
                request.headers.get("Origin") not in origins or
                request.headers.get("Origin") != "http://" + request.headers.get("Host", "") or
                len(self.pages) >= 16):
            return connection.respond(HTTPStatus.FORBIDDEN, "Unavailable.\n")
        return None

    async def collect(self, socket):
        page = Page()
        self.pages.append(page)
        done = self.clients[socket] = asyncio.Event()
        try:
            async for message in socket:
                try:
                    self.queue.put_nowait((page, message))
                except Full:
                    self.errors += 1
                if self.stopping and isinstance(message, str) and '"final":true' in message:
                    done.set()
        except ConnectionClosed:
            pass
        finally:
            done.set()
            del self.clients[socket]

    stopping = False

    async def drain(self):
        self.stopping = True

        async def stop(socket, done):
            try:
                await socket.send("flush")
                await done.wait()
            except ConnectionClosed:
                pass

        try:
            async with asyncio.timeout(1):
                await asyncio.gather(*(stop(ws, done) for ws, done in list(self.clients.items())))
        except TimeoutError:
            self.errors += 1

    def consume(self):
        while (item := self.queue.get()) is not None:
            page, message = item
            try:
                page.batch(json.loads(message))
            except (ValueError, TypeError, IndexError, KeyError, AttributeError, OverflowError, RecursionError):
                self.errors += 1

    def finish(self, folder=LOGS_DIR):
        asset_logger.removeHandler(self)
        asset_logger.setLevel(self.previous[0])
        asset_logger.propagate = self.previous[1]
        self.queue.put(None)
        self.consumer.join()
        report = dict(schema=1, run=self.run_id, environment=self.environment, errors=self.errors,
                      assetsMs={k: v.summary() for k, v in self.assets.items()},
                      pages=[page.summary() for page in self.pages],
                      unavailable=["physical display", "GPU execution", "total browser and worker heaps",
                                   "display refresh", "independent actor visibility", "object and string bytes"],
                      estimates=["known backing buffers per message", "resident mesh bytes", "worker occupancy",
                                 "first correct draw proxy", "critical path via last required job"])
        folder.mkdir(parents=True, exist_ok=True)
        report["comparison"] = match(report, folder)
        base = folder / f"browser-scene-{datetime.now():%Y%m%d-%H%M%S}-{self.run_id[:8]}"
        path, full = write_reports(report, base)
        if not self.pages:
            print("No browser connected. No baseline was recorded.")
        for i, page in enumerate(report["pages"], 1):
            counts = page["counts"]
            print(f"Page {i} | {counts.get('frame.draw', 0)} draws | {counts.get('frame.held', 0)} held | "
                  f"{counts.get('viewDraw', 0)}/{counts.get('grid', 0)} required views drawn | "
                  f"{counts.get('evict', 0)} evictions | {page['dropped']} dropped | final={page['final']}")
            for metric in ("renderSpacing", "viewDraw"):
                stats = page["ms"].get(metric)
                if stats and stats["count"]:
                    print(f"  {metric} | n={stats['count']} | p50={stats['p50']:.2f} ms | "
                          f"p95={stats['p95']:.2f} ms | max={stats['max']:.2f} ms")
        print(f"Collector errors={self.errors} | Keep locally {full}")
        print(f"UPLOAD THIS COMPACT REPORT  {path}")
        return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--browser-port", type=int, default=8080)
    parser.add_argument("--scenario", choices=("interactive", "startup", "travel", "edits", "actors", "instance"),
                        default="interactive")
    args = parser.parse_args()
    setup_logging()
    probe = BrowserProbe(args.scenario)
    probe.start()
    try:
        asyncio.run(run(args.cache, args.browser_port, None, probe=probe))
    except KeyboardInterrupt:
        pass
    finally:
        probe.finish()


if __name__ == "__main__":
    main()
