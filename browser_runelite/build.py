"""Build the browser bootstrap from the revision 239 RuneLite JAR."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
RUNELITE = HERE.parent / "runelite-offline.jar.gz"
ASM_URL = "https://repo.maven.apache.org/maven2/org/ow2/asm/asm/9.7.1/asm-9.7.1.jar"
ASM_SHA256 = "8cadd43ac5eb6d09de05faecca38b917a040bb9139c7edeb4cc81c740b713281"


def extract_cache(archive_path, cache_dir):
    cache_dir.mkdir()
    with ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            name = Path(entry.filename).name
            if not re.fullmatch(r"main_file_cache\.(dat2|idx\d+)", name):
                continue
            with archive.open(entry) as source, (cache_dir / name).open("xb") as target:
                shutil.copyfileobj(source, target)
    for expected in ("main_file_cache.dat2", "main_file_cache.idx255"):
        if not (cache_dir / expected).is_file():
            raise ValueError(f"Missing {expected} in the OpenRS2 cache ZIP")


def build(cache_zip, asm_jar, compiler, xtea):
    ASSETS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ASSETS) as temporary:
        stage = Path(temporary)
        cache_dir = stage / "cache"
        extract_cache(cache_zip, cache_dir)
        if xtea is not None:
            shutil.copyfile(xtea, cache_dir / "xtea.json")
        if asm_jar is None:
            asm_jar = stage / "asm.jar"
            urlretrieve(ASM_URL, asm_jar)
            if hashlib.sha256(asm_jar.read_bytes()).hexdigest() != ASM_SHA256:
                raise ValueError("Unexpected ASM download checksum")

        runelite = stage / "runelite.jar"
        with gzip.open(RUNELITE, "rb") as source, runelite.open("wb") as target:
            shutil.copyfileobj(source, target)

        classes = stage / "classes"
        classes.mkdir()
        sources = sorted((HERE / "java").rglob("*.java"))
        subprocess.run([
            *compiler, "-cp", str(runelite) + os.pathsep + str(asm_jar),
            "-d", str(classes), *map(str, sources),
        ], check=True)
        subprocess.run([
            "java", "-cp", str(classes) + os.pathsep + str(asm_jar),
            "PatchCache", str(runelite), str(classes / "ua.class"),
        ], check=True)
        with ZipFile(stage / "bootstrap.jar", "w") as bootstrap:
            for compiled in sorted(classes.rglob("*.class")):
                if not compiled.name.startswith("PatchCache"):
                    bootstrap.write(compiled, compiled.relative_to(classes).as_posix())

        shutil.copyfile(cache_zip, stage / "cache.zip")
        # Only replace the assets after compilation and cache extraction succeed.
        if (ASSETS / "cache").exists():
            shutil.rmtree(ASSETS / "cache")
        for name in ("cache", "runelite.jar", "bootstrap.jar", "cache.zip"):
            (stage / name).replace(ASSETS / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-zip", required=True, type=Path, help="OpenRS2 cache 2615 disk.zip")
    parser.add_argument("--xtea", type=Path, help="OpenRS2 cache 2615 keys.json for map decryption")
    parser.add_argument("--asm-jar", type=Path, help="Use a local ASM 9.x JAR")
    parser.add_argument("--ecj-jar", type=Path, help="Use Eclipse ECJ in place of javac")
    args = parser.parse_args()
    compiler = ["java", "-jar", str(args.ecj_jar), "-11"] if args.ecj_jar else ["javac", "--release", "11"]
    build(args.cache_zip, args.asm_jar, compiler, args.xtea)


if __name__ == "__main__":
    main()
