"""Offline analysis of the unchanged natural edit control. No browser or game imports."""

from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from statistics import median

from tools.benchmark_evidence import CACHE_DIGEST, DRIVER, FIXED, RETRY, REQUIRED, check, journey, read_report
from tools.benchmark_stats import describe, median_interval, pairs, window

# SHA-256 over the four concatenated lower-case scenery digest strings, accepted B1.
MESH = ("6942c2a25f833691757df7333f974d1e225c18209b58010134cc47675c2fb979",
        "fe61afd421d1c9db688cd919c28b2e49375a0985cc44c9f5298729125f33bb63",
        "9e87d332bfba19041b254b2d9ca4aa59a345f91e285d07701d57c4a870531c50")
OBSERVERS = dict(X="external", F="minimal", B="minimal", D="detailed",
                 C="minimal", J="minimal", E="minimal")
VALIDATION_ARMS = "CJXED"
FIELDS = ["t", "state", "active", "gap", "spacing", "cpu", "limit", "fps"]


def request():
    return dict(version=1, hypothesis="No production difference. Measure observer cost.",
                seed=2796, blocks=6, timeoutSeconds=180, retries=0, lifecycle="shared-world",
                fixed=FIXED, accepted=FIXED, candidate=RETRY, oracle=list(MESH),
                candidateParent="97809f7cfabb0c7ae32ef6f7c406418254db6b06", runtimeDiff=[],
                clockWidthMs=5, retryRule="none", requiredLossCount=0,
                workload="healthy-edit-v1 natural, fresh profile, explicit walks, no screenshots",
                primary="decode to first correct submitted frame (ms), requires independent visibility",
                proxy="decode to render return with eligible installed serial (page ms)",
                guards=["exact fixture and mesh", "walk and rebound", "p99", "heap", "loss", "focus"],
                windowsSeconds=[3, 10], maxPeriodVariation=.02, invalidation="retain entire affected block, no substitution",
                confidence=.95, unit="world", method="paired medians, exact sign, Bonferroni",
                analyser=1, confirmation=None, overheadAllowance=None, usefulEffect=None, power=None)


def schedule(spec=None):
    spec = spec or request()
    # Reverse all contrasts together. The two calibration arms flank the unchanged pair.
    order = spec.get("arms", "XFBD")
    if sha256(str(spec["seed"]).encode()).digest()[0] & 1:
        order = order[::-1]
    return [dict(block=i + 1, arm=arm, observer=OBSERVERS[arm], case="natural", status="pending",
                 reference=RETRY if arm in "BD" else FIXED)
            for i in range(spec["blocks"]) for arm in (order if i % 2 == 0 else order[::-1])]


def alignment(before, after, precision):
    """Remote minus local, allowing asymmetric round trips and clock quantisation."""
    bounds = []
    for samples in (before, after):
        check(len(samples) == 5 and all(isfinite(v) for row in samples for v in row[:3]), "Clock samples")
        check(all(row[0] <= row[2] for row in samples), "Negative clock trip")
        low = max(row[1] - row[2] for row in samples) - precision
        high = min(row[1] - row[0] for row in samples) + precision
        check(low <= high, "Inconsistent clock samples")
        bounds.append([low, high])
    check(before[-1][2] < after[0][0], "Clock order")
    (a, b), (c, d) = bounds
    return dict(offsetMs=bounds, driftMs=[c - b, d - a], envelopeMs=[min(a, c), max(b, d)])


def clocks(v):
    before, after = v["before"], v["after"]
    step = v["display"]["step"]
    check(0 < step < 1 and 0 < v["clockResolutionMs"] < 1, "Clock precision")
    result = {key: alignment(before[key], after[key], step + v["clockResolutionMs"] + .001)
              for key in ("page", "cdp")}
    if v["observer"] != "external":
        check(len(before["workers"]) == len(after["workers"]) == 3, "Worker realm count")
        result["workers"] = []
        for start, end in zip(before["workers"], after["workers"]):
            check(len({r[3] for r in start + end}) == 1 and
                  all(r[4] == (v["observer"] == "detailed") for r in start + end), "Worker epoch or hook")
            result["workers"].append(alignment(start, end, 2 * step))
    return result


