"""Benchmark the current working files or replay saved results."""

import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from time import monotonic
from unittest.mock import patch
import zipfile

from tools.benchmark_evidence import (CACHE_DIGEST, DRIVER, FIXED, MODE_DRIVER, MODES, PLAN,
                                      READY_DRIVER, RETRY, WORKING_DRIVER,
                                      TREE_DIGEST, blob_id, pack, replay)

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ("api", "content", "engine", "web", "net", "data", "config.py", "main.py",
           "start.py", "game_server.py", "__init__.py")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def inventory(revision, *, paths=False):
    tree = git("ls-tree", "-r", "-z", revision, "--", *RUNTIME)
    if sha256(tree).hexdigest() != TREE_DIGEST:
        raise ValueError("Runtime tree differs from the checked-in benchmark recipe")
    if not paths:
        return
    files = {}
    for row in tree.rstrip(b"\0").split(b"\0"):
        header, path = row.split(b"\t", 1)
        files[path.decode()] = header.split()[2].decode()
    return files


def check_checkout(head):
    # Honour normal Git line endings. Reject hidden index changes and additional game inputs.
    if git("rev-parse", "HEAD").decode().strip() != head:
        raise ValueError("Checkout changed during capture")
    if git("status", "--porcelain", "-uno", "--", *RUNTIME):
        raise ValueError("Benchmark requires clean runtime files. Preserve local edits before retrying.")
    _, extra = runtime_paths()
    if extra:
        raise ValueError(f"Unexpected runtime file {os.fsdecode(extra)}")


def runtime_paths():
    # One inventory. -v distinguishes untracked inputs from hidden or unmerged entries.
    rows = git("ls-files", "--cached", "--others", "-v", "-z", "--exclude=__pycache__/",
               "--exclude=data/cache/", "--exclude=data/ge_prices.json",
               "--exclude=data/osrs-dumps/.dumps_cache.pkl", "--", *RUNTIME)
    names = set()
    extra = None
    for row in rows.split(b"\0"):
        if not row:
            continue
        if row.startswith(b"? "):
            extra = extra or row[2:]
        elif not row.startswith(b"H "):
            raise ValueError("Cannot verify skipped, assume-unchanged or unmerged runtime entries")
        names.add(row[2:])
    return sorted(names), extra


def step(times, key, start):
    end = monotonic()
    times[key] = round((end - start) * 1000, 3)
    return end


def working_files(times=None, *, collect=True):
    """Always hash actual bytes. Only capture needs the module and browser source map."""
    times = {} if times is None else times
    start = monotonic()
    names, extra = runtime_paths()
    start = step(times, "gitInventory", start)
    files = {}
    identity = sha256()
    root = os.fspath(ROOT)
    count = 0
    metadata = dumps = other = 0.0
    for raw in names:
        before = monotonic()
        name = os.fsdecode(raw)
        path = os.path.join(root, name)
        if os.path.islink(path):
            raise ValueError(f"Cannot verify linked input {name}")
        opened = monotonic()
        metadata += opened - before
        try:
            with open(path, "rb") as source:
                data = source.read()
        except (FileNotFoundError, IsADirectoryError):
            continue  # Deleted from the working tree.
        if raw.startswith(b"data/osrs-dumps/"):
            dumps += monotonic() - opened
        else:
            other += monotonic() - opened
        identity.update(raw + b"\0" + sha256(data).digest())
        count += 1
        if collect:
            files[name] = blob_id(data.replace(b"\r\n", b"\n")) if name.endswith(".js") else None
    end = monotonic()
    times.update(pathsAndLinks=round(metadata * 1000, 3), readDumps=round(dumps * 1000, 3),
                 readOther=round(other * 1000, 3),
                 hashAndIndex=round((end - start - metadata - dumps - other) * 1000, 3))
    dirty = bool(extra or git("diff", "--name-only", "-z", "HEAD", "--", *RUNTIME))
    step(times, "gitChanges", end)
    return files, identity.hexdigest(), dict(files=count, modified=dirty)


def driver_files(paths=DRIVER):
    return {p: (ROOT / p).read_bytes().replace(b"\r\n", b"\n") for p in paths}


