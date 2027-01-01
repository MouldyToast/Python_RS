"""Independent raw controls for B2. No live performance assertions in discovery."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from tools import benchmark_analysis as analysis, benchmark_evidence as evidence
from tools import benchmark_observer as observer, benchmark_stats as stats


class Arithmetic(unittest.TestCase):
    def test_paired_hand_controls_and_zero_reference(self):
        a = stats.pairs([(1, 200, 170), (2, 0, 1)])
        self.assertEqual(a["raw"], [[1, 200, 170, -30, -15], [2, 0, 1, 1, None]])
        self.assertEqual(stats.pairs([(1, 250, 170)])["raw"][0][3:], [-80, -32])
        self.assertIsNone(stats.pairs([(1, 20, 24)], rate=True)["percent"])
        # Historical forced-order comparisons. Never enter an unchanged-runtime pool.
        data = stats.pairs([(3, 3025, 3562), (4, 2965, 3640), (5, 3069, 3651)])
        self.assertEqual(data["change"], dict(n=3, median=582, iqr=69, low=537, high=675))
        self.assertAlmostEqual(data["percent"]["median"], 18.96, places=2)

    def test_half_open_straddling_draw_and_masked_gap(self):
        rows = [dict(t=t, state=s, spacing=gap, wall=2) for t, s, gap in [
            (0, "draw", None), (1, "draw", 1), (2, "paced", None), (3, "masked", None),
            (5, "held", None), (6, "draw", 5), (7, "draw", 1), (8, "draw", 1)]]
        observed = stats.window(rows, 1, 8, 2)
        self.assertEqual(observed["callbacks"], 6)
        self.assertEqual(observed["draws"], 3)
        self.assertEqual(observed["overRefresh"], [1, 1])
        self.assertEqual(observed["spacing"], dict(n=2, p50=1, p95=5, p99=5, maximum=5))
        self.assertEqual([observed[k] for k in ("paced", "held", "masked")], [1] * 3)
        self.assertEqual(stats.ranks(range(1, 101))["p99"], 99)
        self.assertIsNone(stats.ranks([]))

    def test_sign_bounds_ties_and_regressions(self):
        self.assertIsNone(stats.median_interval([1] * 5))
        self.assertEqual(stats.median_interval(list(range(6))), [0, 5])
        self.assertIsNone(stats.median_interval([1] * 6, 2))
        self.assertEqual(stats.median_interval(list(range(10))), [1, 8])
        plan = dict(planned=16, margins=dict(primary=0, p99=5, fixed=2), benefit=10,
                    correct=True, calibrated=True, user_visible=True)
        rows = [dict(primary=0, p99=0, fixed=0) for _ in range(16)]
        self.assertEqual(stats.decision(rows, **plan), "inconclusive")
        for row in rows:
            row.update(primary=-11)
        self.assertEqual(stats.decision(rows, **plan), "improved")
        for field, value in (("calibrated", False), ("planned", 20), ("benefit", None)):
            self.assertEqual(stats.decision(rows, **{**plan, field: value}), "inconclusive")
        self.assertEqual(stats.decision(rows, **{**plan, "correct": False}), "regression")
        # Faster median, only the two slowest frames cross the guard.
        slow = stats.ranks([4] * 98 + [25, 26])
        old = stats.ranks([5] * 100)
        self.assertLess(slow["p50"], old["p50"])
        for row in rows:
            row.update(p99=slow["p99"] - old["p99"])
        self.assertEqual(stats.decision(rows, **plan), "regression")
        self.assertEqual(stats.decision([{**row, "p99": 0, "fixed": 3} for row in rows], **plan), "regression")

    def test_asymmetric_exchanges_and_drift(self):
        before = [[t, t + 102, t + 5] for t in range(5)]
        after = [[t, t + 105, t + 4] for t in range(20, 25)]
        result = analysis.alignment(before, after, 0)
        self.assertEqual(result["offsetMs"], [[97, 102], [101, 105]])
        self.assertEqual(result["driftMs"], [-1, 8])
        before[-1][1] += 12
        for bad in (before, before[:3]):
            with self.assertRaises(ValueError):
                analysis.alignment(bad, after, 0)


class CaptureChecks(unittest.TestCase):
    def series(self):
        rows = [[i, t, t + 1, t + 2, "draw", 1 if t < 14000 else 2, i]
                for i, t in enumerate(range(0, 15000, 100), 1)]
        timing = dict(rows=rows, started=len(rows), finished=len(rows), endMs=15000,
                      changes=[[1, 25, 25, 23, 0]], decodes=[[10, 2732, 0, 10, 0, 31], [13200, 2732, 0, 10, 0, 31],
                                                     [13502, 1187, 0, 10, 2, 31]])
        return dict(timing=timing, packets=[None, None, [13500]], cadence=list(range(32)),
                    observed=dict(events=[[13503, "decoded", 1187]]),
                    checks={k: dict(t=t) for k, t in zip(("first", "early", "settled", "duplicate"), (0, 3000, 13000, 13100))})

    def measure(self, v):
        result = dict(callbackPeriodMs=analysis.cadence(v), serials=[1, 1, 2], replacementFrame=141,
                      clock={k: dict(envelopeMs=[0, 0]) for k in ("page", "cdp")})
        analysis.frames(v, result)
        return result

    def test_known_delay_same_clock_and_uncertainty(self):
        v = self.series()
        result = self.measure(v)
        self.assertEqual(result["proxyMs"], 500)
        self.assertEqual(result["wireToDecodeBoundsMs"], [1.5, 2.5])
        v["timing"]["rows"][140][3] += 35
        self.assertEqual(self.measure(v)["proxyMs"], 535)
        v["packets"][2][0] += 3
        self.assertIsNone(self.measure(v)["wireToDecodeBoundsMs"])

    def test_validation_preserves_observation_and_each_travel_leg(self):
        times = dict(first=0, early=3000, settled=13000, postClick=20000, duplicate=21600,
                     replacement=22800, deleted=25000)
        for ready, leg in ((False, 8000), (True, 3000)):
            times.update({"travel-away": 25000 + leg, "travel-view": 25000 + 2*leg})
            v = dict(workload="journey", checks={k: dict(t=t) for k, t in times.items()},
                     observed=dict(events=[[22000, "draw", [2]], [23000, "draw", [3]]]))
            result = dict(ready=ready)
            analysis.validate_windows(v, result)
            self.assertEqual(result["travelSpanMs"], 2*leg)
            for key in ("early", "settled", "duplicate", "replacement", "deleted", "travel-away", "travel-view"):
                with (self.subTest(key=key), patch.dict(v["checks"][key], t=times[key]-2),
                      self.assertRaises(ValueError)):
                    analysis.validate_windows(v, result)

    def test_controlled_changes_from_raw_rows_to_guarded_decision(self):
        # Constructed independent costs for the decision rule only. Real captures lack a primary.
        plan = dict(planned=16, margins=dict(primary=0, p99=5, fixed=2), benefit=10,
                    correct=True, calibrated=True, user_visible=True)

        def trial(delta, *, tail=False, **options):
            costs = []
            for i in range(plan["planned"]):
                v = self.series()
                reference = self.measure(v)
                jitter = i % 5 - 2
                # Move the complete submission callback without changing decode or earlier frames.
                row = v["timing"]["rows"][140]
                for k in (1, 2, 3):
                    row[k] += delta + jitter
                if tail:
                    for k in (1, 2, 3):
                        v["timing"]["rows"][60][k] += 30
                candidate = self.measure(v)
                change = candidate["proxyMs"] - reference["proxyMs"]
                self.assertEqual(change, delta + jitter)
                costs.append(dict(primary=change, fixed=change,
                                  p99=candidate["settled"]["spacing"]["p99"] - reference["settled"]["spacing"]["p99"]))
            return stats.decision(costs, **(plan | options))

        self.assertEqual(trial(0), "inconclusive")
        self.assertEqual(trial(-10), "inconclusive")
        self.assertEqual(trial(-35), "improved")
        self.assertEqual(trial(-35, user_visible=False), "local gain only")
        self.assertEqual(trial(35), "regression")
        self.assertEqual(trial(-35, tail=True), "regression")
        self.assertEqual(trial(-35, correct=False), "regression")
        self.assertEqual(trial(-35, calibrated=False), "inconclusive")

    def test_missing_event_stale_serial_wrong_grid_or_lod(self):
        for change in (lambda t: t["rows"].pop(), lambda t: t["rows"][10].__setitem__(0, 1),
                       lambda t: t["changes"].append([20, 90, 25, 23, 0]),
                       lambda t: t["changes"].append([20, 25, 25, 88, 0]),
                       lambda t: t["decodes"].pop(), lambda t: t["rows"][140].__setitem__(5, 1),
                       lambda t: t["rows"][148].__setitem__(5, 1)):
            v = self.series()
            change(v["timing"])
            with self.assertRaises(ValueError):
                self.measure(v)

    def test_response_hooks_fail_closed(self):
        path = "/game/render/Renderer.js"
        text = (Path("web") / path[1:]).read_text()
        self.assertIn("b2.end(time, b2.state)", observer.instrument(path, text))
        for stale in (text + text, text.replace("render(time);", "")):
            with self.assertRaisesRegex(ValueError, "Stale"):
                observer.instrument(path, stale)
        with self.assertRaises(ValueError):
            observer.collector("")

    def test_worker_terminals_do_not_hide_loss(self):
        trace = [dict(type="request", id=1), dict(type="queue", id=2, parent=1),
                 dict(type="send", id=2, parent=1, op="map", worker=0, message=14),
                 dict(type="terminal", id=1, reason="aborted"),
                 dict(type="reply", id=2, parent=1, op="map", worker=0, message=14, sent=3, received=2)]
        self.assertEqual(analysis.jobs(trace)["reply"], 1)
        for bad in (trace[:-1], trace[:2] + [trace[3], trace[2], trace[4]],
                    trace[:-1] + [dict(trace[-1], worker=1)], trace[:-1] + [dict(trace[-1], type="workerEnd")]):
            with self.assertRaises(ValueError):
                analysis.jobs(bad)

    def test_report_reconstruction_coverage_and_order(self):
        plan = analysis.schedule()
        self.assertEqual(Counter(v["arm"] for v in plan), dict.fromkeys("XFBD", 6))
        for i in range(0, 24, 8):
            self.assertEqual([v["arm"] for v in plan[i:i + 4]], [v["arm"] for v in reversed(plan[i + 4:i + 8])])
        manifest = dict(schema=3, recipe="healthy-edit-b2", mode="software", runtime=evidence.TREE_DIGEST,
                        lifecycle="shared-world", visits=plan, request=analysis.request(), created="1")
        root = Path(self.enterContext(TemporaryDirectory()))
        path = evidence.pack(root / "partial", manifest)
        result = evidence.replay(path)
        self.assertFalse(result["summary"]["fixedCandidate"])
        self.assertEqual(result["summary"]["excludedBlocks"], list(range(1, 7)))
        with zipfile.ZipFile(path) as bundle:
            self.assertEqual(result, json.loads(bundle.read("report.json")))
            plan[0], plan[1] = plan[1], plan[0]
            with self.assertRaisesRegex(ValueError, "Schedule"):
                analysis.analyse(bundle, manifest)

    def test_closed_schedule_retains_bad_pair_and_blocks_false_wins(self):
        def read(bundle, manifest, item, index, reference, result):
            result.update(handlerToEligibleMs=10, taskMsPerSecond=15, heapBytes=1000, editTaskMs=40,
                          origin=index, callbackPeriodMs=16, proxyMs=10,
                          settled=dict(spacing=dict(p99=5)), journey=dict(spacing=dict(maximum=50)))
            if item.get("invalid"):
                result["flags"].append("wrong output")
        schedule = analysis.schedule()
        for v in schedule:
            v.update(status="recorded")
        driver = dict(head="a" * 40, modified=[], files=dict.fromkeys(evidence.DRIVER, "d" * 64))
        manifest = dict(recipe="healthy-edit-b2", mode="software", lifecycle="shared-world",
                        visits=schedule, request=analysis.request(), created="1", driver=driver,
                        cache=evidence.CACHE_DIGEST, preflightMs=1, worldReadyMs=2)
        with patch.object(analysis, "visit_result", read):
            report = analysis.analyse(None, manifest)
            self.assertTrue(report["summary"]["fixedCandidate"])
            result = report["comparisons"]["unchanged"]["proxyMs"]
            self.assertEqual(result["change"]["median"], 0)
            self.assertEqual([o["n"] for o in result["byOrder"].values()], [3, 3])
            with patch.dict(driver, modified=["preview"]):
                self.assertFalse(analysis.analyse(None, manifest)["summary"]["fixedCandidate"])
            schedule[1]["invalid"] = True
            failed = analysis.analyse(None, manifest)
            self.assertFalse(failed["complete"])
            self.assertEqual(failed["summary"]["excludedBlocks"], [1])
            self.assertEqual(len(failed["visits"]), 24)
            self.assertEqual(len(failed["comparisons"]["unchanged"]["proxyMs"]["raw"]), 5)
        for other in (failed, report, dict(report, session="2"), dict(report, series="different"), {}):
            with self.assertRaises(ValueError):
                analysis.compare([report, other])
        worlds = [dict(report, session=str(i), sample=str(i)) for i in range(16)]
        self.assertEqual(analysis.compare(worlds)["conclusion"], "inconclusive")
        self.assertIsNone(analysis.compare([report])["costs"]["unchanged.proxyMs"]["interval95"])
        result["change"]["median"] = 20
        self.assertEqual(analysis.compare(worlds)["costs"]["unchanged.proxyMs"]["shift"], "higher")

    def test_after_abort_and_active_failure_differ(self):
        trace = [dict(type="request", id=1), dict(type="queue", id=2, parent=1),
               dict(type="send", id=2, parent=1, op="map", worker=0, message=1),
               dict(type="terminal", id=1, reason="aborted"),
               dict(type="reply", id=2, parent=1, op="map", worker=0, message=1,
                    received=100, sent=200, late=True, failed=True)]
        self.assertEqual(analysis.jobs(trace)["failedAfterAbort"], 1)
        trace[3]["reason"] = "ready"
        with self.assertRaisesRegex(ValueError, "Failed active"):
            analysis.jobs(trace)

    def test_missing_or_reordered_collector_events(self):
        final = dict(seq=1, queued=0, dropped=0, emitted=2, frames=0)
        page = dict(final=True, batches=1, frames=[], trace=[dict(sequence=1), dict(sequence=2)],
                    counts=dict(frame=0, traced=2, transitions=0), transitions=[], dropped=0, lostFrames=0,
                    lostTrace=0, lostTransitions=0, openHold=False, openJobs=0, openRequests=0)
        for field in ("dropped", "seq", "queued", "emitted"):
            with patch.dict(final, {field: 3}), self.assertRaises(ValueError):
                analysis.detailed(page, dict(final=final), {})
        page["trace"].reverse()
        with self.assertRaisesRegex(ValueError, "order drift"):
            analysis.detailed(page, dict(final=final), {})

    def test_replay_recomputes_report_even_with_rewritten_checksum(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        manifest = dict(schema=3, recipe="healthy-edit-b2", mode="software", runtime=evidence.TREE_DIGEST,
                      lifecycle="shared-world", visits=analysis.schedule(), request=analysis.request(), created="1")
        path = evidence.pack(root / "bad", manifest)
        with zipfile.ZipFile(path) as source:
            report = json.loads(source.read("report.json"))
        report["summary"]["fixedCandidate"] = True
        body = json.dumps(report).encode()
        manifest["members"]["report.json"] = evidence.sha256(body).hexdigest()
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("report.json", body)
            archive.writestr("manifest.json", json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "Replayed report differs"):
            evidence.replay(path)

    def test_mesh_oracle_and_output_identity(self):
        hashes = ["eb3e147a539c9defe49d413ba707475de51e3c31f0c6ea77cce7bc2744436e87",
                  "3bf3c2c4aa4ff3c0712342abf5ce38a7f832ed4ed3743826040403dda7a00748",
                  "07948a3229cfc4ca49d776179417914dae4bd197368c98df1b2c26bd4fb120a1",
                  "f0f3a90842eeb3aed2aa24720762faf4b9dc346e414981e55bd3d37f7fc3575d"]
        event = [10, "install", [2, 2, [1187], [138], 0], 2]
        analysis.check_scenery(event, hashes)
        for bad in (hashes[:-1], hashes[::-1], ["0" * 64] + hashes[1:]):
            with self.assertRaises(ValueError):
                analysis.check_scenery(event, bad)
        event[2][3] = [10]
        with self.assertRaisesRegex(ValueError, "Wrong installed"):
            analysis.check_scenery(event, hashes)