def jobs(trace):
    """Request terminals do not close outstanding attempts. Late replies are legitimate."""
    requests, queued, sent = set(), {}, {}
    totals = Counter()
    aborted = set()
    seen = set()
    for e in trace:
        kind = e["type"]
        if kind not in ("request", "terminal", "queue", "send", "queueEnd", "workerEnd", "reply"):
            continue
        totals[kind] += 1
        key = e["id"]
        if kind in ("request", "queue") or (kind == "send" and key not in queued):
            check(key not in seen, "Reused job or request ID")
            seen.add(key)
        if kind == "request":
            requests.add(key)
        elif kind == "terminal":
            check(key in requests, "Unmatched terminal")
            requests.remove(key)
            totals["terminal." + e["reason"]] += 1
            if e["reason"] == "aborted":
                aborted.add(key)
        elif kind == "queue":
            queued[key] = e.get("parent")
        elif kind == "queueEnd":
            check(key in queued, "Unmatched queue end")
            del queued[key]
        elif kind == "send":
            if e["op"] == "map":
                check(key in queued and queued[key] == e["parent"] and e["parent"] in requests,
                      "Map send without a live parent")
            queued.pop(key, None)
            check(key not in sent, "Repeated send")
            sent[key] = (e["worker"], e["message"], e["op"], e.get("parent"))
        else:
            check(kind != "workerEnd", "Worker loss")
            check(sent.pop(key, None) == (e["worker"], e["message"], e["op"], e.get("parent")),
                  "Unmatched reply")
            check(e["received"] <= e["sent"], "Worker clock order")
            if e.get("late"):
                totals["late"] += 1
            if e.get("failed"):
                check(e.get("late") and e.get("parent") in aborted, "Failed active job")
                totals["failedAfterAbort"] += 1
    check(not (requests or queued or sent), "Open requests or jobs")
    return dict(totals)


def detailed(page, timing, raw, *, edit=False, lost_focus=False):
    final = timing["final"]
    counts = page["counts"]
    frames, trace = page["frames"], page["trace"]
    check(page["final"] and final["seq"] == page["batches"] > 0 and not final["queued"]
          and final["dropped"] == 0, "Incomplete final drain")
    for name in ("dropped", "lostFrames", "lostTrace", "lostTransitions", "openHold", "openJobs", "openRequests"):
        check(not page[name], name)
    if not lost_focus:
        for name in ("frame.background", "backgroundSamples"):
            check(not counts.get(name), name)
    for name in ("sequenceGaps", "correlationOverflow", "interruptedHolds", "workerEnd",
                 "attemptOverflow", "duplicateRequest", "unpaired"):
        check(not counts.get(name), name)
    check(len(trace) == counts["traced"] and len(frames) == counts["frame"]
          and len(page["transitions"]) == counts["transitions"], "Collector count mismatch")
    check(all(a["sequence"] < b["sequence"] for stream in (frames, trace)
              for a, b in zip(stream, stream[1:])), "Event order drift")
    check(final["emitted"] == len(frames) + len(trace) and
          sorted(e["sequence"] for e in frames + trace) == list(range(1, final["emitted"] + 1)),
          "Missing source event")
    check(raw["fields"] == FIELDS and raw["frames"] == [[e.get(k) for k in FIELDS] for e in frames],
          "Window disagrees with collector")
    check(all(g["distance"] == 25 for g in page["transitions"]) and
          page["transitions"][0]["camera"] == [256, 244, 981], "Effective distance or camera")
    settings = page["settings"]
    scenes = 1 if edit else 2
    check(any(s["type"] == "policy" and s["preset"] == "high" for s in settings)
          and any(s["type"] == "storage" and s["usage"] == 0 for s in settings)
          and [s["size"] for s in settings if s["type"] == "pool"] == [3] * scenes, "Profile or worker policy")
    check([s["distance"] for s in settings if s["type"] == "settings"] == [25] * scenes, "Requested distance")
    # The JS collector freezes before the last clock exchange. Match its complete prefix.
    rows = timing["rows"]
    check(0 < len(frames) == final["frames"] <= len(rows), "Callback count divergence")
    for i, e in enumerate(frames):
        # The callback observer emits immediately after the render return on this same thread.
        stop = rows[i + 1][2] if i + 1 < len(rows) else timing["endMs"]
        check((e["active"] or lost_focus) and e["state"] == rows[i][4] and rows[i][3] <= e["t"] <= stop,
              f"Frame stream divergence at {i + 1}")
    ledger = jobs(trace)
    check({e["worker"] for e in trace if e["type"] == "reply"} == {0, 1, 2}, "Missing worker replies")
    check(ledger["request"] == len(page["requests"]) == counts["terminal"], "Missing request history")
    return dict(events=final["emitted"], callbacks=len(frames), jobs=ledger, peaks=page["peaks"])


