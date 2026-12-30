"""Reproduce the healthy edit control in isolated Git exports or replay a B1 ZIP."""

import argparse
from datetime import datetime, timezone
from hashlib import file_digest, sha1, sha256
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import zipfile

from tools.benchmark_evidence import CACHE_DIGEST, FIXED, RETRY, PLAN, TREE_DIGEST, pack, replay

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ("api", "content", "engine", "web", "net", "data", "config.py", "main.py",
           "start.py", "game_server.py", "__init__.py")
DRIVER = ("browser_probe.py", "tests/__init__.py", "tests/test_web_welcome_login.py",
          "tools/__init__.py", "tools/browser_test_config.py", "tools/browser_probe.mjs",
          "tools/browser_report.py", "tools/browser_summary.py", "tools/scene_hooks.py",
          "tools/scene_browser.py", "tools/scene_transitions.py", "tools/scene_probe.py", "tools/verify.py",
          "tools/benchmark_capture.py", "tools/benchmark_evidence.py", "tools/benchmark.py")


def blob_id(data):
    return sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-c", "core.autocrlf=false", *args], cwd=ROOT)


def inventory(revision):
    tree = git("ls-tree", "-r", "-z", revision, "--", *RUNTIME)
    if sha256(tree).hexdigest() != TREE_DIGEST:
        raise ValueError("Runtime tree differs from the checked-in B1 recipe")
    files = {}
    for row in tree.rstrip(b"\0").split(b"\0"):
        header, path = row.split(b"\t", 1)
        files[path.decode()] = header.split()[2].decode()
    return files


def export(root, revision, files, driver):
    """Only the pinned source roots and the frozen driver enter the child."""
    archive = root / "source.zip"
    git("archive", "--format=zip", "-0", "-o", str(archive), revision, "--", *RUNTIME)
    with zipfile.ZipFile(archive) as bundle:
        if {p for p in bundle.namelist() if not p.endswith("/")} != files.keys():
            raise ValueError("Unexpected runtime export members")
        for name, blob in files.items():
            data = bundle.read(name)
            if blob_id(data) != blob:
                raise ValueError(f"Export differs from Git at {name}")
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    archive.unlink()
    for name, data in driver.items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)


def launch(root, out, cache, revision, case):
    env = os.environ.copy()
    for key in ("DATA_DIR", "OSRS_DUMPS_PATH", "COMBAT_DATA_PATH", "MULTIWAY_JSON_PATH",
                "NPC_SPAWNS_PATH", "PYTHON_RS_WORLD_WORKERS", "GIT_DIR", "GIT_WORK_TREE"):
        env.pop(key, None)
    env.update(OSRS_CACHE_2796=str(cache), PYTHON_RS_TEST_CACHE=str(cache))
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    # No inherited PYTHONPATH. The parent owns Ctrl+C and waits for normal teardown.
    args = [sys.executable, "-E", "-B", "-m", "tools.benchmark_capture", str(out), revision, case]
    with subprocess.Popen(args, cwd=root, env=env, **options) as child:
        try:
            # Poll in short intervals so the Windows console can deliver Ctrl+C.
            deadline = monotonic() + 600
            while child.poll() is None:
                if monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(args, 600)
                try:
                    child.wait(timeout=.25)
                except subprocess.TimeoutExpired:
                    continue
            if child.returncode:
                raise RuntimeError("Visit process failed")
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            (out / "stop").touch()
            try:
                child.wait(timeout=90)
            except subprocess.TimeoutExpired:
                # Only this visit owns the new process group and browser profile.
                if os.name == "nt":
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(child.pid)], check=True)
                else:
                    import signal
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
            raise


def preflight(cache, manifest):
    from api.cache.cache_installer import validate_cache_directory
    from tools.scene_browser import executable

    if os.name == "nt" and getattr(sys, "_is_gil_enabled", lambda: True)():
        raise ValueError("Use py -V:3.15t with the GIL disabled")
    browser = executable()
    if not os.access(browser, os.X_OK):
        raise ValueError("Browser executable is inaccessible")
    manifest["browser"] = browser.name
    with socket.socket() as check:
        check.bind(("127.0.0.1", 8080))
    if shutil.disk_usage(ROOT).free < 512 << 20:
        raise ValueError("Free at least 512 MiB for B1 results")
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
    files = inventory(FIXED)
    inventory(RETRY)
    driver = {p: (ROOT / p).read_bytes().replace(b"\r\n", b"\n") for p in DRIVER}
    head = git("rev-parse", "HEAD").decode().strip()
    tracked = git("ls-tree", "-r", head, "--", *DRIVER).decode().splitlines()
    expected = {row.split("\t")[1]: row.split()[2] for row in tracked}
    modified = [p for p, data in driver.items() if blob_id(data) != expected.get(p)]
    manifest["driver"] = dict(head=head, modified=modified,
                              files={p: sha256(data).hexdigest() for p, data in driver.items()})
    if modified:
        print("Local driver preview. Modified inputs:", ", ".join(modified), flush=True)
    return files, driver


def run(cache):
    from config import LOGS_DIR, default_cache_dir
    from tools.verify import browser_slot

    cache = Path(cache or os.environ.get("OSRS_CACHE_2796") or default_cache_dir()).expanduser().resolve()
    folder = LOGS_DIR / ("benchmark-B1-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    manifest = dict(schema=1, recipe="healthy-edit-v1", created=datetime.now(timezone.utc).isoformat(),
                    mode="Edge" if os.name == "nt" else "software", runtime=TREE_DIGEST,
                    visits=[dict(commit=sha, case=case, status="pending") for sha, case in PLAN])
    phase = "preflight"
    current = None
    try:
        with browser_slot():
            files, driver = preflight(cache, manifest)
            print("B1 healthy edit. Keep the browser focused. No performance verdict.", flush=True)
            for index, current in enumerate(manifest["visits"], 1):
                revision, case = current["commit"], current["case"]
                print(f"Visit {index}/{len(PLAN)} {revision[:8]} {case}", flush=True)
                out = folder / str(index)
                out.mkdir()
                phase = "export"
                with TemporaryDirectory(prefix="b1-") as work:
                    root = Path(work)
                    if shutil.disk_usage(root).free < 512 << 20:
                        raise ValueError("Free at least 512 MiB for temporary exports")
                    export(root, revision, files, driver)
                    phase = "capture"
                    launch(root, out, cache, revision, case)
                    phase = "cleanup"
                current["status"] = "recorded"
                current = None
    except (KeyboardInterrupt, Exception) as exc:
        if current is not None:
            current["status"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        manifest["failure"] = {"phase": phase, "type": type(exc).__name__}
        print(f"B1 {phase} stopped ({type(exc).__name__}) {exc}", flush=True)
    path = pack(folder, manifest)
    try:
        summary = replay(path)
        print(json.dumps(summary, indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
        print(f"B1 archive verification failed ({exc}). Keep the local folder {folder}")
        return 1
    with path.open("rb") as stream:
        print("SHA-256", file_digest(stream, "sha256").hexdigest())
    print("Upload only", path)
    return 0 if summary["complete"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    capture = sub.add_parser("run")
    capture.add_argument("recipe", choices=("healthy-edit-v1",))
    capture.add_argument("--cache", type=Path)
    sub.add_parser("replay").add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        return run(args.cache)
    try:
        summary = replay(args.archive)
    except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile) as exc:
        parser.error(f"Invalid B1 archive ({exc})")
    print(json.dumps(summary, indent=2))
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
