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
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
RUNELITE = HERE.parent / "runelite-offline.jar.gz"
ASM_URL = "https://repo.maven.apache.org/maven2/org/ow2/asm/asm/9.7.1/asm-9.7.1.jar"
CACHE_FILE = re.compile(r"main_file_cache\.(dat2|idx[0-9]+)")
ASM_SHA256 = "8cadd43ac5eb6d09de05faecca38b917a040bb9139c7edeb4cc81c740b713281"


def extract_cache(archive_path, cache_dir):
    cache_dir.mkdir()
    with ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            name = Path(entry.filename).name
            if not CACHE_FILE.fullmatch(name):
                continue
            with archive.open(entry) as source, (cache_dir / name).open("xb") as target:
                shutil.copyfileobj(source, target)


def validate_cache(cache_dir):
    for expected in ("main_file_cache.dat2", "main_file_cache.idx255"):
        if not (cache_dir / expected).is_file():
            raise ValueError(f"Missing {expected} in the revision 239 cache")


def build(cache_source, asm_jar, compiler, xtea):
    ASSETS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ASSETS) as temporary:
        stage = Path(temporary)
        cache_dir = stage / "cache"
        cache_zip = stage / "cache.zip"
        if cache_source.is_dir():
            cache_dir.mkdir()
            for file in cache_source.iterdir():
                if file.is_file() and CACHE_FILE.fullmatch(file.name):
                    shutil.copyfile(file, cache_dir / file.name)
            validate_cache(cache_dir)
            with ZipFile(cache_zip, "w", compression=ZIP_DEFLATED) as archive:
                for file in sorted(cache_dir.iterdir()):
                    archive.write(file, f"cache/{file.name}")
        else:
            extract_cache(cache_source, cache_dir)
            validate_cache(cache_dir)
            shutil.copyfile(cache_source, cache_zip)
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
        subprocess.run([
            "java", "-cp", str(classes) + os.pathsep + str(asm_jar),
            "PatchPluginHub", str(runelite), str(classes),
        ], check=True)
        subprocess.run([
            "java", "-cp", str(classes) + os.pathsep + str(asm_jar),
            "PatchPluginHubLoader", str(runelite), str(classes),
        ], check=True)
        gpu_entry = classes / "info/sigterm/plugins/gpu/GpuPlugin.class"
        with ZipFile(stage / "bootstrap.jar", "w") as bootstrap:
            # Keep the adapter out of parent-first class lookup. The verified Hub loader defines it.
            bootstrap.write(gpu_entry, "browser-gpu-experimental.bin")
            for compiled in sorted(classes.rglob("*.class")):
                if compiled != gpu_entry and not compiled.name.startswith(("PatchCache", "PatchPluginHub")):
                    bootstrap.write(compiled, compiled.relative_to(classes).as_posix())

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