def check_scenery(event, hashes):
    check(len(hashes) == 4 and all(len(h) == 64 for h in hashes), "Incomplete scenery hashes")
    revision, _, ids, rotations, clipping = event[2]
    check(revision in (1, 2, 3, 4, 6) and clipping == 0, "Unexpected installed revision or collision")
    check((ids, rotations) == {1: ([2732], [10]), 2: ([1187], [138])}.get(revision, ([], [])),
          f"Wrong installed output at serial {event[-1]}")
    check(sha256("".join(hashes).encode()).hexdigest() == MESH[min(revision, 3) - 1],
          f"Scenery mismatch at serial {event[-1]}")


def output(v, *, edit=False, lost_focus=False):
    result = journey(v, "natural", edit=edit)
    observed = v["observed"]
    if not lost_focus:
        check(observed["currentFocus"] and not any(h or not f for _, _, h, f in observed["focusLog"])
              and all(r["focus"] for r in v["checks"].values()), "Focus lost")
    scenes = 1 if edit else 2
    check(v["startup"]["titleMuted"] == [True] * scenes, "Title audio")
    events = observed["events"]
    check(all(a[0] <= b[0] for a, b in zip(events, events[1:])), "Event order")
    check(not any(e[1] in ("default", "injectedLoss", "error", "inject", "sceneFailure") for e in events),
          "Unexpected interaction or failure")
    check([e[2:] for e in events if e[1] == "attach"] == [[False]] * scenes, "Attachment drift")
    check([a["action"] for a in v["actions"]] ==
          ["view", "position", "duplicate", "replace", "delete"] +
          ([] if edit else ["away", "position", "view", "position", "position"]),
          "Server action order")
    check(v["actions"][3]["loc"] == dict(id=1187, shape=10, angle=2)
          and v["actions"][4]["loc"] == dict(id=1187, shape=10, angle=2, deleted=True), "Server edit")
    check([p[1:] for p in v["packets"]] == [["loc_add_change_v3", "6180ac0a6228"]] * 2 +
          [["loc_add_change_v3", "6180a304622a"]] + [["loc_del", "2a9e"]] * (1 if edit else 3), "Packet order")
    installs = [e for e in events if e[1] == "install"]
    check([e[-1] for e in installs] == list(range(1, len(installs) + 1)) and
          len(observed["hashes"]) == len(installs), "Missing install serial")
    for event, hashes in zip(installs, observed["hashes"]):
        check_scenery(event, hashes)
    draws = [e for e in events if e[1] == "draw"]
    check(all(1 <= e[-1] <= len(installs) and e[4:6] == [25, 23] and e[2] == installs[e[-1] - 1][2] for e in draws),
          "Draw setting or serial divergence")
    revisions = [2, 3] if edit else [2, 3, 4, 6]
    check([e[2][0] for e in installs] in ([1] + revisions, [1, 1] + revisions), "Replacement order")
    check([e[2][0] for e in draws if e[2][0] != 1] == revisions, "Stale or missing draw")
    marker, = [e for e in draws if e[2][0] == 2]
    decode, = [e for e in events if e[1] == "decoded" and e[2] == 1187]
    check(decode[2:] == [1187, 10, 2, 31, True] and decode[0] <= installs[marker[-1] - 1][0] <= marker[0],
          "Replacement decode order")
    result.update(handlerToEligibleMs=marker[0] - decode[0], replacementFrame=marker[-2],
                  naturalAttachment=next(e[-1] for e in events if e[1] == "decoded"),
                  actorCounts=[e[6:8] for e in draws], replacementMenu=["Examine", 1187, 3222, 3218]
                  in (v["checks"]["replacement"].get("menu") or []))
    return result


