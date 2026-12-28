"""Prepare the configured OpenRS2 disk cache before opening server listeners."""

import logging
import re
import shutil
import zlib
from contextlib import closing
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from api.cache.cache_store import CacheStore
from config import CACHE_DOWNLOAD_URL, CACHE_ID, CURRENT_REVISION, default_cache_dir
from web.cache_transport import validate_cache

logger = logging.getLogger(__name__)
MIB = 1024 * 1024
DATA_FILE = "main_file_cache.dat2"


def validate_cache_directory(path):
    with closing(CacheStore(path)) as cache:
        validate_cache(cache)
        # The reference hashes live in idx255. Missing individual indexes
        # would otherwise pass validation and fail later during game loading.
        for archive in range(cache.get_group_count(255)):
            if cache.read_group(255, archive) and not cache.get_group_count(archive):
                raise ValueError(f"Missing or empty cache index {archive} in {path}")


def _download(destination):
    logger.info("Downloading OpenRS2 cache %s for revision %s from %s",
                CACHE_ID, CURRENT_REVISION, CACHE_DOWNLOAD_URL)
    with urlopen(CACHE_DOWNLOAD_URL, timeout=60) as response, destination.open("wb") as output:
        while block := response.read(MIB):
            output.write(block)
            if output.tell() > 1024 * MIB:
                raise ValueError("Cache download exceeds 1 GiB")
            if output.tell() % (16 * MIB) == 0:
                logger.info("Downloaded %d MiB", output.tell() // MIB)


def _extract(archive, staging):
    with ZipFile(archive) as source:
        if sum(entry.file_size for entry in source.infolist()) > 2 * 1024 * MIB:
            raise ValueError("Unpacked cache exceeds 2 GiB")
        for entry in source.infolist():
            if entry.filename == "cache/":
                continue
            match = re.fullmatch(r"cache/(main_file_cache\.(?:dat2|idx[0-9]{1,3}))", entry.filename)
            if not match:
                raise ValueError(f"Unexpected cache ZIP entry {entry.filename!r}")
            # Only write regular files by basename. Never apply ZIP paths or permissions.
            target = staging / match[1]
            logger.info("Extracting %s", target.name)
            with source.open(entry) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst, MIB)


def prepare_cache(override=None):
    """Only install a missing default cache. Explicit paths are always read-only."""
    path = Path(override) if override is not None else default_cache_dir()
    if override is not None or (path / DATA_FILE).exists():
        validate_cache_directory(path)
        return path

    path.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path) as directory:
        staging = Path(directory)
        archive = staging / "disk.zip"
        try:
            _download(archive)
            _extract(archive, staging)
            validate_cache_directory(staging)
        except (OSError, HTTPException, BadZipFile, ValueError, RuntimeError, zlib.error) as exc:
            raise OSError(f"Could not install cache {CACHE_ID} from {CACHE_DOWNLOAD_URL}: {exc}") from exc

        # Publish dat2 last so discovery cannot see a half-installed cache.
        if not (path / DATA_FILE).exists():
            for index in staging.glob("main_file_cache.idx*"):
                index.replace(path / index.name)
            (staging / DATA_FILE).replace(path / DATA_FILE)
            logger.info("Installed cache %s in %s", CACHE_ID, path)
        else:
            validate_cache_directory(path)
    return path
