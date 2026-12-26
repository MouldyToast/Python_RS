"""Derive review evidence after collection. Also accepts legacy Stage 1 JSON."""

import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import ceil
from pathlib import Path
from statistics import median


def rounded(value):
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [rounded(item) for item in value]
    return value


def distribution(values):
    values = sorted(values)
    n = len(values)
    if not n:
        return None
    return dict(n=n, median=median(values), max=values[-1], **{f"p{p}": values[ceil(n*p/100)-1] for p in (50, 95, 99)})


def outcome(r):
    if r["reason"] != "ready":
        return r["mode"] if r["reason"] == "updated" else r["reason"]
    if r.get("far"):
        return "far"
    cache = r["cache"]
    if "reuse" in r:
        return "reuse"
    if cache.get("mesh.accepted"):
        return "restored"
    if cache.get("mesh.invalid"):
        return "invalidRecord"
    if cache.get("mesh.selectorMismatch"):
        return "selectorMismatch"
    if cache.get("mesh.disabled") or cache.get("mesh.readFailed"):
        return "storageUnavailable"
    if cache.get("mesh.ineligible"):
        return "modifiedOrIneligible"
    if cache.get("source.hit"):
        return "sourceHit"
    if cache.get("mesh.miss") and (cache.get("source.miss") or cache.get("source.build")):
        return "bothMiss"
    return "other"


def interval(row, start, end):
    if start in row and end in row:
        return row[end] - row[start]


def construction_counts(reply):
    return {k: n for k, n in reply.get("counts", {}).items()
            if (k.startswith(("loc.", "terrain.source.", "terrain.minimap.", "terrain.shared."))
                and k.endswith(".completed")
                or k.startswith("scene.") and k.endswith(".allocated")
                or k.startswith(("shared.terrain.", "shared.loc.", "sharedBuild."))
                or k in ("scene.instance", "terrain.shortOrFailed", "collision.shared", "minimap.shared",
                         "sharedLifetime.completed"))}


MAP_COUNTERS = ("chunk.", "model.", "eligibility.", "seed.", "partial.", "edit.", "storage.", "mesh.", "source.")


def map_evidence(reply):
    """Keep map signatures with their bounded request, independent of trace retention."""
    evidence = {key: reply[key] for key in ("sent", "epoch", "message", "late", "failed", "overlap", "bytes", "times")
                if key in reply}
    evidence["counts"] = construction_counts(reply)
    for key, value in reply.get("counts", {}).items():
        if key in ("shared.gridBytes", "shared.placements") or key.startswith(MAP_COUNTERS):
            evidence["counts"][key] = value
    return evidence


def job_summary(job, replies, origin):
    reply = replies.get(job["id"], job.get("mapEvidence", {}))
    result = {k: job[k] for k in ("id", "op", "worker", "effortMs", "queuedAs", "dispatchedAs", "dispatchGrid") if k in job}
    for key in ("queued", "send", "reply"):
        if key in job:
            result[key] = job[key] - origin
    result["queueMs"] = interval(job, "queued", "send")
    result["roundTripMs"] = interval(job, "send", "reply")
    if "sent" in reply and "epoch" in reply and reply["epoch"] >= reply["sent"]:
        result["deliveryMs"] = reply["epoch"] - reply["sent"]
    if reply:
        if job["id"] not in replies:
            result["fromRetainedMap"] = True
        result.update(message=reply.get("message"), bytes=reply.get("bytes", {}), phases=reply.get("times", {}))
        counts = reply.get("counts", {})
        if "scene.shared.allocated" in counts:
            result["construction"] = construction_counts(reply)
            result["gridBytes"] = counts.get("shared.gridBytes")
            result["placements"] = counts.get("shared.placements")
        for field in ("late", "overlap", "failed"):
            if reply.get(field):
                result[field] = True
    else:
        result["replyEvidenceMissing"] = True
    return result


def request_summary(r, replies, origin):
    record = {k: r[k] for k in ("id", "key", "priority", "transition", "reason", "returnAfterEviction",
                                     "effective", "uploadQueueAs", "prepareAs", "installAs", "installGrid",
                                     "detail", "far", "blocked") if k in r}
    return dict(**record, path=outcome(r), cache=r["cache"], upload=r.get("upload", {}), elapsed=r["end"]-r["t"],
                offsets={k: r[k]-origin for k in ("t", "materialsStart", "materialsReady", "uploadQueue",
                                                  "prepare", "install", "end") if k in r},
                materialsMs=interval(r, "materialsStart", "materialsReady"),
                uploadWaitMs=interval(r, "uploadQueue", "prepare"),
                preparationToInstallMs=interval(r, "prepare", "install"),
                jobs=[job_summary(job, replies, origin) for job in r["jobs"]])