def frames(v, result):
    t = v["timing"]
    rows = t["rows"]
    check(0 < len(rows) == t["finished"] == t["started"] <= 120000, "Frame overflow or missing return")
    check([d[1:] for d in t["decodes"]] == [[2732, 0, 10, 0, 31]] * 2 + [[1187, 0, 10, 2, 31]], "Stale decode hook")
    decode = t["decodes"][-1][0]
    events = v["observed"]["events"]
    handler, = [e[0] for e in events if e[1] == "decoded" and e[2] == 1187]
    check(round(decode) <= handler + 1 and decode > v["checks"]["duplicate"]["t"], "Decode clock")
    check(t["changes"] and all(row[1:] == [25, 25, 23, 0] for row in t["changes"]), "Grid or LOD drift")
    callbacks = []
    previous = None
    last = -1
    submitted = None
    for i, (seq, stamp, start, end, state, serial, frame) in enumerate(rows, 1):
        check(seq == i and stamp >= last and end >= start and (serial is None or state == "draw") and state in ("held", "masked", "draw", "paced"),
              f"Callback divergence at {i}")
        last = stamp
        spacing = None
        if state == "draw":
            if previous is not None:
                spacing = stamp - previous
            previous = stamp
        if serial == result["serials"][2] and submitted is None:
            check(frame == result["replacementFrame"] and state == "draw" and end >= decode,
                  "First eligible frame mismatch")
            submitted = end
        callbacks.append(dict(t=stamp, state=state, spacing=spacing, wall=end - start if state != "paced" else None))
    check(submitted is not None and max(last, rows[-1][3]) <= t["endMs"], "Missing scheduler return")
    check(all(a[3] <= b[2] for a, b in zip(rows, rows[1:])), "Overlapping callbacks")
    drawn = [r[5] for r in rows if r[5]]
    check(drawn == sorted(drawn) and all(n in result["serials"] or n == 1 for n in drawn),
          "Stale or unknown drawn serial")
    result["proxyMs"] = submitted - decode
    result["decodeMs"] = decode
    result["returnMs"] = submitted
    # Network stamps are rounded to integer CDP milliseconds. Only publish a
    # tight interval when both clock envelopes together support it.
    a, b = result["clock"]["page"]["envelopeMs"]
    c, d = result["clock"]["cdp"]["envelopeMs"]
    wire = v["packets"][2][0]
    lo, hi = decode - b - wire + c - .5, decode - a - wire + d + .5
    result["wireToDecodeBoundsMs"] = [lo, hi] if lo >= 0 and hi - lo <= request()["clockWidthMs"] else None
    period = result["callbackPeriodMs"]
    checks = v["checks"]
    for tag, start, seconds in (("early", "first", 3), ("settled", "early", 10)):
        a = checks[start]["t"]
        b = a + 1000 * seconds
        check(checks[tag]["t"] >= b and rows[0][1] <= a < b <= last, f"Short {tag} window")
        result[tag] = window(callbacks, a, b, period)
    result["journey"] = window(callbacks, rows[0][1], t["endMs"], period)
    if "workload" in v:
        result["reconnect"] = None
        if v["workload"] == "journey":
            start, stop = checks["travel-view"]["t"], checks["retry"]["t"]
            check(checks["deleted"]["t"] <= start < stop <= t["endMs"], "Reconnect window order")
            result["reconnect"] = window(callbacks, start, stop, period)


def cadence(v):
    stamps = v["cadence"]
    check(len(stamps) == 32 and all(a < b for a, b in zip(stamps, stamps[1:])), "Refresh sample")
    return median([b - a for a, b in zip(stamps, stamps[1:])])


