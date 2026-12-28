import asyncio
from contextlib import redirect_stdout
import json
from time import monotonic
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tools import verify


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.directory / "suite.log"
        self.enterContext(redirect_stdout(StringIO()))

    def test_mismatched_cache_overrides_are_rejected(self):
        with patch.dict(os.environ, OSRS_CACHE_2796=str(self.directory),
                        PYTHON_RS_TEST_CACHE=str(self.directory / "other")):
            with self.assertRaisesRegex(ValueError, "different directories"):
                verify.prepare_cache()

    def test_browser_selection_and_lock_release(self):
        self.assertTrue(verify.uses_browser("tests.test_web_welcome_login.WelcomeLoginTests.run_play"))
        self.assertFalse(verify.uses_browser("tests.test_player_queue"))
        with patch.object(Path, "home", return_value=self.directory):
            with self.assertRaisesRegex(ValueError, "failed"):
                with verify.browser_slot():
                    raise ValueError("failed")
            with patch.object(verify, "sleep", side_effect=AssertionError("lock leaked")):
                with verify.browser_slot():
                    pass

    def test_bad_explicit_browser_stops_before_suites(self):
        with patch.object(verify, "browser_slot"), patch.dict(os.environ, PYTHON_RS_CHROMIUM=str(self.directory / "missing")), \
                patch("sys.argv", ["verify", "--full"]), patch.object(verify, "prepare_cache"), \
                patch.object(verify, "run_python") as python, patch.object(verify, "run_node") as node, \
                patch("sys.stderr", StringIO()) as stderr:
            with self.assertRaises(SystemExit):
                verify.main()
            self.assertIn("Chromium launch failed", stderr.getvalue())
            python.assert_not_called()
            node.assert_not_called()

    def test_diagnostics_keep_original_failure_when_browser_is_unresponsive(self):
        from tests.test_web_welcome_login import WelcomeLoginTests

        test = WelcomeLoginTests()
        test.page = Mock(evaluate=AsyncMock(side_effect=TimeoutError("closed")))
        test.tick_times = []
        test.scenario, test.started, test.events = "first", monotonic(), []
        server = Mock()
        server.game.tick = 42
        error = AssertionError("missing widget")
        with patch.dict(os.environ, PYTHON_RS_TEST_LOGS=str(self.directory)):
            asyncio.run(test.report_failure(server, error))
        state = next(self.directory.glob("welcome-*/state.json"))
        self.assertEqual(json.loads(state.read_text())["tick"], 42)
        self.assertEqual(str(error), "missing widget")
        self.assertIn("capture incomplete", error.__notes__[-1])

    def test_full_discovery_runs_live_login_only_in_its_own_stage(self):
        from tests import test_web_welcome_login
        loader = verify._WithoutLiveLogin()
        self.assertEqual(loader.loadTestsFromModule(test_web_welcome_login).countTestCases(), 0)
        live = unittest.TestLoader().loadTestsFromName(verify.LIVE_LOGIN)
        self.assertEqual(live.countTestCases(), 1)
        with patch.object(verify.multiprocessing, "get_context") as context, \
                patch.object(verify, "run_python") as run:
            worker = context.return_value.Process.return_value
            for code, live_ok in ((0, True), (1, True), (0, False)):
                worker.exitcode, run.return_value = code, live_ok
                self.assertEqual(verify.run_full_python(self.directory), code == 0 and live_ok)
                run.assert_called_with([verify.LIVE_LOGIN], self.directory / "welcome.log")

    def test_empty_target_cannot_hide_behind_successful_tests(self):
        with self.assertRaisesRegex(ValueError, "tests.fixtures"):
            verify.run_python(["tests.test_player_queue", "tests.fixtures"], self.log)

    def test_skipped_and_failed_python_tests_keep_diagnostics_and_fail_verification(self):
        def skip():
            raise unittest.SkipTest("missing fixture")

        def fail():
            raise AssertionError("broken invariant")

        for test, reason in ((skip, "missing fixture"), (fail, "broken invariant")):
            with self.subTest(test=test.__name__), patch.object(
                unittest.TestLoader, "discover", return_value=unittest.TestSuite([unittest.FunctionTestCase(test)])
            ):
                self.assertFalse(verify.run_python([], self.log))
                self.assertIn(reason, self.log.read_text())

    def test_successful_node_exit_with_skips_fails_verification(self):
        source = self.directory / "skipped.mjs"
        source.write_text('import test from "node:test"; test.skip("unavailable", () => {});')
        self.assertFalse(verify.run_node([source], self.log))
        self.assertIn("unavailable", self.log.read_text())
