"""B1 regression fixtures. Live captures run separately under the shared browser lock."""

from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tools import benchmark, benchmark_evidence as evidence, scene_hooks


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

    def test_inventory_rejects_changed_tree_before_export(self):
        with patch.object(benchmark, "git", return_value=b"changed listing"):
            with self.assertRaisesRegex(ValueError, "Runtime tree"):
                benchmark.inventory(evidence.FIXED)

    def test_export_rejects_changed_contents_and_unexpected_members(self):
        def archive(*args):
            with zipfile.ZipFile(args[args.index("-o") + 1], "w") as z:
                z.writestr("config.py", b"runtime")

        with patch.object(benchmark, "git", archive):
            with self.assertRaisesRegex(ValueError, "members"):
                benchmark.export(self.temp, evidence.FIXED, {}, {})
            with self.assertRaisesRegex(ValueError, "differs"):
                benchmark.export(self.temp, evidence.FIXED, {"config.py": "bad"}, {})
            benchmark.export(self.temp, evidence.FIXED, {"config.py": benchmark.blob_id(b"runtime")},
                             {"tools/scene_probe.py": b"driver"})
        self.assertEqual((self.temp / "tools/scene_probe.py").read_bytes(), b"driver")
        self.assertEqual((self.temp / "config.py").read_bytes(), b"runtime")
        self.assertFalse((self.temp / "source.zip").exists())

    def test_failed_preflight_and_interrupted_visit_keep_failure_ledger(self):
        for stage in ("preflight", "capture"):
            logs = self.temp / stage
            roots = []

            def interrupt(root, *args):
                roots.append(root)
                (root / "profile").mkdir()
                (root / "key.pem").write_text("private")
                raise KeyboardInterrupt

            with (patch("config.LOGS_DIR", logs), patch("tools.verify.browser_slot") as lock,
                  patch.object(benchmark, "preflight", return_value=({}, {}),
                               side_effect=ValueError("bad cache") if stage == "preflight" else None),
                  patch.object(benchmark, "export"), patch.object(benchmark, "launch", interrupt),
                  redirect_stdout(io.StringIO())):
                self.assertEqual(benchmark.run(self.temp), 1)
            lock.return_value.__exit__.assert_called_once()
            path, = logs.glob("*.zip")
            summary = evidence.replay(path)
            self.assertFalse(summary["complete"])
            self.assertEqual(summary["failure"]["phase"], stage)
            self.assertEqual(summary["visits"][0]["status"], "pending" if stage == "preflight" else "interrupted")
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.namelist(), ["manifest.json"])
            self.assertEqual(len(roots), int(stage == "capture"))
            self.assertFalse(any(root.exists() for root in roots))

    def test_interrupt_signals_only_the_owned_visit_and_waits(self):
        with patch.object(benchmark.subprocess, "Popen") as start:
            child = start.return_value.__enter__.return_value
            child.poll.return_value = None
            child.wait.side_effect = [KeyboardInterrupt, 1]
            with patch.dict(benchmark.os.environ, {"DATA_DIR": "unrelated", "PYTHON_RS_WORLD_WORKERS": "12"}):
                with self.assertRaises(KeyboardInterrupt):
                    benchmark.launch(self.temp, self.temp, self.temp, evidence.FIXED, "natural")
            env = start.call_args.kwargs["env"]
            self.assertNotIn("DATA_DIR", env)
            self.assertNotIn("PYTHON_RS_WORLD_WORKERS", env)
            self.assertEqual(env["OSRS_CACHE_2796"], env["PYTHON_RS_TEST_CACHE"])
            self.assertTrue((self.temp / "stop").exists())
            self.assertEqual(child.wait.call_count, 2)

    def test_preflight_rejects_changed_cache_index_without_launch(self):
        (self.temp / "main_file_cache.dat2").write_bytes(b"wrong")
        (self.temp / "main_file_cache.idx255").write_bytes(b"changed")
        with (patch("api.cache.cache_installer.validate_cache_directory"),
              patch("tools.scene_browser.executable", return_value=Path(sys.executable)),
              patch("tools.benchmark.socket.socket"),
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

    def test_complete_replay_checks_source_identity_across_revisions(self):
        out = self.temp / "complete"
        manifest = dict(schema=1, recipe="healthy-edit-v1", mode="software", runtime=evidence.TREE_DIGEST,
                        cache=evidence.CACHE_DIGEST, driver=dict(head="test", files={"driver": "digest"}),
                        visits=[dict(commit=sha, case=case, status="recorded") for sha, case in evidence.PLAN])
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
            (visit.parent / "capture.json").write_text(json.dumps(info))
            (visit / "visit.json").write_text(json.dumps(self.journey_fixture(case)))
            (visit / "frame-window.json").write_text('{"frames": [[1]]}')
            page = dict(final=True, frames=[{}], transitions=[dict(distance=25)],
                        settings=[dict(type="settings", fpsLimit=240, dpr=1, viewport=[1000, 640])])
            report = dict(environment=info["environment"], errors=0, pages=[page])
            (visit / "browser-scene-test-full.json.gz").write_bytes(gzip.compress(json.dumps(report).encode()))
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