def conditions(info, v, mode, *, edit=False):
    env = info["environment"]
    display = v["display"]
    setup = [e[2:] for e in v["observed"]["events"] if e[1] == "setup"]
    cfg, = [e[2:] for e in v["observed"]["events"] if e[1] == "cfg"]
    check([e[:2] for e in setup] == ([[3222, 3218]] if edit else [[3222, 3218], [3220, 3218]])
          and setup[0][2:] == setup[-1][2:]
          and setup[0][2:4] == [3, False] and cfg[:3] == [1, 974, 640] and cfg[4] == 3, "Scene setup")
    check(display["isolated"] and display["origin"] == "http://localhost:8080"
          and display["cap"] == 240 and display["scale"] == 1 and display["preset"] == "high"
          and display["viewport"] == [1000, 640] and display["distance"] == display["grid"] == 25
          and set(display["keys"]) == {"49,49", "49,50", "50,49", "50,50"}
          and [display["yaw"], display["pitch"]] == [256, 244], "Initial view")
    check(v["observed"]["dpr"] == 1 and setup[0][5] == 4, "DPR or requested AA")
    check(env["initialActors"] == dict(players=0, npcs=28623) and env["assetWorkers"] == 2
          and env["workerSource"] == "automatic" and env["game"]["cache"] == 2796
          and env["game"]["revision"] == 243, "World or cache")
    if mode == "Edge":
        check("3060 ti" in setup[0][-1].lower() and v["browser"]["product"].startswith("Edg/")
              and any(d.get("driverVersion") and "3060 ti" in d["deviceString"].lower() for d in v["devices"])
              and not env["gil"] and env["worldWorkers"] == 4 and env["cores"] == 12
              and env["python"].startswith("3.15.2") and env["platform"].startswith("Windows")
              and cfg[3] == 4, "Windows hardware mismatch")
    else:
        check(mode == "software" and "swiftshader" in setup[0][-1].lower(), "Software backend")
    return dict(mode=mode, gpu=setup[0][2:], buffer=cfg, browser=v["browser"]["product"],
                power=display["power"], devices=v.get("devices"), browserCores=v["observed"]["cores"],
                **{k: env[k] for k in ("platform", "cores", "python", "gil", "websockets", "gameplayGC", "worldWorkers")})


