"""B1 regression fixtures. Live captures run separately under the shared browser lock."""

import asyncio
from contextlib import asynccontextmanager, redirect_stdout
import gc
import gzip
import io
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tools import benchmark, benchmark_capture as capture, benchmark_evidence as evidence, scene_hooks


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory()))

    def test_natural_path_observes_without_waiting_or_suppressing_callback(self):
        def serve(_, request):
            body = (Path("web") / request.path[1:]).read_bytes()
            return SimpleNamespace(body=body, headers={"Content-Length": "0"}, status_code=200)

        for case in ("natural", "healthy"):
            hook = scene_hooks.hook(serve, case, 2732, "reconnect")
            client = hook(None, SimpleNamespace(path="/game/OsrsClient.js")).body
            scene = hook(None, SimpleNamespace(path="/scene.js")).body
            self.assertEqual(client.count(b"note('decoded',"), 1)
            self.assertEqual(client.count(b"window.replay=()=>"), int(case == "healthy"))
            self.assertEqual(scene.count(b"i<300&&!window.replay"), int(case == "healthy"))
            self.assertIn(b"note('draw',", scene)

    def test_inventory_rejects_changed_tree_before_launch(self):
        with patch.object(benchmark, "git", return_value=b"changed listing"):
            with self.assertRaisesRegex(ValueError, "Runtime tree"):
                benchmark.inventory(evidence.FIXED)

    def test_checkout_rejects_changed_hidden_and_extra_runtime_inputs(self):
        for replies, error in (([b"other"], "changed"), ([b"head", b" M game_server.py"], "clean"),
                               ([b"head", b"", b"S api/file"], "skipped"),
                               ([b"head", b"", b"? data/extra\0H web/file\0"], "data/extra")):
            with self.subTest(error=error), patch.object(benchmark, "git", side_effect=replies):
                with self.assertRaisesRegex(ValueError, error):
                    benchmark.check_checkout("head")

    def test_raw_route_checks_pinned_blob_with_windows_line_endings(self):
        request = SimpleNamespace(path="/scene.js")
        probe = capture.CaptureProbe({"web/scene.js": evidence.blob_id(b"ok\n")}, evidence.FIXED, 1)
        response = SimpleNamespace(body=b"ok\r\n", status_code=200, headers={"Content-Length": "4"})
        probe.original = lambda *_: response
        self.assertEqual(probe.raw(None, request).body, b"ok\n")
        self.assertEqual(response.headers["Content-Length"], "3")
        response.body = b"changed"
        with self.assertRaisesRegex(ValueError, "Unexpected runtime response"):
            probe.raw(None, request)

    def test_failed_preflight_and_interrupted_visit_keep_failure_ledger(self):
        for stage in ("preflight", "capture"):
            logs = self.temp / stage

            async def interrupt(cache, folder, manifest, *args):
                self.assertNotIn("DATA_DIR", benchmark.os.environ)
                self.assertNotIn("PYTHON_RS_WORLD_WORKERS", benchmark.os.environ)
                manifest["visits"][0]["status"] = "running"
                raise KeyboardInterrupt

            with (patch.dict(benchmark.os.environ, DATA_DIR="other", PYTHON_RS_WORLD_WORKERS="12"),
                  patch("config.LOGS_DIR", logs), patch("tools.verify.browser_slot") as lock,
                  patch.object(benchmark, "preflight", return_value={},
                               side_effect=ValueError("bad cache") if stage == "preflight" else None),
                  patch.object(capture, "capture", interrupt), redirect_stdout(io.StringIO())):
                self.assertEqual(benchmark.run(self.temp), 1)
                self.assertEqual(benchmark.os.environ["PYTHON_RS_WORLD_WORKERS"], "12")
            lock.return_value.__exit__.assert_called_once()
            path, = logs.glob("*.zip")
            summary = evidence.replay(path)
            self.assertFalse(summary["complete"])
            self.assertEqual(summary["failure"]["phase"], stage)
            self.assertEqual(summary["visits"][0]["status"], "pending" if stage == "preflight" else "interrupted")
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.namelist(), ["manifest.json"])

    def game(self):
        world = SimpleNamespace(_changes={}, _visual_changes={}, _revert_queue={},
                                collision=SimpleNamespace(get_static=lambda *tile: 0))
        return SimpleNamespace(_players={}, loc_world=world, tick=0)

    def test_fixture_rejects_stale_state_and_only_clears_expected_delete(self):
        game = self.game()
        key = (*capture.scene_probe.TILE, 2)
        changes = game.loc_world._changes
        changes[key] = dict(id=2732, shape=10, angle=0)
        for finished in (False, True):
            with self.assertRaises(ValueError):
                capture.fixture(game, finished=finished)
            self.assertIn(key, changes)
        changes[key] = dict(id=1187, shape=10, angle=2, deleted=True)
        for state in (game._players, game.loc_world._revert_queue, game.loc_world._visual_changes):
            state[key] = True
            with self.assertRaises(ValueError):
                capture.fixture(game, finished=True)
            state.clear()
        changes["other"] = {}
        capture.fixture(game, finished=True)
        self.assertEqual(changes, {"other": {}})
        game.loc_world.collision.get_static = lambda *tile: 1
        with self.assertRaises(ValueError):
            capture.fixture(game, finished=False)

    def test_one_world_four_distinct_visits_and_cleanup(self):
        game = self.game()
        roots, visits = [], []

        @asynccontextmanager
        async def local_world(cache, root):
            roots.append(root)
            yield game, 1, 2

        async def exercise(owner, port, modulus, cache, out, info, temp, *, probe):
            self.assertIs(owner, game)
            self.assertFalse(list(temp.iterdir()))
            self.assertFalse(any(previous.exists() for previous in visits))
            visits.append(temp)
            owner.loc_world._changes[(*capture.scene_probe.TILE, 2)] = dict(
                id=1187, shape=10, angle=2, deleted=True)
            owner.tick += 10

        manifest = dict(driver=dict(files={}), visits=[dict(reference=sha, case=case)
                                                       for sha, case in evidence.PLAN])
        before = gc.get_threshold()
        with (patch.object(capture.scene_probe, "local_world", local_world),
              patch.object(capture.scene_probe, "visits", exercise),
              patch.object(capture, "imports", return_value={}), redirect_stdout(io.StringIO())):
            asyncio.run(capture.capture(None, self.temp, manifest, {}, capture.monotonic()))
        self.assertEqual(gc.get_threshold(), before)
        self.assertEqual(len(roots), 1)
        self.assertFalse(roots[0].exists())
        self.assertEqual(len(set(visits)), 4)
        self.assertEqual([v["startTick"] for v in manifest["visits"]], [0, 10, 20, 30])
        self.assertTrue(all(v["status"] == "recorded" for v in manifest["visits"]))

    def test_preflight_allows_just_closed_listener_but_rejects_active_one(self):
        create = socket.create_server
        with create(("127.0.0.1", 0)) as server:
            address = server.getsockname()
            # Exercise the POSIX TIME_WAIT case as well as the common listener checks.
            if sys.platform != "win32":
                with socket.create_connection(address, timeout=2) as client:
                    connection, _ = server.accept()
                    connection.close()
                    self.assertEqual(client.recv(1), b"")
            with (patch("tools.scene_browser.executable", return_value=Path(sys.executable)),
                  patch("tools.benchmark.socket.create_server", side_effect=lambda _: create(address)) as listen,
                  patch("api.cache.cache_installer.validate_cache_directory") as validate):
                with self.assertRaises(OSError):
                    benchmark.preflight(self.temp, {})
                listen.assert_called_once_with(("127.0.0.1", 8080))
                validate.assert_not_called()
                server.close()
                with self.assertRaisesRegex(ValueError, "Packed cache"):
                    benchmark.preflight(self.temp, {})
                validate.assert_called_once()

    def test_preflight_rejects_changed_cache_index_without_launch(self):
        (self.temp / "main_file_cache.dat2").write_bytes(b"wrong")
        (self.temp / "main_file_cache.idx255").write_bytes(b"changed")
        with (patch("api.cache.cache_installer.validate_cache_directory"),
              patch("tools.scene_browser.executable", return_value=Path(sys.executable)),
              patch("tools.benchmark.socket.create_server"),
              patch("tools.benchmark.inventory") as inventory,
              patch("tools.benchmark.shutil.disk_usage", return_value=SimpleNamespace(free=1 << 30)),
              patch.object(benchmark.sys, "_is_gil_enabled", return_value=False, create=True)):
            with self.assertRaisesRegex(ValueError, "Packed cache"):
                benchmark.preflight(self.temp, {})
            inventory.assert_not_called()

    def test_archive_allowlist_and_offline_corruption_detection(self):
        out = self.temp / "control"
        visit = out / "1" / "01-reconnect-natural-2732"
        visit.mkdir(parents=True)
        for name in ("local.log", "key.pem", "saves.json", "unrelated.png", "visit.json"):
            (visit / name).write_text("{}")
        manifest = dict(schema=1, recipe="healthy-edit-v1", runtime=evidence.TREE_DIGEST, mode="software",
                        visits=[dict(commit=sha, case=case, status="pending") for sha, case in evidence.PLAN])
        path = evidence.pack(out, manifest)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(set(z.namelist()), {"1/visit.json", "manifest.json"})
        self.assertFalse(evidence.replay(path)["complete"])
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("1/visit.json", b"altered")
            z.writestr("manifest.json", json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "Damaged member"):
            evidence.replay(path)

    def journey_fixture(self, case="natural"):
        # The initial and return walks each have their own menu, packet and sample.
        choice = dict(row=1, plane=0, opcode=23)
        menu = [["Attack", 3108, 3221, 3218], ["Walk here", None, 3222, 3218]]
        checks = {"walkMenu": {"menu": menu}, "retry-walkMenu": {"menu": menu}}
        events = [] if case == "natural" else [[0, "deliver", True]]
        events.extend([[1, "decoded", 2732, 10, 0], [2, "decoded", 2732, 10, 0],
                       [3, "decoded", 1187, 10, 2], [4, "decodedDel", 10, 2]])
        for n, (tag, ids, angles) in enumerate([("target", [2732], [10]), ("replacement", [1187], [138]),
                                               ("deleted", [], []), ("travel-view", [], []),
                                               ("retry", [], [])], 1):
            if tag == "retry":
                events.extend([[19, "retry"], [20, "reinit", True, 4], [21, "rebound", 5]])
            tile = [n, n, ids, angles, 0]
            checks[tag] = dict(t=n*5+2, tile=tile, serial=n, masked=False, desired=n)
            events.extend([[n*5, "install", tile, n], [n*5+1, "draw", tile, n]])
        checks["duplicate"] = checks["target"]
        positions = [[3222, 3218, 0], [3212, 3428, 0], [3220, 3218, 0], [3222, 3218, 0]]
        add = [2, "loc_add_change_v3", "6180ac0a6228"]
        return dict(case=case, group="reconnect", target=2732, logout=True, errors=[],
                    logins=[[0, False], [10, True]], walks=[[3, 3222, 3218], [13, 3222, 3218]],
                    packets=[add, add, [4, "loc_add_change_v3", "6180a304622a"], [5, "loc_del", "2a9e"]],
                    actions=[dict(action="position", tick=i, pos=p) for i, p in enumerate(positions)],
                    walkChoice=choice, walkRange=[0, 1], checks=checks, observed=dict(events=events),
                    retry=dict(walkChoice=choice, walkRange=[1, 2], closed=False))

    def test_replay_rejects_false_confirmations_and_lost_observations(self):
        for key, change in (
                ("action", lambda v: v["walkChoice"].update(row=0)),
                ("plane", lambda v: v["retry"]["walkChoice"].update(plane=1)),
                ("packet", lambda v: v["walks"][1].__setitem__(1, 3221)),
                ("reused walk", lambda v: v["retry"].update(walkRange=[0, 1])),
                ("position", lambda v: v["actions"][-1].update(pos=[3220, 3218, 0])),
                ("NPC", lambda v: v.update(npcOptions=[[1, 2, 3]])),
                ("missing replacement", lambda v: v["packets"].pop(2)),
                ("stale serial", lambda v: v["checks"]["retry"].update(serial=4)),
                ("missing draw", lambda v: v["observed"]["events"].pop()),
                ("forced", lambda v: v["observed"]["events"].append([30, "deliver", True]))):
            with self.subTest(key=key):
                visit = self.journey_fixture()
                visit["walkConfirmed"] = visit["retry"]["walkConfirmed"] = True
                change(visit)
                with self.assertRaises(ValueError):
                    evidence.journey(visit, "natural")

    def test_edit_only_ends_at_verified_deletion_with_one_fresh_walk(self):
        visit = self.journey_fixture()
        del visit["logout"], visit["retry"]
        visit["logins"] = visit["logins"][:1]
        visit["walks"] = visit["walks"][:1]
        visit["actions"] = visit["actions"][:1]
        visit["observed"]["events"] = [e for e in visit["observed"]["events"] if e[0] < 19]
        for tag in ("travel-view", "retry", "retry-walkMenu"):
            del visit["checks"][tag]
        result = evidence.journey(visit, "natural", edit=True)
        self.assertEqual(result, dict(rows=[1], serials=[1, 1, 2, 3], epoch=None, positionTicks=[0]))
        with self.assertRaises(ValueError):
            evidence.journey(visit, "natural")
        for change in (dict(errors=["page error"]), dict(walkRange=[1, 2]), dict(retry={}),
                       dict(packets=visit["packets"][:-1]), dict(npcOptions=[[1, 2, 3]])):
            with patch.dict(visit, change), self.assertRaises(ValueError):
                evidence.journey(visit, "natural", edit=True)
        visit["observed"]["events"].pop()
        with self.assertRaisesRegex(ValueError, "Missing publication at deleted"):
            evidence.journey(visit, "natural", edit=True)

    def complete_fixture(self, shared=False):
        out = self.temp / "complete"
        manifest = dict(schema=1, recipe="healthy-edit-v1", mode="software", runtime=evidence.TREE_DIGEST,
                        cache=evidence.CACHE_DIGEST, driver=dict(head="test", files={"driver": "digest"}),
                        visits=[dict(commit=sha, case=case, status="recorded") for sha, case in evidence.PLAN])
        if shared:
            manifest.update(schema=2, lifecycle="shared-world", preflightMs=5, worldReadyMs=6,
                            startupGC=[100000, 10, 10])
        for i, (revision, case) in enumerate(evidence.PLAN, 1):
            name = f"01-reconnect-{case}-2732"
            visit = out / str(i) / name
            visit.mkdir(parents=True)
            info = dict(environment=dict(commit=revision, initialSlot=[None, None],
                                         initialActors=dict(players=0, npcs=100)),
                        imports=dict(game_server="game_server.py"), results={name: dict(flags=[])},
                        sources={route: dict(source="original", served="hooked") for route in evidence.REQUIRED})
            info["sources"]["/scene.js"]["served"] = case
            for tag in evidence.STILLS:
                (visit / f"{tag}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            sample = self.journey_fixture(case)
            if shared:
                item = manifest["visits"][i-1]
                item.update(reference=item.pop("commit"), startTick=10*i, endTick=10*i+8)
                info["environment"].update(commit="test", reference=revision, slot=i,
                                           gameplayGC=manifest["startupGC"])
                info["before"] = dict(players=0, collision=0, marker=None)
                info["after"] = dict(players=0, collision=0, marker=dict(id=1187, shape=10, angle=2, deleted=True))
                sample.update(tick=item["startTick"], startup=dict(devToolsMs=200, titleMuted=[True, True]))
                for action in sample["actions"]:
                    action["tick"] += item["startTick"]
            (visit.parent / "capture.json").write_text(json.dumps(info))
            (visit / "visit.json").write_text(json.dumps(sample))
            (visit / "frame-window.json").write_text('{"frames": [[1]]}')
            page = dict(final=True, frames=[{}], transitions=[dict(distance=25)],
                        settings=[dict(type="settings", fpsLimit=240, dpr=1, viewport=[1000, 640])])
            report = dict(environment=info["environment"], errors=0, pages=[page])
            (visit / "browser-scene-test-full.json.gz").write_bytes(gzip.compress(json.dumps(report).encode()))
        return out, manifest, visit, info

    def test_replay_requires_continuous_world_and_reset(self):
        out, manifest, visit, info = self.complete_fixture(shared=True)
        path = evidence.pack(out, manifest)
        self.assertTrue(evidence.replay(path)["complete"])
        for field, value in (("startTick", 0), ("endTick", 10)):
            path.unlink()
            with patch.dict(manifest["visits"][-1], {field: value}):
                with self.assertRaisesRegex(ValueError, "reset"):
                    evidence.replay(evidence.pack(out, manifest))
        path.unlink()
        info["after"]["collision"] = 1
        (visit.parent / "capture.json").write_text(json.dumps(info))
        with self.assertRaisesRegex(ValueError, "reset"):
            evidence.replay(evidence.pack(out, manifest))

    def test_replay_flags_variable_routes_and_preserves_walk_evidence(self):
        out, manifest, visit, info = self.complete_fixture(shared=True)
        route = "/game/audio/music/realtime/MusicWorkletProcessor.js"
        info["sources"][route] = dict(source="extra", served="extra")
        (visit.parent / "capture.json").write_text(json.dumps(info))
        path = evidence.pack(out, manifest)
        result = evidence.replay(path)
        self.assertFalse(result["complete"])
        self.assertIn(route, result["visits"][-1]["flags"][0])
        self.assertEqual(result["visits"][-1]["rows"], [1, 1])
        path.unlink()
        sample = json.loads((visit / "visit.json").read_text())
        sample["startup"]["titleMuted"][1] = False
        (visit / "visit.json").write_text(json.dumps(sample))
        result = evidence.replay(evidence.pack(out, manifest))
        self.assertIn("Title music setting", result["visits"][-1]["flags"][-1])

    def test_complete_replay_checks_source_identity_across_revisions(self):
        out, manifest, visit, info = self.complete_fixture()
        path = evidence.pack(out, manifest)
        result = evidence.replay(path)
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["visits"][2]["rows"], [1, 1])
        path.unlink()
        info["sources"]["/scene.js"]["source"] = "another build"
        (visit.parent / "capture.json").write_text(json.dumps(info))
        result = evidence.replay(evidence.pack(out, manifest))
        self.assertFalse(result["complete"])
        self.assertIn("Inconsistent source", result["visits"][-1]["flags"][0])
        path.unlink()
        (visit / "retry.png").unlink()
        self.assertIn("retry.png", evidence.replay(evidence.pack(out, manifest))["visits"][-1]["flags"][0])
