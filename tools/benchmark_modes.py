"""Schemas 4–7. Drive and reconstruct the same bounded sequence from raw visits."""

from math import isfinite
from statistics import median

from tools.benchmark_analysis import VALIDATION_ARMS, contrasts, digest, read_visit, request, schedule
from tools.benchmark_evidence import MODE_DRIVER, MODES, READY_DRIVER, WORKING_DRIVER, check

RECIPE = "healthy-edit-b2a"
READY = "healthy-edit-b2b"
WORKING = "working-edit-v1"
VALIDATION = "validate-edit-v1"


def recipe(mode, workload=None, pause=0, *, ready=False, working=False):
    check(mode in MODES and type(pause) is int and 0 <= pause <= 300, "Invalid mode or pause (0–300 s)")
    if workload is None:
        workload = "journey" if mode in ("full", "calibration") else "edit"
    check(workload in ("edit", "journey"), "Unknown workload")
    check(mode != "full" or workload == "journey", "Full requires the journey workload")
    check(mode != "quick" or not pause, "Quick has only one pair")
    spec = request()
    arms = "XFBD" if mode == "calibration" else "FB"
    blocks = 1 if mode == "quick" else 6
    retries = min(2, blocks)
    spec.update(version=2, analyser=2, mode=mode, workload=workload, arms=arms, blocks=blocks,
                hypothesis="Unchanged production control" if arms == "FB" else spec["hypothesis"],
                retries=retries, retriesPerBlock=1, pauseSeconds=pause, focusSeconds=60, stableMs=1000,
                retryRule="Only verified external focus loss. Restart the entire group in order.",
                invalidation="Exclude whole attempt. Stop on any other failure.",
                budgetSeconds=(blocks + retries) * len(arms) * spec["timeoutSeconds"] + (blocks - 1) * pause,
                omitted=["travel", "same-tab reconnect", "second walk", "worker rebound"]
                if workload == "edit" else [])
    if workload == "edit":
        spec["guards"][1] = "walk and deletion"
    if ready or working:
        from tools.benchmark_ready import POLICY
        spec.update(version=3, analyser=3, readiness=dict(POLICY), setup="clean")
    if working:
        check(mode in ("quick", "full"), "Working runs use Quick or Full")
        for key in ("fixed", "accepted", "candidate", "candidateParent", "runtimeDiff"):
            del spec[key]
        spec.update(version=4, analyser=4, arms="12", hypothesis="Repeated working checkout measurements",
                    method="Descriptive medians across valid visits")
    return spec


def validation():
    """One diagnostic world. Share the minimal edit across observer contrasts."""
    spec = recipe("full", working=True)
    spec.update(version=5, analyser=5, mode="validate", workload="mixed", arms=VALIDATION_ARMS, blocks=2,
                hypothesis="Compare fixed and ready journeys, edit prefix and observer costs",
                method="Paired diagnostic differences by order. One shared world.",
                editOmitted=recipe("quick", working=True)["omitted"])
    spec["budgetSeconds"] = (spec["blocks"] + spec["retries"]) * len(spec["arms"]) * spec["timeoutSeconds"]
    return spec


def plan(spec, runtime):
    if spec["version"] == 5:
        return [dict(block=row["block"], arm=row["arm"], case="natural", reference=runtime,
                     observer=row["observer"], status="pending", ready=row["arm"] != "C",
                     workload="journey" if row["arm"] in "CJ" else "edit")
                for row in schedule(spec)]
    if spec["version"] != 4:
        return schedule(spec)
    return [dict(block=i + 1, arm=arm, observer="minimal", case="natural",
                 status="pending", reference=runtime)
            for i in range(spec["blocks"]) for arm in spec["arms"]]


def configure(manifest, spec):
    schema, name = {2: (4, RECIPE), 3: (5, READY), 4: (6, WORKING), 5: (7, VALIDATION)}[spec["version"]]
    if schema in (6, 7):
        manifest["runtime"] = None  # Preflight binds the actual file digest before the first visit.
    manifest.update(schema=schema, recipe=name, request=spec, plan=plan(spec, manifest.get("runtime")),
                    visits=[], pauses=[])


