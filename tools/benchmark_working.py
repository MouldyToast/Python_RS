"""Descriptive comparisons of working files. Never promote a development run."""

from hashlib import file_digest
from statistics import median
import zipfile
import re

from tools.benchmark_analysis import digest
from tools.benchmark_evidence import check, replay


def previous(folder, spec, path=None, *, required=False):
    """Select by launch order and schedule, never by performance or runtime hash."""
    pattern = f"benchmark-work-{spec['mode']}-{spec['workload']}-*.zip"
    for source in [path] if path else sorted(folder.glob(pattern), reverse=True):
        try:
            with source.open("rb") as stream:
                sha = file_digest(stream, "sha256").hexdigest()
                report = replay(stream)
            before = report.get("working")
            check(before and before["metrics"], "Need a complete working run")
            check(before["schedule"] == digest(spec), "Different workload or schedule")
        except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
            if path:
                raise ValueError(f"Invalid baseline {source.name} ({exc})") from exc
            print(f"Skipping {source.name} ({exc})")
            continue
        print(f"Previous run {source.name} ({before['runtime'][:12]})", flush=True)
        return dict(before, archiveSha256=sha)
    check(not required, "No previous run. Run quick once for this workload before compare.")


def difference(before, after):
    check(before["metrics"] and after["metrics"], "Incomplete working run")
    check(before["session"] != after["session"] and before["sample"] != after["sample"], "Repeated world")
    for key in ("schedule", "driver", "conditions"):
        check(before[key] == after[key], f"Different {key}")
    check(before["metrics"].keys() == after["metrics"].keys(), "Different metrics")
    changes = {}
    for key, value in after["metrics"].items():
        base = before["metrics"][key]
        delta = value - base
        changes[key] = dict(before=base, after=value, change=delta,
                            percent=100 * delta / base if base else None)
    return dict(complete=True, before=before["runtime"], after=after["runtime"],
                sameRuntime=before["runtime"] == after["runtime"], changes=changes,
                conclusion="Descriptive only")


def verified_runtime(manifest):
    runtime = manifest["runtime"]
    check(isinstance(runtime, str) and re.fullmatch("[0-9a-f]{64}", runtime)
          and manifest["verifiedRuntime"] == runtime, "Unverified working tree")


def summarise(result, manifest, kept):
    summary = result["summary"]
    spec = manifest["request"]
    runtime = manifest["runtime"]
    metrics = {}
    if result["complete"]:
        verified_runtime(manifest)
        metrics["setupMs"] = manifest["worldReadyMs"]
        for key in ("elapsedMs", "proxyMs", "settledP99Ms", "journeyMaxMs", "taskMsPerSecond", "heapBytes"):
            metrics[key] = median(v[key] for v in kept)
        if spec["workload"] == "journey":
            metrics["travelMs"] = median(v["waitsMs"]["travel-away"] + v["waitsMs"]["travel-view"]
                                         for v in kept)
    # Route and import hashes must agree within a run. Across runs the game is the variable.
    cadence = round(1000 / median(v["callbackPeriodMs"] for v in kept)) if metrics else None
    current = result["working"] = dict(
        runtime=runtime, head=result["driver"], inputs=manifest.get("inputs"),
        session=result["session"], sample=result["sample"], schedule=digest(spec),
        driver=digest(manifest.get("driver", {}).get("files")),
        conditions=digest([manifest.get("cache"), result["environment"], manifest["mode"], cadence]),
        metrics=metrics)
    summary.update(comparable=False, reason="Development measurements only. No baseline promotion.")
    result["previous"] = manifest.get("previous")
    if metrics and result["previous"]:
        try:
            summary["comparison"] = difference(result["previous"], current)
        except ValueError as exc:
            summary["incompatible"] = str(exc)


def display(report):
    summary = report["summary"]
    changes = summary.get("comparison", {}).get("changes", {})
    if "incompatible" in summary:
        print("Comparison unavailable.", summary["incompatible"])
    elif not changes:
        print("First measurement for this schedule. Repeat the command after editing.")
    elif summary["comparison"]["sameRuntime"]:
        print("Same runtime. Differences show repeat variation.")
    print(f"{'Measurement':<27} {'Current':>11}" + (f" {'Previous':>11} {'Change':>10}" if changes else ""))
    labels = dict(setupMs="World ready (s)", elapsedMs="Visit (s)", proxyMs="Edit to render return (ms)",
                  settledP99Ms="Settled gap p99 (ms)", journeyMaxMs="Longest draw gap (ms)",
                  taskMsPerSecond="Browser tasks (ms/s)", heapBytes="JS heap (MiB)", travelMs="Travel waits (s)")
    for key, value in report["working"]["metrics"].items():
        scale = {"setupMs": 1000, "elapsedMs": 1000, "travelMs": 1000, "heapBytes": 1048576}.get(key, 1)
        row = f"{labels[key]:<27} {value / scale:>11.2f}"
        if changes:
            pct = changes[key]["percent"]
            row += f" {changes[key]['before'] / scale:>11.2f}" + (f" {pct:>+9.1f}%" if pct is not None else "        n/a")
        print(row)
    print("Visit medians except setup. Negative changes mean less time or memory. Descriptive only.")
