"""Exercise the benchmark schedule, focus gates, interruption and archive boundaries."""

import asyncio
from contextlib import asynccontextmanager, redirect_stdout
import gc
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from tools import benchmark, benchmark_analysis as analysis, benchmark_capture as capture
from tools import benchmark_evidence as evidence, benchmark_modes as modes
from tools.scene_browser import Page


def control(mode="quick", workload=None, pause=0):
    manifest = dict(created="session", runtime=evidence.TREE_DIGEST, lifecycle="shared-world",
                    mode="software", elapsedMs=100000, worldReadyMs=100)
    modes.configure(manifest, modes.recipe(mode, workload, pause))
    return manifest


def read_sample(bundle, manifest, item, index, reference, paths):
    return dict(item, slot=index, origin=index, focusLost=item.get("lost", False),
                flags=item.get("issues", []), callbackPeriodMs=16, handlerToEligibleMs=8, taskMsPerSecond=9,
                heapBytes=55, editTaskMs=11, travelSpanMs=16000, proxyMs=index, settledP99Ms=25, journeyMaxMs=100)


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))

    def test_schedule_and_frozen_controls(self):
        for mode, count, arms in (("quick", 1, "FB"), ("compare", 6, "FB"),
                                  ("full", 6, "FB"), ("calibration", 6, "XFBD")):
            manifest = control(mode)
            spec = manifest["request"]
            self.assertEqual(spec["windowsSeconds"], [3, 10])
            self.assertEqual(spec["workload"], "journey" if mode in ("full", "calibration") else "edit")
            self.assertEqual(spec["fixed"], spec["accepted"])
            self.assertFalse(spec["runtimeDiff"])
            self.assertEqual(len(manifest["plan"]), count * len(arms))
            self.assertEqual("".join(v["arm"] for v in manifest["plan"]),
                             "".join(arms if i % 2 == 0 else arms[::-1] for i in range(count)))
        self.assertEqual(control("calibration")["plan"], analysis.schedule())
        for args in (("full", "edit"), ("quick", "edit", 10), ("compare", "other"),
                     ("compare", None, -1), ("calibration", "journey", 301)):
            with self.assertRaises(ValueError):
                control(*args)

    async def simulate(self, manifest, *, losses=(), errors=(), interrupt=None):
        async def visit(server, cache, folder, root, m, files, index, item):
            item.update(status="running", elapsedMs=2000, lost=index in losses)
            if index == interrupt:
                item["status"] = "interrupted"
                raise KeyboardInterrupt
            item.update(status="recorded", issues=["stale draw"] if index in errors else [])

        with patch.object(capture, "visit", visit), patch.object(modes, "read_visit", read_sample):
            try:
                await capture.run_groups(None, None, self.root, None, manifest, {}, 0)
            except KeyboardInterrupt:
                manifest["failure"] = dict(phase=manifest.pop("phase"), type="KeyboardInterrupt")
            path = evidence.pack(self.root / f"run-{len(list(self.root.iterdir()))}", manifest)
            return evidence.replay(path)

    def validation(self, runtime="a"*64):
        manifest = control()
        modes.configure(manifest, modes.validation())
        manifest.update(runtime=runtime, verifiedRuntime=runtime, plan=modes.plan(manifest["request"], runtime),
                        driver=dict(head="b"*40, modified=[], files={}), preflightMs=5,
                        setupMs=dict(preflight=5, staticWorld=60, parseDumps=10, pluginImportsAndBinding=20, other=5))
        return manifest

    def test_validation_shared_endpoints_reversed_order_and_one_world(self):
        manifest = self.validation()
        report = asyncio.run(self.simulate(manifest))
        visits = report["visits"]
        self.assertEqual("".join(v["arm"] for v in visits), "CJXEDDEXJC")
        self.assertEqual([(v["observer"], v["workload"], v["ready"]) for v in visits[:5]],
                         [("minimal", "journey", False), ("minimal", "journey", True),
                          ("external", "edit", True), ("minimal", "edit", True), ("detailed", "edit", True)])
        self.assertEqual({v["reference"] for v in visits}, {manifest["runtime"]})
        self.assertNotIn("working", report)
        self.assertNotIn("fixed", manifest["request"])
        self.assertFalse(report["summary"]["fixedCandidate"])
        self.assertIsNone(report["summary"]["primaryMs"])
        self.assertTrue(report["complete"])
        changes = report["comparisons"]
        self.assertEqual(changes["editMinusFixed"]["proxyMs"]["raw"][0], [1, 1, 4, 3, 300])
        self.assertEqual(changes["editMinusJourney"]["proxyMs"]["raw"][1][:4], [2, 9, 7, -2])
        self.assertEqual(changes["readyMinusFixed"]["proxyMs"]["change"]["median"], 0)
        self.assertIn("travelSpanMs", changes["readyMinusFixed"])
        for label in ("editMinusFixed", "editMinusJourney"):
            self.assertTrue({"journeyMaxMs", "travelSpanMs", "elapsedMs"}.isdisjoint(changes[label]))
        self.assertNotIn("proxyMs", changes["minimalCost"])
        self.assertEqual(changes["detailCost"]["proxyMs"]["byOrder"]["D"]["median"], -1)
        pooled = analysis.compare([report])
        self.assertEqual(pooled["conclusion"], "inconclusive")
        self.assertEqual(pooled["costs"]["minimalCost.heapBytes"]["worlds"], [0])
        self.assertIsNone(pooled["costs"]["detailCost.proxyMs"]["interval95"])
        other = asyncio.run(self.simulate(self.validation("c"*64)))
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            analysis.compare([report, other])
        with self.assertRaisesRegex(ValueError, "Repeated world"):
            analysis.compare([report, report])

    def test_validation_restarts_whole_block_and_keeps_failures(self):
        report = asyncio.run(self.simulate(self.validation(), losses=[4]))
        self.assertEqual("".join(v["arm"] for v in report["visits"]), "CJXECJXEDDEXJC")
        self.assertEqual(report["summary"]["excludedAttempts"][0]["slot"], 4)
        self.assertEqual(report["comparisons"]["readyMinusFixed"]["proxyMs"]["raw"][0][:3], [1, 5, 6])
        failed = asyncio.run(self.simulate(self.validation(), losses=[4], errors=[4]))
        self.assertEqual(failed["summary"]["excludedBlocks"], [1, 2])
        self.assertEqual(failed["summary"]["flags"], {"4": ["stale draw"]})
        self.assertEqual(len(failed["visits"]), 4)
        self.assertFalse(failed["comparisons"]["readyMinusFixed"]["proxyMs"]["raw"])
        interrupted = asyncio.run(self.simulate(self.validation(), interrupt=7))
        self.assertFalse(interrupted["complete"])
        self.assertEqual(interrupted["summary"]["excludedBlocks"], [2])
        with self.assertRaisesRegex(ValueError, "partial"):
            analysis.compare([interrupted])

    def test_validation_contract_and_input_drift(self):
        m = self.validation()
        self.assertEqual(m["request"]["budgetSeconds"], 20 * 180)
        self.assertEqual(m["request"]["windowsSeconds"], [3, 10])
        for change in (dict(ready=True), dict(observer="external"), dict(workload="edit")):
            with patch.dict(m["plan"][0], change), self.assertRaisesRegex(ValueError, "schedule"):
                modes.Sequence(m)
        with patch.dict(m, verifiedRuntime="c"*64), self.assertRaisesRegex(ValueError, "Unverified"):
            asyncio.run(self.simulate(m))

    def test_validation_partial_preflight_is_separate_from_working_history(self):
        with (patch("config.LOGS_DIR", self.root), patch("tools.verify.browser_slot"),
              patch.object(benchmark, "preflight", side_effect=ValueError("cache")),
              patch("tools.benchmark_working.previous") as previous):
            self.assertEqual(benchmark.run(None, "validate"), 1)
        previous.assert_not_called()
        path, = self.root.glob("benchmark-B2C-*.zip")
        report = evidence.replay(path)
        self.assertEqual(report["summary"]["failure"]["phase"], "preflight")
        self.assertFalse(report["complete"])
        self.assertFalse(list(self.root.glob("benchmark-work-*.zip")))

    def test_all_modes_and_quick_never_selects_a_baseline(self):
        for mode in modes.MODES:
            report = asyncio.run(self.simulate(control(mode)))
            self.assertTrue(report["complete"])
            self.assertFalse(report["summary"]["fixedCandidate"])
            self.assertEqual(report["summary"]["conclusion"], "inconclusive")
            self.assertEqual(len(report["comparisons"]), 3 if mode == "calibration" else 1)
            with self.assertRaises(ValueError):
                analysis.compare([report])

    def test_focus_rewinds_only_current_pair_and_preserves_all_attempts(self):
        m = control("compare")
        report = asyncio.run(self.simulate(m, losses=[4]))
        self.assertTrue(report["complete"])
        self.assertEqual([v["arm"] for v in report["visits"][:6]], list("FBBFBF"))
        self.assertEqual([v["attempt"] for v in report["visits"][:6]], [1, 1, 1, 1, 2, 2])
        self.assertEqual(report["summary"]["timing"]["retryMs"], 4000)
        self.assertEqual(report["summary"]["excludedAttempts"][0]["slot"], 4)
        rows = report["comparisons"]["unchanged"]["proxyMs"]["raw"]
        self.assertEqual(len(rows), 6)
        self.assertEqual([row[:3] for row in rows[:2]], [[1, 1, 2], [2, 6, 5]])
        for changes in (dict(lost=False), dict(issues=["application error"]), dict(attempt=2)):
            with patch.dict(m["visits"][3], changes), patch.object(modes, "read_visit", read_sample):
                with self.assertRaises(ValueError):
                    modes.analyse_modes(None, m)

    def test_calibration_restarts_from_first_arm_and_exhaustion_stops(self):
        m = control("calibration", "edit")
        report = asyncio.run(self.simulate(m, losses=[7, 11]))
        self.assertFalse(report["complete"])
        self.assertEqual(report["summary"]["validBlocks"], [1])
        self.assertEqual(report["summary"]["stop"], "retry budget exhausted")
        self.assertEqual("".join(r["arm"] for r in report["visits"]), "XFBDDBFDBFX")
        exhausted = asyncio.run(self.simulate(control("full"), losses=[1, 4, 7]))
        self.assertEqual(exhausted["summary"]["validBlocks"], [1, 2])
        self.assertEqual(len(exhausted["visits"]), 7)

    def test_failure_cannot_be_retried_even_with_blur(self):
        for losses in ([], [2]):
            report = asyncio.run(self.simulate(control(), losses=losses, errors=[2]))
            self.assertEqual(report["summary"]["stop"], "failed checks")
            self.assertEqual(report["summary"]["flags"], {"2": ["stale draw"]})
            self.assertFalse(report["complete"])
            self.assertEqual(len(report["visits"]), 2)
            self.assertFalse(report["comparisons"]["unchanged"]["proxyMs"]["raw"])

    def test_interruption_in_retry_or_between_pairs(self):
        report = asyncio.run(self.simulate(control("compare"), losses=[4], interrupt=5))
        self.assertEqual(report["summary"]["failure"]["phase"], "retry")
        self.assertEqual(report["summary"]["validBlocks"], [1])
        self.assertEqual(report["visits"][-1]["status"], "interrupted")
        with patch("asyncio.sleep", side_effect=KeyboardInterrupt):
            paused = asyncio.run(self.simulate(control("compare", pause=2)))
        self.assertFalse(paused["complete"])
        self.assertEqual(paused["summary"]["validBlocks"], [1])
        self.assertEqual(paused["summary"]["failure"]["phase"], "scheduled pause")

    def test_completed_pauses_and_compatible_independent_worlds(self):
        m = control("compare", pause=1)
        m["driver"] = dict(head="c" * 40, modified=[], files={})

        clock = 0

        async def pause(seconds):
            nonlocal clock
            clock += seconds

        with patch.object(capture, "monotonic", lambda: clock), patch("asyncio.sleep", pause):
            report = asyncio.run(self.simulate(m))
        self.assertEqual(report["summary"]["timing"]["betweenGroupsMs"], 5000)
        self.assertTrue(report["summary"]["comparable"])
        independent = dict(report, session="other", sample="new")
        self.assertTrue(analysis.compare([report, independent])["complete"])
        for other in (report, dict(independent, series="different")):
            with self.assertRaises(ValueError):
                analysis.compare([report, other])
        m["pauses"].pop()
        with patch.object(modes, "read_visit", read_sample), self.assertRaisesRegex(ValueError, "pause"):
            modes.analyse_modes(None, m)

    def test_ready_keeps_focus_and_failure_rules_and_separate_series(self):
        original = asyncio.run(self.simulate(control()))

        def ready():
            m = control()
            modes.configure(m, modes.recipe("quick", ready=True))
            m.update(preflightMs=5, setupMs=dict(preflight=5, staticWorld=60, parseDumps=10,
                                                pluginImportsAndBinding=20, other=5))
            return m

        result = asyncio.run(self.simulate(ready(), losses=[2]))
        self.assertTrue(result["complete"])
        self.assertEqual([item["attempt"] for item in result["visits"]], [1, 1, 2, 2])
        self.assertNotEqual(result["series"], original["series"])
        failed = asyncio.run(self.simulate(ready(), losses=[1], errors=[1]))
        self.assertEqual(failed["summary"]["stop"], "failed checks")
        self.assertEqual(len(failed["visits"]), 1)
        self.assertFalse(failed["complete"])

    def test_recovery_timeout_closes_world_and_replays_partial_once(self):
        roots = []
        thresholds = gc.get_threshold()

        @asynccontextmanager
        async def local_world(cache, root):
            roots.append(root)
            yield SimpleNamespace(tick=1), 1, 2

        async def timeout(game, port, modulus, cache, out, info, temp, **kwargs):
            info["focus"]["pauses"].append(dict(at=42, recovered=False, elapsedMs=1))
            raise TimeoutError("focus lost")

        with (patch("config.LOGS_DIR", self.root), patch("tools.verify.browser_slot") as lock,
              patch.object(benchmark, "preflight", return_value={}),
              patch.object(capture.scene_probe, "local_world", local_world),
              patch.object(capture, "fixture", return_value={}),
              patch.object(capture.scene_probe, "visits", timeout)):
            self.assertEqual(benchmark.run(None, "quick"), 1)
        lock.return_value.__exit__.assert_called_once()
        self.assertEqual(gc.get_threshold(), thresholds)
        root, = roots
        self.assertFalse(root.exists())
        path, = self.root.glob("*.zip")
        report = evidence.replay(path)
        self.assertEqual(report["summary"]["failure"], dict(phase="capture", type="TimeoutError"))
        self.assertFalse(report["complete"])
        self.assertEqual(report["summary"]["timing"]["focusPauseMs"], 1)
        visit, = report["visits"]
        self.assertEqual(visit["status"], "failed")

    def test_preflight_partial_and_contract_drift(self):
        with (patch("config.LOGS_DIR", self.root), patch("tools.verify.browser_slot") as lock,
              patch.object(benchmark, "preflight", side_effect=ValueError("different tree"))):
            self.assertEqual(benchmark.run(None, "quick", modes.recipe("quick")), 1)
        lock.return_value.__exit__.assert_called_once()
        path, = self.root.glob("*.zip")
        report = evidence.replay(path)
        self.assertEqual(report["summary"]["failure"]["phase"], "preflight")
        self.assertFalse(report["complete"])
        m = control()
        for field, value in (("windowsSeconds", [1, 1]), ("candidate", "other"), ("retries", 99)):
            with patch.dict(m["request"], {field: value}), self.assertRaises(ValueError):
                modes.analyse_modes(None, m)


class FocusTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.focus = dict(seen=0, pauses=[], timeoutSeconds=60, stableMs=1000)
        self.page = Page(None, dict(focus=self.focus))
        self.loss = [[10, "blur", False, False]]
        self.back = self.loss + [[15, "focus", False, True]]

    async def test_short_loss_and_flapping_require_continuous_stability(self):
        self.page.evaluate = AsyncMock(side_effect=[
            [20, False, True, self.back], [21, False, True, self.back],
            [500, True, False, self.back], [1200, False, True, self.back],
            [1500, False, True, self.back], [2201, False, True, self.back],
            [2250, False, True, self.back]])
        with patch("asyncio.sleep", new_callable=AsyncMock):
            await self.page.check_focus()
            await self.page.check_focus(final=True)
        pause, = self.focus["pauses"]
        self.assertTrue(pause["recovered"])
        self.assertEqual(pause["stableFrom"], 1200)
        pause["elapsedMs"] = 2200
        v = dict(focus=self.focus, observed=dict(focusLog=self.back, currentFocus=True), checks={})
        self.assertTrue(modes.verify_focus(v, self.page.record, modes.recipe("quick")))
        for change in (dict(until=1300), dict(recovered=False), dict(history=[])):
            with patch.dict(pause, change), self.assertRaises(ValueError):
                modes.verify_focus(v, self.page.record, modes.recipe("quick"))

    async def test_timeout_and_cancellation_never_send_input(self):
        self.page.evaluate = AsyncMock(return_value=[10, False, False, self.loss])
        self.page.call = AsyncMock()
        for cause in (TimeoutError, asyncio.CancelledError):
            with patch("asyncio.sleep", side_effect=cause), self.assertRaises(cause):
                await self.page.mouse(100, 200, "left")
            self.assertFalse(self.focus["pauses"][-1]["recovered"])
            self.assertIn("elapsedMs", self.focus["pauses"][-1])
        self.page.call.assert_not_called()