def driver_hashes(driver):
    return {p: sha256(data).hexdigest() for p, data in driver.items()}


def preflight(cache, manifest):
    start = monotonic()
    from api.cache.cache_installer import validate_cache_directory
    from tools.scene_browser import executable

    times = {}
    if manifest.get("schema") in (6, 7):
        manifest["preflightStepsMs"] = times
    start = step(times, "imports", start)
    if os.name == "nt" and getattr(sys, "_is_gil_enabled", lambda: True)():
        raise ValueError("Use py -V:3.15t with the GIL disabled")
    browser = executable()
    if not os.access(browser, os.X_OK):
        raise ValueError("Browser executable is inaccessible")
    manifest["browser"] = browser.name
    start = step(times, "browser", start)
    # Match the browser listener when a prior loopback connection is in TIME_WAIT.
    with socket.create_server(("127.0.0.1", 8080)):
        pass
    if shutil.disk_usage(ROOT).free < 512 << 20:
        raise ValueError("Free at least 512 MiB for benchmark results")
    start = step(times, "portAndDisk", start)
    validate_cache_directory(cache)
    start = step(times, "cacheValidation", start)
    # Include every packed index, not only the five transport reference tables.
    hashes = {}
    for file in sorted(cache.glob("main_file_cache.*")):
        if file.suffix == ".dat2" or (file.suffix.startswith(".idx") and file.suffix[4:].isdigit()):
            with file.open("rb") as source:
                hashes[file.name] = file_digest(source, "sha256").hexdigest()
    fingerprint = sha256("".join(f"{k} {v}\n" for k, v in hashes.items()).encode()).hexdigest()
    if fingerprint != CACHE_DIGEST:
        raise ValueError("Packed cache differs from the fixed 2796 input")
    manifest["cache"] = fingerprint
    start = step(times, "cacheHash", start)
    head = git("rev-parse", "HEAD").decode().strip()
    step(times, "gitHead", start)
    if manifest.get("schema") in (6, 7):
        from tools.benchmark_modes import plan
        files, runtime, inputs = working_files(times)
        start = monotonic()
        manifest.update(runtime=runtime, inputs=inputs, plan=plan(manifest["request"], runtime))
        step(times, "schedule", start)
        print(f"Working files {runtime[:12]} at {head[:10]}" + (" with local changes" if inputs["modified"] else ""))
        paths = WORKING_DRIVER
    else:
        for pin in (FIXED, RETRY):
            inventory(pin)
        files = inventory(head, paths=True)
        check_checkout(head)
        paths = {4: MODE_DRIVER, 5: READY_DRIVER}.get(manifest.get("schema"), DRIVER)
    start = monotonic()
    driver = driver_files(paths)
    start = step(times, "driverRead", start)
    tracked = git("ls-tree", "-r", head, "--", *driver).decode().splitlines()
    start = step(times, "gitDriver", start)
    expected = {row.split("\t")[1]: row.split()[2] for row in tracked}
    modified = [p for p, data in driver.items() if blob_id(data) != expected.get(p)]
    manifest["driver"] = dict(head=head, modified=modified,
                              files=driver_hashes(driver))
    step(times, "driverHash", start)
    if modified:
        print("Local driver preview. Modified inputs:", ", ".join(modified), flush=True)
    return files


def verify_checkout(manifest):
    driver = manifest["driver"]
    times = {}
    if manifest["schema"] in (6, 7):
        manifest["checkoutStepsMs"] = times
        _, runtime, inputs = working_files(times, collect=False)
        start = monotonic()
        head = git("rev-parse", "HEAD").decode().strip()
        step(times, "gitHead", start)
        if runtime != manifest["runtime"] or inputs != manifest["inputs"] or head != driver["head"]:
            raise ValueError("Working files changed during capture. Run again after editing.")
        manifest["verifiedRuntime"] = runtime
    else:
        check_checkout(driver["head"])
    start = monotonic()
    files = driver_files(driver["files"])
    start = step(times, "driverRead", start)
    if driver_hashes(files) != driver["files"]:
        raise ValueError("Driver changed during capture")
    step(times, "driverHash", start)


