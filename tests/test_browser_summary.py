from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.browser_report import Page
from tools.browser_summary import compact_report, read_full, write_reports


class SummaryTests(unittest.TestCase):
    def report(self):
        page = Page()
        def event(t, kind, **fields):
            page.add(dict(type=kind, t=t, **fields))
        event(1, "grid", key="a", id=1, required=["a"], resident=[], jumped=True, carried=[])
        for i, key in [(2, "a"), (4, "b")]:
            event(i, "request", id=i, priority="required" if i == 2 else "background",
                  mode="stream", key=key, transition=1)
            event(i+1, "queue", id=i+1, op="terrain", parent=i, depth=0)
        event(6, "send", id=3, worker=0, epoch=1006, op="terrain", parent=2)
        event(16, "reply", id=3, worker=0, message=99, epoch=1016, received=1007, sent=1014,
              bytes={"cloned": 54}, op="terrain", parent=2, counts={"mesh.accepted": 1},
              times={"mesh.read": 6.123456})
        event(17, "uploadQueue", id=3, parent=2)
        event(18, "queueEnd", id=5)
        event(19, "install", parent=4)
        event(20, "terminal", id=4, reason="ready")
        event(21, "prepare", id=3, parent=2, bytes=10)
        event(22, "slice", id=3, parent=2, ms=0.75, bytes=10)
        event(25, "install", parent=2)
        event(25.1, "applied", id=3, parent=2, ms=1.5)
        event(26, "terminal", id=2, reason="ready")
        event(27, "publish", id=1, missing=[])
        event(30, "viewDraw", id=1, yaw=0, pitch=2, zoom=3, residentBytes=20)
        event(31, "grid", key="b", id=6, required=["b"], resident=[], carried=[])
        for t in range(1203):
            event(t+32, "frame", active=True, state="draw", spacing=1001 if not t else 16)
        return json.loads(json.dumps(dict(schema=1, run="example", pages=[page.summary()], errors=0)))

    def test_effective_scheduling_survives_trace_eviction(self):
        page = Page()
        def event(t, kind, **fields):
            page.add(dict(type=kind, t=t, **fields))
        event(1, "grid", key="a", id=1, required=["a"], resident=[], carried=[])
        for i, key, role in [(2, "b", "optional"), (4, "a", "offscreen")]:
            event(i, "request", id=i, key=key, mode="stream", priority="background", effective=role, transition=1)
            event(i+.1, "queue", id=i+1, op="map", parent=i, depth=0, effective=role)
            if i == 2:
                event(3, "send", id=3, op="map", worker=0, epoch=3, parent=2, effective=role)
        event(6, "reply", id=3, op="map", worker=0, epoch=6, received=4, sent=5, parent=2)
        event(7, "send", id=5, op="map", worker=0, epoch=7, parent=4, effective="head", grid=2)
        event(8, "install", parent=2, effective="optional", grid=2)
        event(9, "terminal", id=2, reason="ready")
        event(10, "reply", id=5, op="map", worker=0, epoch=10, received=8, sent=9, parent=4)
        event(11, "materialsReady", parent=4)
        event(12, "uploadQueue", parent=4, effective="head")
        event(13, "uploadBlocked", parent=4, gate="ordered", blocker=9)
        event(15, "prepare", parent=4, effective="head", bytes=12)
        event(17, "install", parent=4, effective="head", grid=2)
        event(18, "terminal", id=4, reason="ready")
        event(19, "publish", id=1, missing=[], retained=1, retainedBytes=70)
        page.trace.clear()
        result = compact_report({"schema": 1, "pages": [page.summary()]})["pages"][0]
        grid = result["transitions"][0]
        self.assertEqual(grid["optionalBeforePublish"], [[2, "optional", 7]])
        self.assertEqual(grid["critical"]["blocked"]["blocker"], 9)
        self.assertEqual(grid["critical"]["jobs"][0]["dispatchedAs"], "head")
        self.assertEqual(result["peaks"]["retainedMeshBytes"], 70)
        summary = result["scheduling"]
        self.assertEqual(summary["worstJobPairsMs"], [[5, 3, 1.9]])
        self.assertEqual(summary["preloads"]["approached"], 1)
        self.assertEqual(summary["ms"]["head"]["materialsToInstall"]["p95"], 6)
        self.assertEqual(summary["ms"]["head"]["uploadWait"]["max"], 3)

    def test_job_offsets_and_background_are_not_added_to_wall_time(self):
        p = compact_report(self.report())["pages"][0]
        grid, pending = p["transitions"]
        self.assertEqual(pending["status"], "unfinished")
        self.assertNotIn("critical", pending)
        self.assertEqual(grid["viewDrawMs"], 29)
        self.assertEqual(grid["backgroundBeforePublish"], [4])
        last = grid["critical"]
        self.assertEqual(last["backgroundDuringWait"], [4])
        self.assertEqual(last["elapsed"], 24)
        self.assertEqual(last["uploadWaitMs"], 4)
        self.assertEqual(last["upload"], dict(slices=1, sliceSubmissionMs=0.75, sliceBytes=10, installationMs=1.5))
        job = last["jobs"][0]
        self.assertEqual((job["queueMs"], job["deliveryMs"], job["effortMs"]), (3, 2, 7))
        self.assertEqual(job["phases"]["mesh.read"], 6.123)
        self.assertEqual(p["retainedGroups"]["completedJumpRequired"]["replyBytes"]["terrain.cloned"], 54)
        self.assertEqual(p["outliers"]["requests"][0]["id"], 2)

    def test_lossless_archive_and_offline_replay(self):
        report = self.report()
        original = deepcopy(report)
        with TemporaryDirectory() as folder:
            path, full = write_reports(report, Path(folder) / "session")
            self.assertEqual(read_full(full), original)
            self.assertEqual(report, original)
            compact = json.loads(path.read_text())
            self.assertEqual(compact_report(read_full(full)), compact)
            self.assertEqual(compact["pages"][0]["counts"], original["pages"][0]["counts"])
            with self.assertRaises(FileExistsError):
                write_reports(report, Path(folder) / "session")

    def test_rollover_preserves_extremes_and_marks_missing_dependencies(self):
        report = self.report()
        page = report["pages"][0]
        page["lostTrace"] = len(page["trace"])
        page["trace"].clear()
        result = compact_report(report)["pages"][0]
        self.assertEqual(result["lostFrames"], 3)
        self.assertEqual(result["ms"]["renderSpacing"]["max"], 1001)
        self.assertEqual(result["ms"]["renderSpacing"]["above"]["100"], 1)
        self.assertTrue(result["transitions"][0]["critical"]["jobs"][0]["replyEvidenceMissing"])
        self.assertEqual(result["retainedGroups"]["path.restored"]["perSuccessfulBuild"], [])
        for key in ("trace", "requests", "frames"):
            self.assertNotIn(key, result)

    def test_one_job_miss_and_restoration_reconcile_with_full_counts(self):
        page = Page()
        for i, counters in enumerate((
                {"mesh.miss": 1, "source.build": 1, "scene.allocated": 3,
                 "terrain.source.completed": 9, "loc.shadows.completed": 9},
                {"mesh.hit": 1, "mesh.accepted": 1})):
            start = i * 100
            request, job = start + 1, start + 2
            page.add(dict(t=start, type="request", id=request, key="50,50", mode="stream", priority="required"))
            page.add(dict(t=start+2, type="queue", id=job, parent=request, op="map", depth=0))
            page.add(dict(t=start+3, type="send", id=job, parent=request, op="map", worker=1, epoch=start+3))
            page.add(dict(t=start+8, type="reply", id=job, parent=request, op="map", worker=1, message=i,
                          received=start+4, sent=start+7, epoch=start+8, counts=counters, bytes={"moved": 300},
                          times={"mesh.read": 1.2}))
            page.add(dict(t=start+10, type="terminal", id=request, reason="ready"))
        full = page.summary()
        detail = compact_report(dict(schema=1, pages=[full]))["pages"][0]
        groups = detail["retainedGroups"]
        for outcome in ("bothMiss", "restored"):
            name = "path." + outcome
            self.assertEqual(groups[name]["n"], full["counts"][name])
            self.assertEqual(groups[name]["dispatches"], {"map": 1})
            self.assertEqual(groups[name]["ms"]["map.mesh.read"]["median"], 1.2)
        self.assertEqual(groups["path.restored"]["perSuccessfulBuild"], [{"builds": 1, "counts": {}}])
        cold = groups["path.bothMiss"]["perSuccessfulBuild"][0]
        self.assertEqual(cold["counts"], {"scene.allocated": 3, "terrain.source.completed": 9, "loc.shadows.completed": 9})
        self.assertEqual(groups["priority.required"]["replyBytes"]["map.moved"], full["counts"]["reply.map.moved"])

    def test_player_and_last_required_independent_with_shared_construction(self):
        report = self.report()
        page = report["pages"][0]
        grid = page["transitions"][0]
        player = deepcopy(next(r for r in page["requests"] if r["id"] == 2))
        player.update(id=7, key="p", cache={"mesh.ineligible": 1}, end=24)
        player["jobs"][0].update(id=8, op="map")
        page["requests"].append(player)
        grid.update(key="p", required=["p", "a"], dependencies=[7, 2], carried=[7])
        counts = {"scene.allocated": 3, "scene.shared.allocated": 1, "sharedBuild.released": 1,
                  "scene.collision.allocated": 1, "scene.minimap.allocated": 1,
                  "terrain.shared.completed": 8, "shared.terrain.present": 8, "shared.terrain.absent": 1,
                  "loc.shared.completed": 9, "shared.loc.present": 9, "loc.collision.completed": 9}
        page["trace"].append(dict(type="reply", id=8, t=16, counts={**counts, "shared.gridBytes": 123},
                                  times={"sharedBuild": 6, "sharedPlacements": 3}))
        summary = compact_report(report)["pages"][0]
        row = summary["transitions"][0]
        self.assertEqual(row["playerRequestId"], 7)
        self.assertEqual(row["critical"]["id"], 2)
        self.assertEqual(row["player"]["path"], "modifiedOrIneligible")
        self.assertEqual(row["player"]["jobs"][0]["gridBytes"], 123)
        group = summary["retainedGroups"]["path.modifiedOrIneligible"]
        self.assertEqual(group["ms"]["map.sharedBuild"]["median"], 6)
        self.assertEqual(group["perSuccessfulBuild"], [dict(builds=1, counts=counts)])
        page["requests"].remove(player)
        self.assertTrue(compact_report(report)["pages"][0]["transitions"][0]["playerEvidenceMissing"])

    def test_integrated_construction_survives_real_trace_rollover_once(self):
        page = Page()
        signature = {"scene.shared.allocated": 1, "sharedBuild.released": 1, "sharedLifetime.completed": 1,
                     "terrain.shared.completed": 9, "loc.shared.completed": 9, "minimap.shared": 1,
                     "collision.shared": 1}
        page.add(dict(t=0, type="grid", id=1, key="a", required=["a"], resident=[], carried=[]))
        for index, key in enumerate("abcd"):
            start = 10 * index + 1
            job = start + 1
            page.add(dict(t=start, type="request", key=key, mode="stream", id=start, priority="required", transition=1))
            page.add(dict(t=start+1, type="queue", id=job, parent=start, op="map", depth=0))
            page.add(dict(t=start+2, type="send", id=job, parent=start, op="map", worker=0, epoch=start+2))
            counts = {"mesh.accepted": 1} if index == 1 else {
                **signature, "shared.placements": 42, "shared.gridBytes": 500, "mesh.ineligible": 1,
                "chunk.match": 64, "chunk.reject.placement": 1, "model.hit": 26, "seed.hit": 1,
                "eligibility.removal": 1, "chunk.retainedBytes": 1000}
            page.add(dict(t=start+7, type="reply", id=job, parent=start, op="map", worker=0,
                          received=start+3, sent=start+6, epoch=start+7, counts=counts, failed=index == 3,
                          times={"mesh.read": 1} if index == 1 else {"geometry": 2, "locFaces": 1.123456}))
            page.add(dict(t=start+9, type="terminal", id=start, reason="aborted" if index == 2 else "ready"))

        def summary():
            return compact_report(dict(schema=1, pages=[page.summary()]))["pages"][0]
        original = summary()
        for i in range(page.trace.maxlen):
            page.add(dict(t=i+50, type="sample"))
        after = summary()
        self.assertGreater(after["lostTrace"], 0)
        self.assertEqual(after["retainedGroups"], original["retainedGroups"])
        self.assertEqual(after["fragmentJobs"], original["fragmentJobs"])
        table = after["fragmentJobs"]["attempt"]
        self.assertEqual(len(table["rows"]), 3)
        row = dict(zip(table["columns"], table["rows"][0]))
        self.assertEqual((row["request"], row["job"], row["worker"], row["square"]), (1, 2, 0, "a"))
        self.assertEqual((row["chunk.match"], row["chunk.reject.placement"], row["locFacesMs"]), (64, 1, 1.123))
        self.assertEqual((row["model.hit"], row["seed.hit"], row["eligibility.removal"]), (26, 1, 1))
        self.assertEqual(after["peaks"]["chunk.retainedBytes"], 1000)
        builds = after["retainedGroups"]["priority.required"]["perSuccessfulBuild"]
        self.assertEqual(builds, [dict(builds=1, counts=signature), dict(builds=1, counts={})])
        job = after["transitions"][0]["critical"]["jobs"][0]
        self.assertTrue(job["fromRetainedMap"])
        self.assertEqual((job["id"], job["placements"], job["gridBytes"]), (2, 42, 500))
        self.assertEqual(job["phases"]["locFaces"], 1.123)
        self.assertEqual(job["construction"], signature)