def visit_result(bundle, manifest, item, index, reference, result):
    info = json.loads(bundle.read(f"{index}/capture.json"))
    v = json.loads(bundle.read(f"{index}/visit.json"))
    env = info["environment"]
    observer = item["observer"]
    validation = manifest.get("schema") == 7
    check(env["commit"] == manifest["driver"]["head"] and env["slot"] == index
          and all(env[k] == item[k] for k in ("arm", "observer", "block", "reference"))
          and v["observer"] == observer and env["scenario"] == manifest["recipe"]
          and env["gameplayGC"] == manifest["startupGC"], "Wrong driver or arm")
    check(info["before"] == dict(players=0, collision=0, marker=None) and env["initialSlot"] == [None, None]
          and info["after"] == dict(players=0, collision=0, marker=dict(id=1187, shape=10, angle=2, deleted=True))
          and reference.get("endTick", 0) <= item["startTick"] == v["tick"] < item["endTick"]
          and item["endTick"] >= v["actions"][-1]["tick"], "World reset or visit order")
    reference["endTick"] = item["endTick"]
    check(info["imports"]["game_server"] == "game_server.py", "Unverified imports")
    sources = info["sources"]
    if manifest.get("schema") in (6, 7):
        check(item["reference"] == manifest["runtime"] and sources, "Wrong working runtime")
    else:
        check(len(sources) == 466, "Changed served route inventory")
    check(not any(p.endswith("/MusicWorkletProcessor.js") for p in sources), "Unexpected audio")
    served = "fixed" if validation and not item["ready"] else observer
    for key, value in (("imports", info["imports"]), ("source", {p: s["source"] for p, s in sources.items()}),
                       (served, {p: s["served"] for p, s in sources.items()})):
        check(reference.setdefault(key, value) == value, f"Changed {key} inputs")
    if validation and "fixed" in reference and "minimal" in reference:
        changed = {p for p, body in reference["fixed"].items() if reference["minimal"][p] != body}
        check(changed == {"/scene.js"}, "Unexpected readiness hook differences")
    for path in (*REQUIRED, "/network/packet/ServerBinaryDecoder.js", "/game/render/Renderer.js"):
        timing_only = path in ("/network/packet/ServerBinaryDecoder.js", "/game/render/Renderer.js",
                               "/game/worker/RenderDataWorker.js")
        changed = sources[path]["normalised"] != sources[path]["served"]
        check(changed == (observer != "external" or not timing_only), f"Unexpected hook state {path}")
    edit = lost_focus = False
    if manifest.get("schema") in (4, 5, 6, 7):
        from tools.benchmark_modes import verify_focus
        workload = item["workload"] if validation else manifest["request"]["workload"]
        check(v["workload"] == workload, "Wrong workload")
        if validation:
            check(("waits" in v) == ("positionTicks" in v) == item["ready"], "Wrong wait policy")
            check(info.get("readiness") == (manifest["request"]["readiness"] if item["ready"] else None),
                  "Wrong readiness settings")
        edit = v["workload"] == "edit"
        lost_focus = verify_focus(v, item, manifest["request"])
        result["focusLost"] = lost_focus
        check(v["walkConfirmed"] and (edit or v["retry"]["walkConfirmed"]), "Unconfirmed walk")
    condition = conditions(info, v, manifest["mode"], edit=edit)
    check(reference.setdefault("condition", condition) == condition, "Machine or display changed")
    result.update(output(v, edit=edit, lost_focus=lost_focus))
    check(v["observed"]["origin"] > reference.get("lastOrigin", 0) and item["elapsedMs"] > 0,
          "Visit origin or duration")
    reference["lastOrigin"] = result["origin"] = v["observed"]["origin"]
    result["callbackPeriodMs"] = cadence(v)
    result["clock"] = clocks(v)
    if not result["replacementMenu"]:
        result["flags"].append("Missing replacement Examine entry")
    check(all((c["focus"] or lost_focus) and not c["masked"] for c in v["checks"].values()), "Masked checkpoint")
    check(all(a["monotonicMs"] <= b["monotonicMs"] and a["tick"] <= b["tick"]
              for a, b in zip(v["actions"], v["actions"][1:])) and
          all(a[0] <= b[0] for a, b in zip(v["packets"], v["packets"][1:])), "Timestamp order")
    check(v["before"]["page"][-1][2] <= v["actions"][3]["monotonicMs"] <= v["after"]["page"][0][0],
          "Server action outside clock bracket")
    metrics = v["metrics"]
    first, settled = metrics["first"], metrics["settled"]
    seconds = settled["Timestamp"] - first["Timestamp"]
    samples = [metrics[k] for k in ("first", "early", "settled", "duplicate", "replacement")]
    check(seconds >= 13 and all(a["Timestamp"] < b["Timestamp"] and a["TaskDuration"] <= b["TaskDuration"]
                                and a["JSHeapUsedSize"] > 0 for a, b in zip(samples, samples[1:]))
          and settled["JSHeapUsedSize"] > 0, "CDP window or counter order")
    result["taskWindowSeconds"] = seconds
    result["taskMsPerSecond"] = 1000 * (settled["TaskDuration"] - first["TaskDuration"]) / seconds
    result["heapBytes"] = settled["JSHeapUsedSize"]
    result["heapChangeBytes"] = settled["JSHeapUsedSize"] - first["JSHeapUsedSize"]
    result["editTaskMs"] = 1000 * (metrics["replacement"]["TaskDuration"] - metrics["duplicate"]["TaskDuration"])
    pages = read_report(bundle, index, env)
    if observer != "external":
        frames(v, result)
    if observer == "detailed":
        page, = pages
        check(reference.setdefault("collector", env["collector"]) == env["collector"], "Changed collector")
        result["coverage"] = detailed(page, v["timing"], json.loads(bundle.read(f"{index}/frame-window.json")),
                                      edit=edit, lost_focus=lost_focus)
    else:
        check(not pages, "Unexpected detailed collection")
    flags = info["results"]["01-reconnect-natural-2732"]["flags"]
    result["flags"].extend(f for f in flags if not (lost_focus and f == "review focus"))
    if validation:
        validate_windows(v, result)
    if manifest.get("schema") in (5, 6) or (validation and item["ready"]):
        # A missing pick has no menu wait. Preserve the original failure and
        # the completed observer checks before validating the wait ledger.
        from tools.benchmark_ready import verify
        result["waitsMs"] = verify(v)


