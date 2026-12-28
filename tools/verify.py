"""Run the existing regression suites with concise results and complete local logs."""

import argparse
import errno
import multiprocessing
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import closing, contextmanager, nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from time import monotonic, sleep


def prepare_cache():
    from api.cache.cache_store import CacheStore
    from web.cache_transport import validate_cache

    keys = ("OSRS_CACHE_2796", "PYTHON_RS_TEST_CACHE")
    paths = {Path(os.environ[key]).expanduser().resolve() for key in keys if os.environ.get(key)}
    if len(paths) > 1:
        raise ValueError("OSRS_CACHE_2796 and PYTHON_RS_TEST_CACHE point to different directories")
    if paths:
        path = paths.pop()
    else:
        from tools.browser_test_config import TEST_CACHE
        path = TEST_CACHE
    if path is None:
        raise ValueError("Set OSRS_CACHE_2796 to the extracted cache directory")
    with closing(CacheStore(path)) as store:
        validate_cache(store)
    for key in keys:
        os.environ[key] = str(path)


@contextmanager
def browser_slot():
    """Serialize CPU-heavy browser suites across checkouts for this user."""
    path = Path.home() / ".cache" / "python-rs" / "browser-tests.lock"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            acquire = lambda: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            acquire = lambda: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        waiting = False
        while True:
            try:
                acquire()
                break
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EAGAIN):
                    raise
                if not waiting:
                    print("Waiting for another browser verification run to finish", flush=True)
                    waiting = True
                sleep(1)
        yield


def uses_browser(name):
    module = name.split(".")[1]
    file = Path("tests") / (module + ".py")
    return file.is_file() and "from playwright." in file.read_text(encoding="utf-8")


def prepare_browser():
    """Launch once up front so a broken launcher cannot waste a full suite."""
    from playwright.sync_api import Error, sync_playwright
    from tools.browser_test_config import cached_chromium

    explicit = os.environ.get("PYTHON_RS_CHROMIUM")
    candidates = [explicit] if explicit else [None, str(cached_chromium()), shutil.which("chromium")]
    errors = []
    with sync_playwright() as playwright:
        for executable in dict.fromkeys(candidates):
            if executable and not explicit and not Path(executable).is_file():
                continue
            try:
                browser = playwright.chromium.launch(executable_path=executable)
            except Error as error:
                errors.append(f"{executable or 'Playwright'}: {str(error).splitlines()[0]}")
                continue
            print(f"Chromium {browser.version} ({executable or 'Playwright'})", flush=True)
            browser.close()
            if executable:
                os.environ["PYTHON_RS_CHROMIUM"] = executable
            return
    raise ValueError("Chromium launch failed. " + " | ".join(errors) +
                     ". Check PYTHON_RS_CHROMIUM or run python -m playwright install chromium. "
                     "Linux x86-64 fallback: python -m tools.browser_test_config")


LIVE_LOGIN = "tests.test_web_welcome_login"


class _WithoutLiveLogin(unittest.TestLoader):
    """Leave the live server module for its own fresh process."""

    def loadTestsFromModule(self, module, **kwargs):
        if module.__name__ == LIVE_LOGIN:
            return self.suiteClass()
        return super().loadTestsFromModule(module, **kwargs)


def _run_regular_suite(log):
    if not run_python([], log, loader=_WithoutLiveLogin()):
        raise SystemExit(1)


def run_full_python(logs):
    # Release discovery fixtures, caches and browser processes before live login.
    worker = multiprocessing.get_context("spawn").Process(
        target=_run_regular_suite, args=(logs / "python.log",))
    worker.start()
    worker.join()
    live_ok = run_python([LIVE_LOGIN], logs / "welcome.log")
    return worker.exitcode == 0 and live_ok


def run_python(names, log, *, loader=None):
    start = monotonic()
    with log.open("w") as output, redirect_stdout(output), redirect_stderr(output):
        loader = loader or unittest.TestLoader()
        if names:
            groups = [loader.loadTestsFromName(name) for name in names]
            for name, group in zip(names, groups):
                if not group.countTestCases():
                    raise ValueError(f"No tests selected by {name}")
            suite = unittest.TestSuite(groups)
        else:
            suite = loader.discover("tests", top_level_dir=".")
        planned = suite.countTestCases()
        result = unittest.TextTestRunner(stream=output, verbosity=2, durations=10).run(suite)
    print(f"Python {result.testsRun}/{planned} run, {len(result.failures)} failures, "
          f"{len(result.errors)} errors, {len(result.skipped)} skipped in {monotonic()-start:.1f}s")
    for case, detail in (result.errors + result.failures + result.skipped)[:5]:
        lines = detail.split("Welcome diagnostics:", 1)[0].strip().splitlines()
        lines = [line for line in lines if line and not line.startswith(("Call log:", "  - "))]
        print(case.id(), lines[-1][:200] if lines else "")
    for path in log.parent.glob("welcome-*/state.json"):
        print(f"Welcome diagnostics {path}")
    return planned > 0 and result.testsRun == planned and result.wasSuccessful() and not result.skipped


def run_node(files, log):
    if not files:
        raise ValueError("No Node test files found")
    start = monotonic()
    with log.open("w") as output:
        process = subprocess.run(["node", "--test", "--test-reporter=tap", *files],
                                 stdout=output, stderr=subprocess.STDOUT)
    counts = {key: int(value) for key, value in
              re.findall(r"^# (tests|pass|fail|skipped|cancelled|todo) (\d+)$", log.read_text(), re.M)}
    print(f"Node {counts.get('pass', 0)}/{counts.get('tests', 0)} passed, "
          f"{counts.get('skipped', 0)} skipped in {monotonic()-start:.1f}s", flush=True)
    return process.returncode == 0 and counts.get("tests", 0) > 0 and counts.get("pass") == counts["tests"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="discover all Python and Node tests")
    parser.add_argument("targets", nargs="*", help="dotted unittest names and/or tests/*.mjs files")
    args = parser.parse_args()
    if args.full == bool(args.targets):
        parser.error("Choose --full or supply test targets")
    files = sorted(Path("tests").glob("*.mjs")) if args.full else []
    names = []
    for target in args.targets:
        if target.endswith(".mjs"):
            files.append(Path(target))
        elif target.startswith("tests."):
            names.append(target)
        else:
            parser.error(f"Expected a dotted test name or .mjs file, got {target}")
    logs = Path(tempfile.mkdtemp(prefix="python-rs-verify-"))
    print(f"Logs {logs}", flush=True)
    try:
        if args.full or names:
            prepare_cache()
        browser = args.full or any(map(uses_browser, names))
        with browser_slot() if browser else nullcontext():
            if browser:
                prepare_browser()
            os.environ["PYTHON_RS_TEST_LOGS"] = str(logs)
            node_ok = run_node(files, logs / "node.log") if args.full or files else True
            if args.full:
                python_ok = run_full_python(logs)
            else:
                python_ok = run_python(names, logs / "python.log") if names else True
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0 if node_ok and python_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