def group_summary(rows, replies):
    spans = defaultdict(list)
    dispatches = Counter()
    byte_totals = Counter()
    builds = Counter()
    for r in rows:
        detail = request_summary(r, replies, r["t"])
        for k in ("elapsed", "materialsMs", "uploadWaitMs", "preparationToInstallMs"):
            if detail[k] is not None:
                spans[k].append(detail[k])
        for name, value in detail["upload"].items():
            if name.endswith("Ms"):
                spans[name].append(value)
        passes = Counter()
        complete = bool(r["jobs"]) and not r.get("attemptsLost") and r["reason"] in ("ready", "updated")
        for source, job in zip(r["jobs"], detail["jobs"]):
            op = job["op"]
            if "send" in job:
                dispatches[op] += 1
            for name in ("queueMs", "roundTripMs", "deliveryMs", "effortMs", "queued"):
                if job.get(name) is not None:
                    spans[op + ("QueuedAfterStartMs" if name == "queued" else "." + name)].append(job[name])
            for name, amount in job.get("bytes", {}).items():
                byte_totals[op + "." + name] += amount
            reply = replies.get(job["id"], source.get("mapEvidence"))
            if not reply or reply.get("late") or reply.get("failed"):
                complete = False
                continue
            for name in ("sourcePrepare", "mesh.read", "mesh.validation", "mesh.write", "materials",
                         "sharedBuild", "sharedPlacements", "sharedProjection", "sharedLifetime", "geometry",
                         "seed.read", "modelLookup", "chunkSignatures", "locFaces", "locBuffers", "normals"):
                if name in job["phases"]:
                    spans[op + "." + name].append(job["phases"][name])
            passes.update(construction_counts(reply))
        if complete:
            builds[tuple(sorted(passes.items()))] += 1
    return dict(n=len(rows), dispatches=dict(dispatches), outcomes=dict(Counter(map(outcome, rows))),
                replyBytes=dict(byte_totals), ms={k: distribution(v) for k, v in spans.items()},
                perSuccessfulBuild=[dict(builds=n, counts=dict(signature)) for signature, n in builds.items()])


def fragment_jobs(requests, replies):
    """Columnar map evidence. Short restore rows avoid repeating build-only columns."""
    rows = defaultdict(list)
    for r in requests.values():
        for job in r["jobs"]:
            if job["op"] != "map":
                continue
            reply = replies.get(job["id"], job.get("mapEvidence", {}))
            counts = reply.get("counts", {})
            values = {k: v for k, v in counts.items() if k.startswith(MAP_COUNTERS)
                      and not k.endswith((".completed", ".attempt", ".build"))}
            if not values:
                continue
            path = "restore" if counts.get("mesh.accepted") else "attempt"
            if path == "attempt":
                values["requestMs"] = r["end"] - r["t"]
                for phase in ("seed.read", "sourcePrepare", "modelLookup", "chunkSignatures", "locFaces",
                              "locBuffers", "normals", "geometry"):
                    if phase in reply.get("times", {}):
                        values[phase + "Ms"] = reply["times"][phase]
            ids = [r["id"], job["id"], r["key"], job.get("worker"), outcome(r)]
            if reply.get("late") or reply.get("failed") or reply.get("overlap"):
                values.update({k: True for k in ("late", "failed", "overlap") if reply.get(k)})
            rows[path].append((ids, values))
    tables = {}
    for path, entries in rows.items():
        columns = sorted({name for _, values in entries for name in values})
        tables[path] = dict(columns=["request", "job", "square", "worker", "outcome", *columns],
                            rows=[ids + [values.get(k) for k in columns] for ids, values in entries])
    return tables