def validate_windows(v, result):
    """Check shared page boundaries even for external visits with no scheduler trace."""
    times = {tag: sample["t"] for tag, sample in v["checks"].items()}
    check(times["early"] - times["first"] >= 3000 and times["settled"] - times["early"] >= 10000,
          "Short measurement window")
    events = v["observed"]["events"]
    drawn = {e[2][0]: e[0] for e in events if e[1] == "draw"}
    # Scene events are rounded to integer page milliseconds.
    check(times["duplicate"] - times["postClick"] >= 1600 and
          times["replacement"] - drawn[2] >= 799 and times["deleted"] - drawn[3] >= 1999,
          "Short edit observation")
    if v["workload"] == "journey":
        result["travelSpanMs"] = times["travel-view"] - times["deleted"]
        minimum = 3000 if result["ready"] else 8000
        check(times["travel-away"] - times["deleted"] >= minimum and
              times["travel-view"] - times["travel-away"] >= minimum, "Short travel leg")


def contrasts(visits, arms="XFBD"):
    """One row per block. Keep shared calibration controls and application failures visible."""
    blocks = {}
    for v in visits:
        blocks.setdefault(v["block"], {})[v["arm"]] = v
    matched = {i: b for i, b in blocks.items() if set(b) == set(arms)
               and all(not v["flags"] and v["status"] == "recorded" for v in b.values())}
    comparisons = {}
    if arms == VALIDATION_ARMS:
        comparisons_by_arm = (("readyMinusFixed", "C", "J"), ("editMinusJourney", "J", "E"),
                              ("editMinusFixed", "C", "E"), ("minimalCost", "X", "E"), ("detailCost", "E", "D"))
    else:
        comparisons_by_arm = (("unchanged", "F", "B"), ("minimalCost", "X", "F"), ("detailCost", "B", "D"))
    for label, left, right in comparisons_by_arm:
        if left not in arms or right not in arms:
            continue
        metrics = ["handlerToEligibleMs", "taskMsPerSecond", "heapBytes", "editTaskMs"]
        if left != "X":
            metrics += ["proxyMs", "settledP99Ms"]
            if not label.startswith("editMinus"):
                metrics.append("journeyMaxMs")
        if label == "readyMinusFixed":
            metrics += ["elapsedMs", "travelSpanMs"]
        comparisons[label] = {}
        for metric in metrics:
            rows = [(i, b[left][metric], b[right][metric]) for i, b in matched.items()]
            comparison = pairs(rows)
            order = {left: [], right: []}
            for i, _, _, delta, _ in comparison["raw"]:
                first = left if matched[i][left]["slot"] < matched[i][right]["slot"] else right
                order[first].append(delta)
            comparison["byOrder"] = {arm: describe(values) for arm, values in order.items()}
            comparisons[label][metric] = comparison
    return comparisons, sorted(set(blocks) - set(matched))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_visit(bundle, manifest, item, index, reference, driver_paths=DRIVER):
    driver = manifest.get("driver", {})
    result = dict(item, flags=[], slot=index)
    if item["status"] != "recorded":
        return result
    try:
        check(manifest["cache"] == CACHE_DIGEST and set(driver["files"]) == set(driver_paths)
              and all(len(h) == 64 for h in driver["files"].values())
              and 0 <= manifest["preflightMs"] <= manifest["worldReadyMs"], "Missing input identity")
        visit_result(bundle, manifest, item, index, reference, result)
        if item["observer"] != "external":
            result["settledP99Ms"] = result["settled"]["spacing"]["p99"]
            result["journeyMaxMs"] = result["journey"]["spacing"]["maximum"]
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, OSError, EOFError, StopIteration) as exc:
        result["flags"].append(f"{type(exc).__name__}: {exc}")
    return result


