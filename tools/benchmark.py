"""Run the healthy edit control on a verified checkout or replay a benchmark ZIP."""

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
                                      READY_DRIVER, RETRY,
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
    if any(not row.startswith(b"H ") for row in git("ls-files", "-v", "-z", "--", *RUNTIME).split(b"\0") if row):
        raise ValueError("Cannot verify skipped or assume-unchanged runtime files")
    extra = git("ls-files", "--others", "-z", "--exclude=__pycache__/", "--exclude=data/cache/",
                "--exclude=data/ge_prices.json", "--exclude=data/osrs-dumps/.dumps_cache.pkl", "--", *RUNTIME)
    if extra:
        name = os.fsdecode(extra.partition(b"\0")[0])
        raise ValueError(f"Unexpected runtime file {name}")


def driver_files(paths=DRIVER):
    return {p: (ROOT / p).read_bytes().replace(b"\r\n", b"\n") for p in paths}


def driver_hashes(driver):
    return {p: sha256(data).hexdigest() for p, data in driver.items()}


def preflight(cache, manifest):
    from api.cache.cache_installer import validate_cache_directory
    from tools.scene_browser import executable

    if os.name == "nt" and getattr(sys, "_is_gil_enabled", lambda: True)():
        raise ValueError("Use py -V:3.15t with the GIL disabled")
    browser = executable()
    if not os.access(browser, os.X_OK):
        raise ValueError("Browser executable is inaccessible")
    manifest["browser"] = browser.name
    # Match the browser listener when a prior loopback connection is in TIME_WAIT.
    with socket.create_server(("127.0.0.1", 8080)):
        pass
    if shutil.disk_usage(ROOT).free < 512 << 20:
        raise ValueError("Free at least 512 MiB for benchmark results")
    validate_cache_directory(cache)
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
    head = git("rev-parse", "HEAD").decode().strip()
    for pin in (FIXED, RETRY):
        inventory(pin)
    files = inventory(head, paths=True)
    check_checkout(head)
    driver = driver_files({4: MODE_DRIVER, 5: READY_DRIVER}.get(manifest.get("schema"), DRIVER))
    tracked = git("ls-tree", "-r", head, "--", *driver).decode().splitlines()
    expected = {row.split("\t")[1]: row.split()[2] for row in tracked}
    modified = [p for p, data in driver.items() if blob_id(data) != expected.get(p)]
    manifest["driver"] = dict(head=head, modified=modified,
                              files=driver_hashes(driver))
    if modified:
        print("Local driver preview. Modified inputs:", ", ".join(modified), flush=True)
    return files


def run(cache, recipe="healthy-edit-v1", spec=None):
    # Keep ignored local caches and launcher overrides out of the measured inputs.
    with patch.dict(os.environ), patch.object(sys, "dont_write_bytecode", True):
        for key in ("DATA_DIR", "OSRS_DUMPS_PATH", "COMBAT_DATA_PATH", "MULTIWAY_JSON_PATH",
                    "NPC_SPAWNS_PATH", "PYTHON_RS_WORLD_WORKERS", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            os.environ.pop(key, None)
        return run_checked(cache, recipe, spec)


def run_checked(cache, recipe, spec=None):
    from config import LOGS_DIR, default_cache_dir
    from tools.verify import browser_slot

    cache = Path(cache or os.environ.get("OSRS_CACHE_2796") or default_cache_dir()).expanduser().resolve()
    if recipe in MODES:
        from tools.benchmark_modes import recipe as mode_recipe
        spec = spec or mode_recipe(recipe)
        if spec["mode"] != recipe:
            raise ValueError("Mode differs from request")
        stage = "B2B" if spec.get("version") == 3 else "B2A"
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
        print(f"{spec['mode'].title()} / {spec['workload']}. Unchanged F=A and B runtime. "
              "Explicit walk, replacement, deletion, 3s early and 10s settled. "
              + ("Omitted: " + ", ".join(spec["omitted"]) if spec["omitted"] else "Travel, reconnect and second walk."),
              flush=True)
    phase = "preflight"
    try:
        with browser_slot(), patch.object(sys, "pycache_prefix", str(folder / "unused")):
            started = monotonic()
            print("Checking cache 2796, both reference trees and this checkout...", flush=True)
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
            check_checkout(manifest["driver"]["head"])
            if driver_hashes(driver_files(manifest["driver"]["files"])) != manifest["driver"]["files"]:
                raise ValueError("Driver changed during capture")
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
        print(json.dumps(summary.get("summary", summary), indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
        print(f"{stage} archive verification failed ({exc}). Keep the local folder {folder}")
        return 1
    with path.open("rb") as stream:
        print("SHA-256", file_digest(stream, "sha256").hexdigest())
    print("Upload only", path)
    return 0 if summary["complete"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    capture = sub.add_parser("run")
    capture.add_argument("recipe", type=str.lower, choices=("healthy-edit-v1", "healthy-edit-b2", *MODES))
    capture.add_argument("--ready", action="store_true", help="B2B bounded readiness and setup timings")
    capture.add_argument("--workload", choices=("edit", "journey"))
    capture.add_argument("--pause-seconds", type=int, help="scheduled break between groups (0–300)")
    capture.add_argument("--cache", type=Path)
    sub.add_parser("compare").add_argument("archives", nargs="+", type=Path)
    sub.add_parser("replay").add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        spec = None
        if args.recipe in MODES:
            from tools.benchmark_modes import recipe
            try:
                spec = recipe(args.recipe, args.workload, args.pause_seconds or 0, ready=args.ready)
            except ValueError as exc:
                parser.error(str(exc))
        elif args.ready or args.workload or args.pause_seconds is not None:
            parser.error("Historical recipes have a fixed workload and schedule")
        return run(args.cache, args.recipe, spec)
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