def verify_focus(v, item, spec):
    focus = v["focus"]
    check(focus == item["focus"] and focus["timeoutSeconds"] == spec["focusSeconds"]
          and focus["stableMs"] == spec["stableMs"], "Focus policy drift")
    end, hidden, active, events = focus["final"]
    check(active and not hidden and focus["seen"] == len(events)
          and all(a[0] <= b[0] for a, b in zip(events, events[1:])), "Incomplete focus history")
    observed = v["observed"]
    log = observed["focusLog"]
    check(events[:len(log)] == log, "Changed focus history")
    lost = (not observed["currentFocus"] or not all(c["focus"] for c in v["checks"].values())
            or any(h or not f or name == "blur" for _, name, h, f in events))
    seen = 0
    last = 0
    for p in focus["pauses"]:
        history = p["history"]
        check(p["recovered"] and last <= p["at"] <= p["stableFrom"] < p["until"] <= end
              and p["until"] - p["stableFrom"] >= spec["stableMs"]
              and spec["stableMs"] - 1 <= p["elapsedMs"] <= spec["focusSeconds"] * 1000
              and history[:len(p["events"])] == p["events"] and history == events[:len(history)]
              and (not history or history[-1][0] <= p["stableFrom"])
              and (p["hidden"] or not p["focused"] or any(h or not f or name == "blur"
                                                          for _, name, h, f in p["events"][seen:])),
              "Unverified recovery")
        seen, last = len(history), p["until"]
    check((not lost or focus["pauses"]) and not any(h or not f or name == "blur"
                                                        for _, name, h, f in events[seen:]), "Missing focus recovery")
    return bool(focus["pauses"])


class Sequence:
    """Only an independently checked focus exclusion can rewind the current group."""

    def __init__(self, manifest):
        self.manifest = manifest
        self.spec = spec = manifest["request"]
        schema = manifest["schema"]
        name, self.paths = {4: (RECIPE, MODE_DRIVER), 5: (READY, READY_DRIVER),
                            6: (WORKING, WORKING_DRIVER), 7: (VALIDATION, WORKING_DRIVER)}[schema]
        expected = validation() if schema == 7 else recipe(
            spec["mode"], spec["workload"], spec["pauseSeconds"], ready=schema == 5, working=schema == 6)
        check(manifest["recipe"] == name and manifest["lifecycle"] == "shared-world"
              and spec == expected
              and manifest["plan"] == plan(spec, manifest.get("runtime")), "Unknown benchmark contract or schedule")
        self.plan = manifest["plan"]
        self.width = len(spec["arms"])
        self.cursor = self.retries = 0
        self.attempt = 1
        self.results = []
        self.exclusions = []
        self.reference = {}
        self.stop = None

    def next_visit(self):
        check(not self.stop and self.cursor < len(self.plan), "Unexpected extra visit")
        return dict(self.plan[self.cursor], attempt=self.attempt)

    def record(self, bundle, item):
        expected = self.next_visit()
        check(all(item[k] == value for k, value in expected.items() if k != "status")
              and item["status"] in ("recorded", "interrupted", "failed"), "Benchmark schedule drift")
        result = read_visit(bundle, self.manifest, item, len(self.results) + 1, self.reference, self.paths)
        self.results.append(result)
        if item["status"] != "recorded":
            self.stop = item["status"]
        elif result["flags"]:
            self.stop = "failed checks"
        elif result["focusLost"]:
            self.exclusions.append(dict(block=item["block"], attempt=self.attempt,
                                        slot=len(self.results), reason="external focus loss"))
            if self.attempt > self.spec["retriesPerBlock"] or self.retries >= self.spec["retries"]:
                self.stop = "retry budget exhausted"
            else:
                self.retries += 1
                self.attempt += 1
                self.cursor -= self.cursor % self.width
        else:
            self.cursor += 1
            if self.cursor % self.width == 0:
                self.attempt = 1
        return result