def analyse(bundle, manifest):
    if manifest.get("schema") in (4, 5, 6, 7):
        from tools.benchmark_modes import analyse_modes
        return analyse_modes(bundle, manifest)
    check(manifest["recipe"] == "healthy-edit-b2" and manifest["request"] == request()
          and manifest["lifecycle"] == "shared-world", "Unknown B2 contract")
    plan = schedule()
    check(len(manifest["visits"]) == len(plan), "Truncated schedule")
    reference = {}
    results = []
    driver = manifest.get("driver", {})
    for index, (item, expected) in enumerate(zip(manifest["visits"], plan), 1):
        check(all(item[k] == expected[k] for k in expected if k != "status"), "Schedule drift")
        results.append(read_visit(bundle, manifest, item, index, reference))
    periods = [r["callbackPeriodMs"] for r in results if "callbackPeriodMs" in r]
    if periods:
        centre = median(periods)
        for r in results:
            if abs(r.get("callbackPeriodMs", centre) / centre - 1) > manifest["request"]["maxPeriodVariation"]:
                r["flags"].append("Changed callback cadence")
    comparisons, invalid = contrasts(results)
    complete = not invalid and "failure" not in manifest
    # Include unladen callback cadence as a compatibility guard. It cannot
    # establish physical presentation, particularly on a software renderer.
    reference["cadenceHz"] = round(1000 / median(periods)) if periods else None
    series = digest([manifest["mode"], manifest["request"], driver.get("files"),
                     {k: v for k, v in reference.items() if k not in ("endTick", "lastOrigin")}])
    eligible = complete and driver.get("modified") == []
    summary = dict(complete=complete, planned=len(plan), recorded=sum(v["status"] == "recorded" for v in results),
                   excludedBlocks=invalid, failure=manifest.get("failure"), mode=manifest["mode"],
                   flags={str(v["slot"]): v["flags"] for v in results if v["flags"]},
                   cadenceHz=reference["cadenceHz"],
                   fixedCandidate=eligible,
                   fixedSlots=[v["slot"] for v in results if v["arm"] == "F"]
                              if eligible else [],
                   conclusion="inconclusive", primaryMs=None,
                   reason="Unchanged control. Independent visibility, overhead limits and confirmation absent.")
    return dict(complete=complete, summary=summary, series=series, session=manifest["created"],
                sample=digest([r.get("origin") for r in results]),
                driver=driver.get("head"), environment=reference.get("condition"), visits=results,
                comparisons=comparisons)


def compare(reports):
    """Keep worlds independent. Replaying a ZIP again must never narrow the interval."""
    if any("working" in r for r in reports):
        from tools.benchmark_working import difference
        check(len(reports) == 2 and all("working" in r for r in reports), "Supply two working runs")
        return difference(reports[0]["working"], reports[1]["working"])
    check(reports and all("series" in r for r in reports), "Historical runs have no B2 endpoint")
    check(len({r["series"] for r in reports}) == 1, "Incompatible recipe, observer or machine")
    check(len({r["session"] for r in reports}) == len(reports) == len({r["sample"] for r in reports}),
          "Repeated world")
    check(all(r["summary"].get("comparable", r["summary"]["fixedCandidate"]) for r in reports),
          "Quick, partial, flagged or preview evidence")
    endpoints = [(label, metric) for label, metrics in reports[0]["comparisons"].items() for metric in metrics]
    rows = {}
    for label, metric in endpoints:
        values = [r["comparisons"][label][metric]["change"]["median"] for r in reports]
        interval = median_interval(values, len(endpoints))
        # A repeatable shift on unchanged code is a calibration warning, never a speedup.
        direction = None
        if interval and (interval[0] > 0 or interval[1] < 0):
            direction = "higher" if interval[0] > 0 else "lower"
        rows[label + "." + metric] = dict(worlds=values, estimate=describe(values),
                                      interval95=interval, shift=direction)
    return dict(complete=True, worlds=[r["session"] for r in reports], series=reports[0]["series"],
                costs=rows, conclusion="inconclusive", reason="Control screening only")