def show_steps(label, times, total):
    print(f"{label} {total / 1000:.3f}s")
    for key, value in times.items():
        print(f"  {key:<20} {value:>10.2f} ms")
    print(f"  {'other':<20} {max(0, total - sum(times.values())):>10.2f} ms", flush=True)


def run(cache, recipe="healthy-edit-v1", spec=None, *, baseline=None):
    # Keep ignored local caches and launcher overrides out of the measured inputs.
    with (patch.dict(os.environ), patch.object(sys, "dont_write_bytecode", True),
          patch.object(sys, "pycache_prefix", str(ROOT / "rsprox-py" / "logs" / "unused"))):
        for key in ("DATA_DIR", "OSRS_DUMPS_PATH", "COMBAT_DATA_PATH", "MULTIWAY_JSON_PATH",
                    "NPC_SPAWNS_PATH", "PYTHON_RS_WORLD_WORKERS", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            os.environ.pop(key, None)
        return run_checked(cache, recipe, spec, baseline)


def run_checked(cache, recipe, spec=None, baseline=None):
    from config import LOGS_DIR, default_cache_dir
    from tools.verify import browser_slot

    cache = Path(cache or os.environ.get("OSRS_CACHE_2796") or default_cache_dir()).expanduser().resolve()
    if recipe == "preflight":
        from tools.benchmark_modes import configure, recipe as mode_recipe
        manifest = {}
        configure(manifest, mode_recipe("quick", working=True))
        try:
            with browser_slot():
                start = monotonic()
                print("Checking cache 2796 and runtime files...", flush=True)
                preflight(cache, manifest)
                show_steps("Preflight", manifest["preflightStepsMs"], (monotonic() - start) * 1000)
                start = monotonic()
                verify_checkout(manifest)
                show_steps("Recheck", manifest["checkoutStepsMs"], (monotonic() - start) * 1000)
        except (KeyboardInterrupt, Exception) as exc:
            print(f"Input verification stopped ({type(exc).__name__}) {exc}")
            return 1
        print(f"Verified {manifest['inputs']['files']} working files twice. No world or browser started.")
        return 0

    working = False
    if recipe == "validate":
        from tools.benchmark_modes import validation
        spec = validation()
        stage = "B2C"
    elif recipe in MODES:
        from tools.benchmark_modes import recipe as mode_recipe
        spec = spec or mode_recipe("quick" if recipe == "compare" else recipe, working=recipe != "calibration")
        working = spec["version"] == 4
        if spec["mode"] != ("quick" if working and recipe == "compare" else recipe):
            raise ValueError("Mode differs from request")
        stage = f"work-{spec['mode']}-{spec['workload']}" if working else {2: "B2A", 3: "B2B"}[spec["version"]]
    elif recipe in ("healthy-edit-v1", "healthy-edit-b2") and spec is None:
        stage = "B1" if recipe == "healthy-edit-v1" else "B2"
    else:
        raise ValueError("Unsupported benchmark recipe")
    folder = LOGS_DIR / (f"benchmark-{stage}-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    manifest = dict(schema=2, recipe="healthy-edit-v1", created=datetime.now(timezone.utc).isoformat(),
                    mode="Edge" if os.name == "nt" else "software", runtime=TREE_DIGEST,
                    lifecycle="shared-world", visits=[dict(reference=sha, case=case, status="pending")
                                                      for sha, case in PLAN])
    if stage == "B2":
        from tools.benchmark_analysis import request, schedule
        manifest.update(schema=3, recipe=recipe, request=request(), visits=schedule())
    if spec:
        from tools.benchmark_modes import configure
        configure(manifest, spec)
    if stage == "B2C":
        print("Validation on current files. Fixed journey, ready journey and external, minimal, detailed "
              "ready edits. Reverse for block 2. Keep the browser focused.", flush=True)
    elif spec:
        label = "Current working files" if working else "Unchanged F=A and B runtime"
        print(f"{recipe.title()} / {spec['workload']}. {label}. "
              "Explicit walk, replacement, deletion, 3s early and 10s settled. "
              + ("Omitted: " + ", ".join(spec["omitted"]) if spec["omitted"] else "Travel, reconnect and second walk."),
              flush=True)
    required = working and (recipe == "compare" or baseline is not None)
    phase = "preflight"
    try:
        with browser_slot():
            if working:
                from tools.benchmark_working import previous
                before = monotonic()
                manifest["previous"] = previous(folder.parent, spec, baseline, required=required)
                step(manifest, "previousMs", before)
            started = monotonic()
            print("Checking cache 2796 and runtime files...", flush=True)
            files = preflight(cache, manifest)
            manifest["preflightMs"] = round((monotonic() - started) * 1000, 1)
            planned = len(manifest.get("plan", manifest["visits"]))
            print(f"Verified in {manifest['preflightMs']/1000:.2f}s. Preparing one world for {planned} visits.",
                  flush=True)
            phase = "startup"
            from tools.benchmark_capture import capture
            asyncio.run(capture(cache, folder, manifest, files, started))
            manifest.pop("phase", None)
            phase = "checkout"
            before = monotonic()
            verify_checkout(manifest)
            if working or stage == "B2C":
                step(manifest, "checkoutMs", before)
                print(f"Final file checks {manifest['checkoutMs'] / 1000:.2f}s", flush=True)
    except (KeyboardInterrupt, Exception) as exc:
        if spec:
            phase = manifest.pop("phase", phase)
        for item in manifest["visits"]:
            if item["status"] == "running":
                if not spec:
                    phase = "capture"
                item["status"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        manifest["failure"] = {"phase": phase, "type": type(exc).__name__}
        print(f"{stage} {phase} stopped ({type(exc).__name__}) {exc}", flush=True)
    try:
        path = pack(folder, manifest)
        summary = replay(path)
        if working and summary["complete"]:
            from tools.benchmark_working import display
            display(summary)
        else:
            print(json.dumps(summary.get("summary", summary), indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
        print(f"{stage} archive verification failed ({exc}). Keep the local folder {folder}")
        return 1
    with path.open("rb") as stream:
        print("SHA-256", file_digest(stream, "sha256").hexdigest())
    print("Upload only", path)
    if required and "comparison" not in summary["summary"]:
        return 1
    return 0 if summary["complete"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    capture = sub.add_parser("run")
    capture.add_argument("recipe", type=str.lower, choices=("healthy-edit-v1", "healthy-edit-b2", *MODES))
    capture.add_argument("--historical", action="store_true", help="Reproduce the pinned B2A control")
    capture.add_argument("--ready", action="store_true", help="Use B2B readiness (default on working files)")
    capture.add_argument("--baseline", type=Path, help="Compare with this saved working ZIP")
    capture.add_argument("--workload", choices=("edit", "journey"))
    capture.add_argument("--pause-seconds", type=int, help="scheduled break between groups (0–300)")
    capture.add_argument("--cache", type=Path)
    check = sub.add_parser("preflight", help="Time working input checks without starting a world or browser")
    check.add_argument("--cache", type=Path)
    validate = sub.add_parser("validate", help="Check fixed and shortened controls in both orders")
    validate.add_argument("--cache", type=Path)
    sub.add_parser("compare").add_argument("archives", nargs="+", type=Path)
    sub.add_parser("replay").add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.command in ("preflight", "validate"):
        return run(args.cache, args.command)
    if args.command == "run":
        spec = None
        if args.recipe in MODES:
            from tools.benchmark_modes import recipe
            try:
                working = not args.historical and args.recipe != "calibration"
                if args.baseline and not working:
                    parser.error("--baseline requires a working run")
                mode = "quick" if working and args.recipe == "compare" else args.recipe
                spec = recipe(mode, args.workload, args.pause_seconds or 0, ready=args.ready, working=working)
            except ValueError as exc:
                parser.error(str(exc))
        elif args.baseline or args.historical or args.ready or args.workload or args.pause_seconds is not None:
            parser.error("Historical recipes have a fixed workload and schedule")
        return run(args.cache, args.recipe, spec, baseline=args.baseline)
    try:
        if args.command == "compare":
            from tools.benchmark_analysis import compare
            summary = compare([replay(path) for path in args.archives])
        else:
            summary = replay(args.archive)
    except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
        parser.error(f"Invalid benchmark archive ({exc})")
    print(json.dumps(summary, indent=2))
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