def analyse_modes(bundle, manifest):
    run = Sequence(manifest)
    for item in manifest["visits"]:
        run.record(bundle, item)
    spec = run.spec
    results = run.results
    periods = [r["callbackPeriodMs"] for r in results if "callbackPeriodMs" in r]
    if periods:
        centre = median(periods)
        for r in results:
            if abs(r.get("callbackPeriodMs", centre) / centre - 1) > spec["maxPeriodVariation"]:
                r["flags"].append("Changed callback cadence")
    excluded = {(e["block"], e["attempt"]) for e in run.exclusions}
    kept = [r for r in results if (r["block"], r["attempt"]) not in excluded]
    comparisons, invalid = contrasts(kept, spec["arms"])
    valid = sorted({r["block"] for r in kept} - set(invalid))
    driver = manifest.get("driver", {})
    pauses = manifest["pauses"]
    finished = run.cursor == len(run.plan)
    if finished:
        check([p["beforeBlock"] for p in pauses] == (list(range(2, spec["blocks"] + 1))
              if spec["pauseSeconds"] else []) and all(p["elapsedMs"] >= spec["pauseSeconds"] * 1000 for p in pauses),
              "Missing scheduled pause")
    elapsed = manifest.get("elapsedMs")
    complete = (finished and not run.stop and not invalid and not any(r["flags"] for r in results)
                and "failure" not in manifest and elapsed is not None and 0 < elapsed <= 1000 * spec["budgetSeconds"])
    timing = dict(preparationMs=manifest.get("worldReadyMs"), elapsedAfterSetupMs=elapsed,
                  betweenGroupsMs=sum(p["elapsedMs"] for p in pauses), focusPauseMs=0, activeMs=0, retryMs=0)
    for r in results:
        wait = sum(p["elapsedMs"] for p in r.get("focus", {}).get("pauses", []))
        timing["focusPauseMs"] += wait
        timing["retryMs" if r["attempt"] > 1 else "activeMs"] += r.get("elapsedMs", 0) - wait
    if manifest["schema"] in (5, 6, 7):
        setup = timing["setupMs"] = manifest.get("setupMs")
        if finished:
            check(setup and setup["preflight"] == manifest["preflightMs"]
                  and all(setup[k] >= 0 for k in ("staticWorld", "parseDumps", "pluginImportsAndBinding", "other"))
                  and abs(sum(setup.values()) - manifest["worldReadyMs"]) < .1, "Invalid setup timings")
        timing["waitsMs"] = [r.get("waitsMs") for r in results]
    if manifest["schema"] in (6, 7) and "preflightStepsMs" in manifest:
        if manifest["schema"] == 6:
            timing["previousMs"] = manifest["previousMs"]
        timing["checkoutMs"] = manifest.get("checkoutMs")
        for phase in ("preflight", "checkout"):
            key = phase + "StepsMs"
            steps = timing[key] = manifest.get(key, {})
            total = manifest.get(phase + "Ms")
            check(all(isfinite(ms) and ms >= 0 for ms in steps.values())
                  and (total is None or sum(steps.values()) <= total + .1), "Invalid input timings")
    ref = run.reference
    ref["cadenceHz"] = round(1000 / median(periods)) if periods else None
    series = digest([manifest["mode"], spec, driver.get("files"),
                     {k: v for k, v in ref.items() if k not in ("endTick", "lastOrigin")}])
    summary = dict(complete=complete, mode=spec["mode"], workload=spec["workload"], omitted=spec["omitted"],
                   backend=manifest["mode"], preview=bool(driver.get("modified")), planned=len(run.plan),
                   recorded=sum(v["status"] == "recorded" for v in results), validBlocks=valid,
                   excludedBlocks=sorted(set(range(1, spec["blocks"] + 1)) - set(valid)),
                   excludedAttempts=run.exclusions, stop=run.stop, failure=manifest.get("failure"),
                   timing=timing, flags={str(v["slot"]): v["flags"] for v in results if v["flags"]},
                   comparable=complete and spec["mode"] != "quick" and driver.get("modified") == [],
                   fixedCandidate=False, fixedSlots=[], primaryMs=None, conclusion="inconclusive",
                   reason="Unchanged runtime. Diagnostic only. No baseline selection or performance verdict.")
    result = dict(complete=complete, summary=summary, series=series, session=manifest["created"],
                  sample=digest([r.get("origin") for r in results]), driver=driver.get("head"),
                  environment=ref.get("condition"), visits=results, comparisons=comparisons)
    if manifest["schema"] == 6:
        from tools.benchmark_working import summarise
        summarise(result, manifest, kept)
    elif manifest["schema"] == 7:
        from tools.benchmark_working import verified_runtime
        if complete:
            verified_runtime(manifest)
        result["runtime"] = manifest["runtime"]
        result["series"] = digest([series, result["runtime"]])
        summary.update(reason="Recipe validation only. One shared world. No fixed selection or verdict.",
                       editOmitted=spec["editOmitted"])
        summary["changes"] = {label: {k: v["change"]["median"] for k, v in metrics.items()
                                      if v["change"]} for label, metrics in comparisons.items()}
    return result