def scheduling(requests):
    """Retained milestones survive trace rollover. Intervals may overlap."""
    groups = defaultdict(lambda: defaultdict(list))
    paths, gates, detail, preloads = Counter(), Counter(), Counter(), Counter()
    changes, behind = [], []
    jobs = defaultdict(list)
    optional = {"optional", "offscreen"}
    required = {"head", "near", "requiredVisible"}
    for r in requests.values():
        if not r.get("effective"):
            continue
        key = r["effective"]
        end = r.get("installAs")
        paths[(key, end or r["reason"])] += 1
        if key == "offscreen" and r["mode"] == "stream" and not r.get("detail"):
            preloads["starts"] += 1
            preloads[r["reason"]] += 1
            if end and end != key:
                preloads["approached"] += 1
        if "blocked" in r:
            gates[r["blocked"]["gate"]] += 1
        if r["mode"] == "stream":
            detail["far" if r.get("far") else "full"] += 1
            if r.get("sameDetail"):
                detail["sameDetailReplacement"] += 1
        if r.get("detail"):
            kind = r["detail"]
            detail[kind + "." + r["reason"]] += 1
            changes.append([r["id"], r["key"], kind, r["reason"], r["end"] - r["t"]])
            if end:
                groups[kind]["ready"].append(r["install"] - r["t"])
        for job in r["jobs"]:
            dispatch = job.get("dispatchedAs")
            if dispatch and "send" in job:
                groups[dispatch]["workerQueue"].append(job["send"] - job["queued"])
                jobs[job["worker"]].append(job)
        for label, start, finish in (("uploadWait", "uploadQueue", "prepare"),
                                     ("materialsToPrepare", "materialsReady", "prepare"),
                                     ("materialsToInstall", "materialsReady", "install")):
            if finish in r and start in r:
                groups[r.get(finish + "As", key)][label].append(r[finish] - r[start])
    # Report observed same-worker overlap only. A running job can change
    # priority while in flight and is never preempted by the scheduler.
    for lane in jobs.values():
        previous = None
        for job in sorted(lane, key=lambda j: j["send"]):
            if previous and previous["dispatchedAs"] in optional and job["dispatchedAs"] in required:
                overlap = min(job["send"], previous.get("reply", 0)) - max(job["queued"], previous["send"])
                if overlap > 0:
                    behind.append([job["id"], previous["id"], overlap])
            previous = job
    repeated = Counter(row[1] for row in changes)
    detail["repeatChanges"] = sum(n - 1 for n in repeated.values())
    return dict(admissionToInstall={f"{a}>{b}": n for (a, b), n in paths.items()},
                firstUploadBlock=dict(gates), detail=dict(detail), preloads=dict(preloads),
                ms={k: {name: distribution(values) for name, values in group.items()} for k, group in groups.items()},
                changes=sorted(changes, key=lambda row: -row[-1])[:8],
                sameWorkerOverlap=len(behind), worstJobPairsMs=sorted(behind, key=lambda row: -row[-1])[:6])


