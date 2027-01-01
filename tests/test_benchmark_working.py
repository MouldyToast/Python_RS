"""Working checkout identity, saved comparisons and offline recovery."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import benchmark, benchmark_analysis as analysis, benchmark_evidence as evidence
from tools import benchmark_modes as modes, benchmark_working as working
from tests.test_benchmark_modes import read_sample


class WorkingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.spec = modes.recipe("quick", working=True)

    def test_files_follow_bytes_instead_of_index_including_add_and_delete(self):
        self.enterContext(patch.object(benchmark, "ROOT", self.root))
        benchmark.git("init", "--quiet")
        scene = self.root / "web" / "scene.js"
        scene.parent.mkdir()
        scene.write_bytes(b"one\r\n")
        benchmark.git("add", "web")
        benchmark.git("-c", "user.email=test@example.com", "-c", "user.name=Test",
                      "commit", "-qm", "fixture")
        files, base, state = benchmark.working_files()
        self.assertFalse(state["modified"])
        self.assertEqual(files["web/scene.js"], evidence.blob_id(b"one\n"))
        scene.write_bytes(b"two\r\n")
        _, staged, state = benchmark.working_files()
        self.assertTrue(state["modified"])
        benchmark.git("add", "web")
        self.assertEqual(benchmark.working_files()[1], staged)
        scene.write_bytes(b"new\r\n")
        local = benchmark.working_files()[1]
        extra = scene.with_name("extra.js")
        extra.write_bytes(b"extra")
        added = benchmark.working_files()[1]
        self.assertEqual(benchmark.working_files()[2]["files"], 2)
        scene.unlink()
        deleted = benchmark.working_files()[1]
        self.assertEqual(len({base, staged, local, added, deleted}), 5)
        self.assertEqual(benchmark.git("show", ":web/scene.js").replace(b"\r\n", b"\n"), b"two\n")
        extra.unlink()
        scene.write_bytes(b"one\r\n")
        self.assertEqual(benchmark.working_files()[1], base)
        benchmark.git("update-index", "--assume-unchanged", "web/scene.js")
        with self.assertRaisesRegex(ValueError, "assume-unchanged"):
            benchmark.working_files()

    def test_cli_defaults_current_and_keeps_pinned_recipes(self):
        for options, version, mode in [
            ("quick", 4, "quick"), ("quick --workload journey --ready", 4, "quick"),
            ("compare", 4, "quick"), ("full", 4, "full"), ("calibration", 2, "calibration"),
            ("quick --historical", 2, "quick"), ("compare --historical --ready", 3, "compare")
        ]:
            with self.subTest(options=options), patch.object(sys, "argv", ["benchmark", "run", *options.split()]), \
                    patch.object(benchmark, "run") as run:
                benchmark.main()
                spec = run.call_args.args[2]
                self.assertEqual((spec["version"], spec["mode"]), (version, mode))
                if version == 4:
                    self.assertNotIn("fixed", spec)
                    self.assertNotIn("candidate", spec)
                    self.assertEqual(len(modes.plan(spec, "abc")), 12 if mode == "full" else 2)

    def make(self, session, *, issue=False, previous=None, focus=False):
        m = dict(created=session, lifecycle="shared-world", mode="software", cache=evidence.CACHE_DIGEST,
                 driver=dict(head="c"*40, modified=[], files={k:"a"*64 for k in evidence.WORKING_DRIVER}),
                 elapsedMs=20000, preflightMs=10, worldReadyMs=100,
                 setupMs=dict(preflight=10, staticWorld=40, parseDumps=20, pluginImportsAndBinding=10, other=20),
                 inputs=dict(files=2, modified=True), previous=previous)
        modes.configure(m, self.spec)
        m["runtime"] = m["verifiedRuntime"] = analysis.digest(session)
        m["plan"] = modes.plan(self.spec, m["runtime"])
        slots = m["plan"] * (2 if focus else 1)
        for i, row in enumerate(slots):
            m["visits"].append(dict(row, status="recorded", elapsedMs=2000, attempt=1 + i//2,
                                    issues=["bad"] if issue and i == 1 else [], lost=focus and i == 1))
        dest = self.root / ("benchmark-work-quick-edit-" + session)
        return evidence.pack(dest, m)

    def sample(self, bundle, manifest, item, index, ref, paths):
        self.assertEqual(paths, evidence.WORKING_DRIVER)
        v = read_sample(bundle, manifest, item, index, ref, paths)
        v.update(origin=100*int(manifest["created"]) + index)
        return v

    def test_automatic_and_explicit_replay_skip_failed_and_exclude_focus(self):
        with patch.object(modes, "read_visit", self.sample):
            self.assertIsNone(working.previous(self.root, self.spec))
            with self.assertRaisesRegex(ValueError, "No previous"):
                working.previous(self.root, self.spec, required=True)
            first = self.make("1", focus=True)
            failed = self.make("2", issue=True)
            before = working.previous(self.root, self.spec)
            self.assertEqual(before["session"], "1")
            self.assertEqual(before["metrics"]["proxyMs"], 3.5)
            with self.assertRaises(ValueError):
                working.previous(self.root, self.spec, failed)
            second = self.make("3", previous=before)
            reports = [evidence.replay(p) for p in [first, second]]
            delta = analysis.compare(reports)
            self.assertFalse(delta["sameRuntime"])
            self.assertEqual(delta["changes"]["proxyMs"]["change"], -2)
            self.assertEqual(delta, reports[1]["summary"]["comparison"])
            self.assertFalse(reports[1]["summary"]["fixedCandidate"])
            self.assertEqual(working.previous(self.root, self.spec, first), before)
            with self.assertRaisesRegex(ValueError, "Repeated"):
                analysis.compare(reports[:1] * 2)
            with self.assertRaisesRegex(ValueError, "Different workload"):
                working.previous(self.root, modes.recipe("full", working=True), first)
            for key in ("conditions", "schedule", "driver"):
                with patch.dict(reports[1]["working"], {key: "other"}), self.assertRaisesRegex(ValueError, key):
                    analysis.compare(reports)
            with self.assertRaises(ValueError):
                analysis.compare([reports[0], dict(series="historical")])
            with ZipFile(second) as z, ZipFile(self.root / "bad.zip", "w") as changed:
                for name in z.namelist():
                    data = z.read(name)
                    if name == "manifest.json":
                        data = json.dumps(dict(json.loads(data), verifiedRuntime="b"*64))
                    changed.writestr(name, data)
            with self.assertRaisesRegex(ValueError, "Unverified"):
                evidence.replay(self.root / "bad.zip")

    def test_mid_run_file_change_invalidates_capture_and_keeps_partial(self):
        async def capture(cache, folder, manifest, files, started):
            manifest.update(elapsedMs=123, worldReadyMs=42)
            manifest["driver"] = dict(head="a"*40, modified=[], files={})
            manifest["inputs"] = dict(files=1, modified=True)
            manifest["runtime"] = "b"*64
            manifest["plan"] = modes.plan(manifest["request"], manifest["runtime"])

        with (patch("config.LOGS_DIR", self.root), patch("tools.verify.browser_slot") as lock,
              patch.object(benchmark, "preflight", return_value={}),
              patch("tools.benchmark_capture.capture", capture),
              patch.object(benchmark, "working_files", return_value=({}, "c"*64, dict(files=1, modified=True)))):
            self.assertEqual(benchmark.run(None, "quick"), 1)
        lock.return_value.__exit__.assert_called_once()
        path, = self.root.glob("*.zip")
        partial = evidence.replay(path)
        self.assertEqual(partial["summary"]["failure"]["phase"], "checkout")
        self.assertFalse(partial["working"]["metrics"])
        self.assertIsNone(working.previous(self.root, self.spec))

    def test_compare_missing_prior_stops_before_world_setup(self):
        with (patch("config.LOGS_DIR", self.root), patch("tools.verify.browser_slot"),
              patch.object(benchmark, "preflight") as preflight):
            self.assertEqual(benchmark.run(None, "compare"), 1)
        preflight.assert_not_called()
        path, = self.root.glob("*.zip")
        partial = evidence.replay(path)
        self.assertEqual(partial["summary"]["failure"]["phase"], "preflight")
        self.assertFalse(partial["working"]["metrics"])
