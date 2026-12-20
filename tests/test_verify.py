from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