def compact_page(page):
    result = {k: v for k, v in page.items() if k not in ("requests", "trace", "frames", "transitions")}
    requests = {r["id"]: dict(r) for r in page["requests"]}
    events = page["trace"]
    for event in events:
        if event["type"] not in ("slice", "applied") or event.get("parent") not in requests:
            continue
        upload = requests[event["parent"]].setdefault("upload", {})
        if event["type"] == "applied":
            upload["installationMs"] = event["ms"]
        else:
            upload["slices"] = upload.get("slices", 0) + 1
            upload["sliceBytes"] = upload.get("sliceBytes", 0) + event["bytes"]
            upload["sliceSubmissionMs"] = upload.get("sliceSubmissionMs", 0) + event["ms"]
    replies = {e["id"]: e for e in events if e["type"] == "reply"}
    result["fragmentJobs"] = fragment_jobs(requests, replies)
    if any("effective" in row for row in requests.values()):
        result["scheduling"] = scheduling(requests)
    counts = page["counts"]
    result["coverage"] = dict(retainedRequests=len(requests), retainedEvents=len(events),
                              retainedFrames=len(page["frames"]),
                              missingTerminals=max(0, counts.get("terminal", 0)-len(requests)),
                              retainedReasons=dict(Counter(r["reason"] for r in requests.values())))
    result["transitions"] = []
    jump_ids = set()
    for grid in page["transitions"]:
        row = dict(grid)
        last = grid.get("lastRequired") or {}
        start = grid["t"]
        row["scenario"] = ("jump" if grid.get("jumped") else "refresh" if grid.get("refresh")
                           else "resident" if grid.get("required") and set(grid["required"]) <= set(grid["resident"])
                           else "grid")
        if grid.get("jumped") and grid["status"] == "drawn":
            jump_ids.update(grid["dependencies"])
        if last.get("id") in requests:
            r = requests[last["id"]]
            row["critical"] = request_summary(r, replies, start)
            row["critical"]["backgroundDuringWait"] = [
                x["id"] for x in requests.values() if x["priority"] == "background"
                and "uploadQueue" in r and "prepare" in r and r["uploadQueue"] <= x.get("install", -1) < r["prepare"]]
        # Grid dependencies are in completion order and include carried work.
        # The last square to install may have waited on the player square.
        player = next((requests[i] for i in reversed(grid["dependencies"])
                       if i in requests and requests[i]["key"] == grid.get("key")), None)
        if player:
            row["playerRequestId"] = player["id"]
            if player["id"] != last.get("id"):
                row["player"] = request_summary(player, replies, start)
        elif grid.get("key") in grid["resident"]:
            row["playerResident"] = True
        elif grid.get("key") in grid.get("required", ()):
            row["playerEvidenceMissing"] = True
        if "publishMs" in grid:
            if "scheduling" in result:
                before = [x for x in requests.values() if start <= x.get("install", -1) < start + grid["publishMs"]
                          and x.get("installAs") in ("optional", "offscreen")]
                if before:
                    row["optionalBeforePublish"] = [[x["id"], x["installAs"], x["install"] - start] for x in before]
            row["backgroundBeforePublish"] = [
                x["id"] for x in requests.values() if x["priority"] == "background"
                and start <= x.get("install", -1) < start + grid["publishMs"] and x["key"] not in grid["required"]]
        result["transitions"].append(row)

    groups = defaultdict(list)
    for r in requests.values():
        groups["path." + outcome(r)].append(r)
        groups["priority." + r["priority"]].append(r)
        if r["returnAfterEviction"]:
            groups["evictionReturn"].append(r)
        if r["id"] in jump_ids:
            groups["completedJumpRequired"].append(r)
    result["retainedGroups"] = {k: group_summary(v, replies) for k, v in groups.items()}
    floors = [e for e in events if e["type"] == "queue" and e["op"] in ("minimap", "instance-terrain")]
    result["specialJobs"] = [
        dict(id=e["id"], op=e["op"], key=e.get("key"), parent=e.get("parent"), plane=e.get("plane"),
             view=e.get("view"), partial=e.get("partial"), queued=e["t"],
             counts={k: v for k, v in replies.get(e["id"], {}).get("counts", {}).items()
                     if k.startswith(("loc.", "terrain.", "scene.", "chunk."))},
             elapsedMs=replies[e["id"]]["t"]-e["t"] if e["id"] in replies else None)
        for e in floors]
    result["viewEvents"] = [e for e in events if e["type"] in ("view", "viewEnd", "instancePublished", "instanceDraw")]
    result["exceptions"] = [e for e in events if e["type"] in (
        "workerEnd", "retry", "queueEnd", "abort", "discard", "floorDiscard", "abandoned")
        or e["type"] == "terminal" and e["reason"] not in ("ready", "updated")
        or e["type"] == "reply" and (e.get("failed") or e.get("late"))]
    slowest = sorted(requests.values(), key=lambda r: r["end"]-r["t"], reverse=True)
    # A cancelled login wave can occupy every top slot. Keep successful
    # completions alongside it, linked to their worker attempts.
    examples = {r["id"]: r for r in slowest[:5]}
    for r in [r for r in slowest if r["reason"] in ("ready", "updated")][:3]:
        examples[r["id"]] = r
    result["outliers"] = {
        "requests": [request_summary(r, replies, r["t"]) for r in examples.values()],
        "longTasks": sorted((e for e in events if e["type"] == "longTask"),
                            key=lambda e: e["duration"], reverse=True)[:8],
        "retainedFrames": sorted(page["frames"], key=lambda e: max(e.get("spacing", 0), e.get("cpu", 0),
                                                                      e.get("gap", 0)), reverse=True)[:6],
        "workers": [{k: e[k] for k in ("id", "parent", "op", "worker", "message", "t", "times", "bytes") if k in e}
                    for e in sorted(replies.values(), key=lambda e: e.get("sent", 0)-e.get("received", 0),
                                    reverse=True)[:5]],
    }
    return result


def compact_report(report):
    if report["schema"] != 1:
        raise ValueError("Expected full browser report schema 1")
    return rounded({**report, "schema": 2, "fullSchema": 1, "format": "compact",
                    "notes": ["Transition offsets from grid start, outlier offsets from request start, in ms.",
                              "Counts and distributions are full collector aggregates. Groups and examples use retained rows.",
                              "Group p50 is nearest rank. Median averages the middle pair. Groups overlap. Phases nest. Delivery includes scheduling. Traversals are not downloads.",
                              "Occupancy includes waits. Submission measures CPU elapsed time. Byte counts cover known buffers."],
                    "pages": [compact_page(page) for page in report["pages"]]})


def read_full(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def write_compact(report, path):
    data = compact_report(report)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, separators=(",", ":"), allow_nan=False)
    return path


def write_reports(report, base):
    full = base.with_name(base.name + "-full.json.gz")
    with gzip.open(full, "xt", encoding="utf-8") as stream:
        json.dump(report, stream, separators=(",", ":"), allow_nan=False)
    return write_compact(report, base.with_name(base.name + "-compact.json")), full


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    path = parser.parse_args().path
    stem = path.name.removesuffix(".gz").removesuffix(".json").removesuffix("-full")
    print(write_compact(read_full(path), path.with_name(stem + "-compact.json")))
