from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import config
from api.cache import cache_installer as installer


def archive(*names):
    stream = BytesIO()
    with ZipFile(stream, "w") as source:
        source.mkdir("cache/")
        for name in names:
            source.writestr(name, b"new")
    stream.seek(0)
    return stream


class CacheInstallerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.cache = self.root / "cache"
        self.enterContext(patch.multiple(config, CACHE_DIR=self.cache, DATA_DIR=self.root / "data"))
        self.request = self.enterContext(patch.object(installer, "urlopen"))

    def test_first_run_then_offline_reuse(self):
        self.cache.mkdir()
        note = self.cache / "GAME_CACHE_HERE.txt"
        note.write_text("keep")
        self.request.return_value = archive("cache/main_file_cache.dat2", "cache/main_file_cache.idx255")
        with patch.object(installer, "validate_cache") as validate:
            self.assertEqual(installer.prepare_cache(), self.cache)
            self.assertEqual(installer.prepare_cache(), self.cache)
            self.assertEqual(validate.call_count, 2)
        self.request.assert_called_once_with(config.CACHE_DOWNLOAD_URL, timeout=60)
        self.assertIn(f"/{config.GAME_CACHE['cache']}/", config.CACHE_DOWNLOAD_URL)
        self.assertEqual(note.read_text(), "keep")
        self.assertEqual((self.cache / installer.DATA_FILE).read_bytes(), b"new")
        self.assertEqual(len(list(self.cache.iterdir())), 3)

    def test_explicit_missing_cache_never_downloads(self):
        path = self.root / "custom"
        with self.assertRaises(FileNotFoundError):
            installer.prepare_cache(path)
        self.request.assert_not_called()
        self.assertFalse(path.exists())
        self.assertFalse(self.cache.exists())

    def test_custom_and_fallback_caches_are_used_in_place(self):
        fallback = config.DATA_DIR / "cache"
        fallback.mkdir(parents=True)
        (fallback / installer.DATA_FILE).touch()
        custom = self.root / "other"
        with patch.object(installer, "validate_cache_directory") as validate:
            self.assertEqual(installer.prepare_cache(), fallback)
            validate.assert_called_once_with(fallback)
            self.assertEqual(installer.prepare_cache(custom), custom)
            validate.assert_called_with(custom)
        self.request.assert_not_called()
        self.assertFalse(self.cache.exists())

    def test_missing_index_prevents_publication(self):
        self.request.return_value = archive("cache/main_file_cache.dat2", "cache/main_file_cache.idx255")
        with patch.object(installer, "CacheStore") as store, patch.object(installer, "validate_cache"):
            store.return_value.get_group_count.side_effect = [1, 0]
            with self.assertRaisesRegex(OSError, "Missing or empty cache index"):
                installer.prepare_cache()
            store.return_value.close.assert_called_once()
        self.assertFalse(list(self.cache.iterdir()))

    def test_invalid_local_cache_is_untouched(self):
        self.cache.mkdir()
        data = self.cache / installer.DATA_FILE
        data.write_bytes(b"old")
        with self.assertRaisesRegex(ValueError, "does not match"):
            installer.prepare_cache()
        self.request.assert_not_called()
        self.assertEqual(data.read_bytes(), b"old")

    def test_unsafe_corrupt_and_wrong_snapshot_leave_no_files(self):
        for response in (archive("cache/../../escape"), BytesIO(b"incomplete"),
                         archive("cache/main_file_cache.dat2")):
            with self.subTest(response=response):
                self.request.return_value = response
                with self.assertRaises(OSError):
                    installer.prepare_cache()
                self.assertEqual(list(self.cache.iterdir()), [])
                self.assertFalse((self.root / "escape").exists())

    def test_network_failure_and_interrupt_clean_up(self):
        for error in (TimeoutError, KeyboardInterrupt):
            with self.subTest(error=error):
                response = MagicMock()
                response.read.side_effect = [b"partial", error]
                self.request.return_value.__enter__.return_value = response
                with self.assertRaises(OSError if error is TimeoutError else KeyboardInterrupt):
                    installer.prepare_cache()
                self.assertEqual(list(self.cache.iterdir()), [])

    def test_catalogues_must_match_both_settings(self):
        config.require_cache_snapshot(config.GAME_CACHE, "Definitions")
        for key in ("revision", "cache"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                config.require_cache_snapshot({**config.GAME_CACHE, key: -1}, "Definitions")
