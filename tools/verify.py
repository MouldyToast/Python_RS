"""Run the existing regression suites with concise results and complete local logs."""

import argparse
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from time import monotonic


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


def run_python(names, log):
    start = monotonic()
    with log.open("w") as output, redirect_stdout(output), redirect_stderr(output):
        loader = unittest.TestLoader()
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
        print(case.id(), detail.strip().splitlines()[-1][:200] if detail.strip() else "")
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
        node_ok = run_node(files, logs / "node.log") if args.full or files else True
        python_ok = run_python(names, logs / "python.log") if args.full or names else True
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0 if node_ok and python_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
