import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from api.db.jdbc.foreign_postmaster_pid import ForeignPostmasterPid


class ForeignPostmasterPidTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.pid = self.directory / "postmaster.pid"

    def write(self, path):
        self.pid.write_text(f"21384\n{path}\n1793827056\n61079\n\nlocalhost\n", encoding="utf-8")

    def test_copied_lock_is_removed_only_from_the_copy(self):
        original = self.directory / "original"
        original.mkdir()
        self.write(original)
        other = original / "postmaster.pid"
        other.write_bytes(self.pid.read_bytes())
        self.assertEqual(ForeignPostmasterPid.clear_if_foreign(self.directory), str(original))
        self.assertFalse(self.pid.exists())
        self.assertTrue(other.exists())

    def test_local_lock_kept_regardless_of_slash_direction(self):
        for path in (str(self.directory).replace("/", "\\"), self.directory.as_posix() + "/"):
            self.write(path)
            self.assertIsNone(ForeignPostmasterPid.clear_if_foreign(self.directory))
            self.assertTrue(self.pid.exists())

    def test_case_sensitivity_follows_the_platform(self):
        self.write(str(self.directory).swapcase())
        ForeignPostmasterPid.clear_if_foreign(self.directory)
        self.assertEqual(self.pid.exists(), os.name == "nt")

    def test_no_lock(self):
        self.assertIsNone(ForeignPostmasterPid.clear_if_foreign(self.directory))

    def test_lock_without_a_directory_is_left_alone(self):
        for contents in ("21384\n", "21384\n   \n"):
            self.pid.write_text(contents, encoding="utf-8")
            self.assertIsNone(ForeignPostmasterPid.clear_if_foreign(self.directory))
            self.assertTrue(self.pid.exists())
