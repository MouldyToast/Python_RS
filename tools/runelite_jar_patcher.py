"""
RuneLite JAR Patcher — pure Python, zero trust in external .class files.

Patches RuneLite's downloaded JARs by modifying Java bytecode constants
directly inside the ZIP/JAR archives. No pre-compiled replacement classes.

What it patches (same operations as RuneLitePatcher.kt):
  1. RSA modulus — swap the Jagex modulus hex string for ours
  2. Localhost whitelist — replace "127.0.0.1" check with "" so any 127.* works
  3. Port — replace game port 43594 with proxy port
  4. Varp count — replace 5000 with server's varp count (e.g. 15000)

How Java .class constant pool strings work:
  Strings are stored as CONSTANT_Utf8 entries: [tag=0x01][length:u2][utf8_bytes]
  To replace a string, we find it, adjust the 2-byte length prefix, and
  splice in the replacement. If shorter, we rebuild the entire .class file
  because the constant pool offsets shift.

Usage:
    from tools.runelite_jar_patcher import patch_runelite_jars
    result = patch_runelite_jars(
        repo_dir=Path("~/.runelite/repository2"),
        proxy_modulus="your_hex_modulus",
        proxy_port=43701,
        varp_count=15000,
    )
"""
import io
import os
import re
import struct
import shutil
import logging
import zipfile
import subprocess
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("rsprox.jarpatcher")

# The known OSRS RSA modulus from protocol_dump.json (revision 239)
KNOWN_JAGEX_MODULUS = (
    "902c0937413bb740d3009f8ec7f2a4ff"
    "02e4a62fc27cf2702e6e270c9893db52"
    "a5cbf666520745df4e89d09c17a45527"
    "3f8ddc16caf98d7a55ca6809d8cd3c64"
    "6c8f47a3e358816173762be957a415ce"
    "01315b153178fc3a04731bb4a246beb8"
    "4a9a33b7dd2ac5fc5df0cbf63c2bb762"
    "da82091c212e46996425bca5c3b86a01"
)

# RS game server port
OSRS_GAME_PORT = 43594

# Default varp count
DEFAULT_VARP_COUNT = 5000


@dataclass
class JarPatchResult:
    success: bool
    jars_patched: int = 0
    old_modulus: Optional[str] = None
    patches: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Low-level bytecode string patching
# ---------------------------------------------------------------------------

def find_utf8_constant(data: bytes, search_str: str) -> list[int]:
    """
    Find all CONSTANT_Utf8 entries in .class bytecode that contain the search string.
    Returns list of offsets where the Utf8 tag byte starts.

    CONSTANT_Utf8 format: [tag=0x01][length:u2][utf8_bytes...]
    """
    search_bytes = search_str.encode("utf-8")
    results = []
    pos = 0
    while True:
        idx = data.find(search_bytes, pos)
        if idx == -1:
            break
        # Walk backwards to find the tag byte and length
        # The length prefix is 2 bytes before the string data
        # The tag byte (0x01) is 1 byte before that
        if idx >= 3:
            len_hi = data[idx - 2]
            len_lo = data[idx - 1]
            utf8_len = (len_hi << 8) | len_lo
            tag = data[idx - 3]
            # Verify this looks like a CONSTANT_Utf8
            if tag == 0x01 and utf8_len >= len(search_bytes):
                results.append(idx - 3)  # offset of the tag byte
        pos = idx + 1
    return results


def replace_utf8_constant(data: bytes, old_str: str, new_str: str) -> tuple[bytes, bool]:
    """
    Replace a UTF-8 constant pool string in .class bytecode.
    Handles length changes by rebuilding the byte sequence.
    Returns (new_data, was_replaced).
    """
    old_bytes = old_str.encode("utf-8")
    new_bytes = new_str.encode("utf-8")

    offsets = find_utf8_constant(data, old_str)
    if not offsets:
        return data, False

    # Process the first match
    tag_offset = offsets[0]
    old_len_hi = data[tag_offset + 1]
    old_len_lo = data[tag_offset + 2]
    old_len = (old_len_hi << 8) | old_len_lo
    string_start = tag_offset + 3
    old_full_string = data[string_start:string_start + old_len]

    # Build the new string by replacing within the full constant
    new_full_string = old_full_string.replace(old_bytes, new_bytes, 1)
    new_len = len(new_full_string)

    if new_len > 65535:
        logger.error(f"Replacement string too long: {new_len}")
        return data, False

    # Rebuild: [everything before tag] [tag] [new_len:u2] [new_string] [everything after]
    result = bytearray()
    result.extend(data[:tag_offset])         # before
    result.append(0x01)                       # tag
    result.append((new_len >> 8) & 0xFF)      # length high byte
    result.append(new_len & 0xFF)             # length low byte
    result.extend(new_full_string)            # string content
    result.extend(data[string_start + old_len:])  # after
    return bytes(result), True


def find_and_replace_raw_bytes(data: bytes, search: bytes, replace: bytes) -> tuple[bytes, bool]:
    """Direct byte-for-byte replacement (for fixed-length patterns like port numbers)."""
    idx = data.find(search)
    if idx == -1:
        return data, False
    result = bytearray(data)
    result[idx:idx + len(search)] = replace
    return bytes(result), True


def find_exact_utf8_constants(data: bytes, search_str: str) -> list[int]:
    """
    Find CONSTANT_Utf8 entries whose ENTIRE value equals search_str.
    Unlike find_utf8_constant (substring match), this only matches when
    the constant's length field equals len(search_str) exactly.
    Returns list of offsets where the Utf8 tag byte (0x01) starts.
    """
    search_bytes = search_str.encode("utf-8")
    search_len = len(search_bytes)
    results = []
    pos = 0
    while True:
        idx = data.find(search_bytes, pos)
        if idx == -1:
            break
        if idx >= 3:
            len_hi = data[idx - 2]
            len_lo = data[idx - 1]
            utf8_len = (len_hi << 8) | len_lo
            tag = data[idx - 3]
            if tag == 0x01 and utf8_len == search_len:
                results.append(idx - 3)
        pos = idx + 1
    return results


def replace_utf8_exact(data: bytes, old_str: str, new_str: str) -> tuple[bytes, int]:
    """
    Replace all CONSTANT_Utf8 entries whose ENTIRE value equals old_str.
    Processes matches from end-to-start so earlier offsets stay valid.
    Returns (new_data, count_of_replacements).
    """
    old_bytes = old_str.encode("utf-8")
    new_bytes = new_str.encode("utf-8")
    new_len = len(new_bytes)
    old_len = len(old_bytes)

    if new_len > 65535:
        return data, 0

    offsets = find_exact_utf8_constants(data, old_str)
    if not offsets:
        return data, 0

    result = bytearray(data)
    count = 0
    for tag_offset in reversed(offsets):
        string_start = tag_offset + 3
        new_entry = bytearray()
        new_entry.append(0x01)                     # tag
        new_entry.append((new_len >> 8) & 0xFF)    # length high
        new_entry.append(new_len & 0xFF)           # length low
        new_entry.extend(new_bytes)                # string content
        result[tag_offset:string_start + old_len] = new_entry
        count += 1

    return bytes(result), count


# ---------------------------------------------------------------------------
# Bytecode pattern builders for port and varp patches
# ---------------------------------------------------------------------------

def build_sipush_pattern(value: int) -> bytes:
    """Build the JVM SIPUSH instruction bytes: [opcode=0x11][value:i2]"""
    return bytes([0x11, (value >> 8) & 0xFF, value & 0xFF])


def build_port_pattern(port: int) -> bytes:
    """
    Port appears in bytecode as: SIPUSH port (or LDC/ICONST patterns)
    For ports in the SIPUSH range (0-32767), it's: [0x11][hi][lo]
    For larger values, it might be LDC_W.

    We also look for the surrounding context from RuneLitePatcher.kt:
    The pattern is: [SIPUSH=0x11][0x00][0x00][port_hi][port_lo]
    Actually it's: [ICONST_3=0x06][0x00][0x00][port_hi][port_lo]
    Wait — looking at the Kotlin source more carefully:
      toByteArray(listOf(3, 0, 0, 43594 ushr 8 and 0xFF, 43594 and 0xFF))
    This isn't SIPUSH at all — it's a custom byte sequence the obfuscated
    client uses. Let's match it exactly.
    """
    return bytes([3, 0, 0, (port >> 8) & 0xFF, port & 0xFF])


def build_varp_pattern(count: int) -> bytes:
    """
    Varp count bytecode pattern from RuneLitePatcher.kt:
      SIPUSH count; NEWARRAY T_INT; PUTSTATIC
      [0x11][hi][lo][0xBC][0x0A][0xB3]
    """
    return bytes([
        0x11, (count >> 8) & 0xFF, count & 0xFF,  # SIPUSH count
        0xBC,                                       # NEWARRAY
        0x0A,                                       # T_INT
        0xB3,                                       # PUTSTATIC
    ])


# ---------------------------------------------------------------------------
# JAR (ZIP) manipulation
# ---------------------------------------------------------------------------

def read_jar(path: Path) -> dict[str, bytes]:
    """Read all entries from a JAR/ZIP into memory."""
    entries = {}
    with zipfile.ZipFile(path, "r") as zf:
        for name in zf.namelist():
            entries[name] = zf.read(name)
    return entries


def write_jar(entries: dict[str, bytes], path: Path):
    """Write entries back to a JAR/ZIP file (no compression for speed)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


def strip_jar_signatures(entries: dict[str, bytes]):
    """Remove JAR signature files so the patched JAR doesn't fail verification."""
    to_remove = [
        name for name in entries
        if name.startswith("META-INF/") and (
            name.endswith(".SF") or
            name.endswith(".RSA") or
            name.endswith(".DSA") or
            name.endswith(".EC")
        )
    ]
    for name in to_remove:
        del entries[name]
        logger.info(f"  Removed signature: {name}")

    # Also strip signature entries from MANIFEST.MF
    if "META-INF/MANIFEST.MF" in entries:
        manifest = entries["META-INF/MANIFEST.MF"].decode("utf-8", errors="replace")
        # Keep only the main section (before the first blank line + Name: entry)
        lines = manifest.split("\n")
        clean_lines = []
        for line in lines:
            if line.strip().startswith("Name:") or line.strip().startswith("SHA-256-Digest:"):
                break
            clean_lines.append(line)
        entries["META-INF/MANIFEST.MF"] = "\n".join(clean_lines).encode("utf-8")


# ---------------------------------------------------------------------------
# Individual patch operations
# ---------------------------------------------------------------------------

def patch_rsa_modulus(entries: dict[str, bytes], new_modulus: str) -> Optional[str]:
    """
    Find and replace the RSA modulus in .class files.
    Returns the old modulus if found.
    """
    # The modulus is a hex string stored as a CONSTANT_Utf8 in the class that
    # handles RSA encryption. We search for known Jagex moduli or any 256-char
    # hex string near the exponent "10001".
    for name, data in entries.items():
        if not name.endswith(".class"):
            continue

        # Strategy 1: Look for the known modulus
        old_modulus = KNOWN_JAGEX_MODULUS
        if old_modulus.encode("utf-8") in data:
            new_data, replaced = replace_utf8_constant(data, old_modulus, new_modulus)
            if replaced:
                entries[name] = new_data
                logger.info(f"  RSA modulus patched in {name}")
                return old_modulus

        # Strategy 2: Look for "10001" (the exponent) and search nearby for
        # a 256-char hex string (the modulus)
        if b"10001" in data:
            # Find long hex strings in this class
            text = data.decode("latin-1", errors="replace")
            hex_pattern = re.compile(r'[0-9a-f]{200,300}', re.IGNORECASE)
            for match in hex_pattern.finditer(text):
                candidate = match.group()
                if len(candidate) >= 200:
                    new_data, replaced = replace_utf8_constant(data, candidate, new_modulus)
                    if replaced:
                        entries[name] = new_data
                        logger.info(f"  RSA modulus patched in {name} (found {len(candidate)}-char hex)")
                        return candidate

    logger.warning("  RSA modulus not found in any .class file")
    return None


def patch_localhost(entries: dict[str, bytes]) -> bool:
    """
    Replace "127.0.0.1" with "" in the client class that validates server addresses.
    The Java client uses endsWith() to check, so empty string matches everything.
    """
    for name, data in entries.items():
        if not name.endswith(".class"):
            continue
        if b"127.0.0.1" not in data:
            continue

        new_data, replaced = replace_utf8_constant(data, "127.0.0.1", "")
        if replaced:
            entries[name] = new_data
            logger.info(f"  Localhost patched in {name}")
            return True

    logger.info("  Localhost already patched (127.0.0.1 not present — previous run)")
    return False


def patch_runelite_dir(entries: dict[str, bytes], new_dir: str = ".runelite-offline") -> int:
    """
    Replace the ".runelite" directory name constant with new_dir.

    Two passes:
      1. .class files — exact-match UTF-8 constant replacement (avoids
         corrupting package names like "net.runelite.client").
      2. Text resources (.xml, .properties, .cfg) — plain string replacement
         targeting path patterns like "/.runelite/" and "/.runelite\"".
         The leading "/" ensures package names (net.runelite) are not touched.

    Returns total count of replacements across all entries.
    """
    # Try the most likely current value first, then the original for fresh JARs
    old_dir = None
    for candidate in [".runelite-offline", ".runelite"]:
        if candidate == new_dir:
            continue
        for name, data in entries.items():
            if name.endswith(".class") and find_exact_utf8_constants(data, candidate):
                old_dir = candidate
                break
        if old_dir:
            break
    if not old_dir:
        logger.info(f"  RuneLite dir already set to '{new_dir}' (nothing to patch)")
        return 0
    total = 0

    # --- Pass 1: .class bytecode (exact-match constant pool) ---
    for name, data in list(entries.items()):
        if not name.endswith(".class"):
            continue
        new_data, count = replace_utf8_exact(data, old_dir, new_dir)
        if count > 0:
            entries[name] = new_data
            logger.info(f"  RuneLite dir patched in {name} ({count} occurrence(s))")
            total += count

    # --- Pass 2: text resources (logback.xml, *.properties, etc.) ---
    text_exts = (".xml", ".properties", ".cfg", ".txt")
    # Path-anchored patterns: "/.runelite/" or "/.runelite\" won't match
    # package names like "net.runelite.client".
    replacements = [
        (f"/{old_dir}/".encode(), f"/{new_dir}/".encode()),
        (f"/{old_dir}\\".encode(), f"/{new_dir}\\".encode()),
        (f'/{old_dir}"'.encode(), f'/{new_dir}"'.encode()),
        (f"/{old_dir}'".encode(), f"/{new_dir}'".encode()),
        (f"/{old_dir}<".encode(), f"/{new_dir}<".encode()),
    ]
    for name, data in list(entries.items()):
        if not any(name.endswith(ext) for ext in text_exts):
            continue
        modified = False
        new_data = data
        for old_pat, new_pat in replacements:
            if old_pat in new_data:
                new_data = new_data.replace(old_pat, new_pat)
                modified = True
        if modified:
            entries[name] = new_data
            logger.info(f"  RuneLite dir patched in resource {name}")
            total += 1

    if total == 0:
        # Check if already patched from a previous run
        already = False
        for name, data in entries.items():
            if name.endswith(".class") and find_exact_utf8_constants(data, new_dir):
                already = True
                break
            if any(name.endswith(ext) for ext in text_exts) and new_dir.encode() in data:
                already = True
                break
        if already:
            logger.info(f"  RuneLite dir already set to '{new_dir}' (previous run)")
        else:
            logger.warning(f"  RuneLite dir constant '{old_dir}' not found")
    return total


def patch_port(entries: dict[str, bytes], new_port: int) -> int:
    """
    Replace the game port (43594) with the proxy port in all .class files.
    Returns the number of patches made.
    """
    if new_port == OSRS_GAME_PORT:
        logger.info(f"  Port unchanged ({OSRS_GAME_PORT}) — skipping")
        return 0
    old_pattern = build_port_pattern(OSRS_GAME_PORT)
    new_pattern = build_port_pattern(new_port)
    count = 0
    for name, data in list(entries.items()):
        if not name.endswith(".class"):
            continue
        idx = data.find(old_pattern)
        if idx != -1:
            result = bytearray(data)
            while True:
                idx = result.find(old_pattern)
                if idx == -1:
                    break
                result[idx:idx + len(old_pattern)] = new_pattern
                count += 1
            entries[name] = bytes(result)
            logger.info(f"  Port patched in {name}")

    if count == 0:
        # Check if already patched to our target port
        new_pattern = build_port_pattern(new_port)
        already = any(new_pattern in data for name, data in entries.items() if name.endswith(".class"))
        if already:
            logger.info(f"  Port already set to {new_port} (previous run)")
        else:
            logger.warning(f"  Port pattern for {OSRS_GAME_PORT} not found")
    return count


def patch_varp_count(entries: dict[str, bytes], new_count: int) -> int:
    """
    Replace the varp array allocation count from 5000 to the target count.
    The bytecode pattern is: SIPUSH 5000; NEWARRAY T_INT; PUTSTATIC
    It appears twice (two arrays).
    """
    if new_count == DEFAULT_VARP_COUNT:
        return 0

    old_pattern = build_varp_pattern(DEFAULT_VARP_COUNT)
    new_pattern = build_varp_pattern(new_count)
    count = 0
    for name, data in list(entries.items()):
        if not name.endswith(".class"):
            continue
        idx = data.find(old_pattern)
        if idx != -1:
            result = bytearray(data)
            while True:
                idx = result.find(old_pattern)
                if idx == -1:
                    break
                result[idx:idx + len(old_pattern)] = new_pattern
                count += 1
            entries[name] = bytes(result)
            logger.info(f"  Varp count patched in {name} ({count} occurrences)")

    if count == 0:
        logger.debug(f"  Varp count pattern not found (may not be in this JAR)")
    return count


def patch_world_client_port(entries: dict[str, bytes], new_port: int) -> int:
    """
    Patch the WorldClient and ClientLoader HTTP port from 43600 to our port.
    This is the port used to fetch the world list and gamepack from the proxy's
    HTTP server.
    """
    old_pattern = build_port_pattern(43600)
    new_pattern = build_port_pattern(new_port)
    count = 0
    for name, data in list(entries.items()):
        if not name.endswith(".class"):
            continue
        if old_pattern not in data:
            continue
        result = bytearray(data)
        while True:
            idx = result.find(old_pattern)
            if idx == -1:
                break
            result[idx:idx + len(old_pattern)] = new_pattern
            count += 1
        entries[name] = bytes(result)
        logger.info(f"  HTTP port patched in {name}")

    return count


def patch_url(entries: dict[str, bytes], old_url: str, new_url: str, label: str = "") -> bool:
    """
    Replace a URL string constant in .class bytecode.
    Works for any String in the constant pool — world list URLs, auth endpoints, etc.
    """
    old_bytes = old_url.encode("utf-8")
    for name, data in list(entries.items()):
        if not name.endswith(".class"):
            continue
        if old_bytes not in data:
            continue

        new_data, replaced = replace_utf8_constant(data, old_url, new_url)
        if replaced:
            entries[name] = new_data
            logger.info(f"  {label or 'URL'} patched in {name}: {old_url[:50]}... → {new_url}")
            return True
    return False


def patch_server_urls(
    entries: dict[str, bytes],
    proxy_host: str = "127.0.0.1",
    http_port: int = 43600,
) -> list[str]:
    """
    Redirect all server URLs to the proxy. These are String constants in the
    gamepack .class files, identified from the protocol dump:

      ai.gj = world list URL
      bq.is = default world hostname
      dv.ip = Jagex auth endpoint
      nl.iq = RuneScape auth endpoint

    Returns list of patches applied.
    """
    patches = []

    # 1. World list URL — critical for world switcher to route through proxy
    #    From dump: "http://www.runescape.com/g=oldscape/slr.ws?order=LPWM"
    #    Some revisions use slightly different order params, so we search broadly
    KNOWN_WORLDLIST_URLS = [
        "http://www.runescape.com/g=oldscape/slr.ws?order=LPWM",
        "http://www.runescape.com/g=oldscape/slr.ws?order=WMPLA",
    ]
    worldlist_target = f"http://{proxy_host}:{http_port}/worldlist.ws"
    for url in KNOWN_WORLDLIST_URLS:
        if patch_url(entries, url, worldlist_target, "World list URL"):
            patches.append(f"World list URL → {worldlist_target}")
            break

    # 2. Auth endpoints — prevent client from trying to OAuth with Jagex
    #    These will hang or error on a private server. Point them at a dummy
    #    localhost endpoint (the proxy can return 404, client will skip OAuth).
    auth_target = f"http://{proxy_host}:{http_port}/"
    AUTH_URLS = [
        "https://auth.jagex.com/",
        "https://auth.runescape.com/",
    ]
    for url in AUTH_URLS:
        if patch_url(entries, url, auth_target, "Auth endpoint"):
            patches.append(f"Auth: {url} → {auth_target}")

    # 3. Default server hostname — where the client connects before world list loads
    #    From dump: bq.is = "oldschool237.runescape.com"
    #    We replace with proxy host. The world list will override per-world anyway.
    KNOWN_HOSTNAMES = [
        "oldschool237.runescape.com",
        "oldschool236.runescape.com",
    ]
    for hostname in KNOWN_HOSTNAMES:
        if patch_url(entries, hostname, proxy_host, "Default server hostname"):
            patches.append(f"Server hostname → {proxy_host}")
            break

    # 4. Launcher/support URLs — not critical but prevents stray connections
    COSMETIC_URLS = [
        ("https://oldschool.runescape.com/launcher", f"http://{proxy_host}:{http_port}/"),
    ]
    for old, new in COSMETIC_URLS:
        if patch_url(entries, old, new, "Launcher URL"):
            patches.append(f"Launcher URL → {new}")

    return patches


# ---------------------------------------------------------------------------
# JAR signing with a self-generated keystore
# ---------------------------------------------------------------------------

def generate_fake_keystore(keystore_path: Path, password: str = "123456"):
    """Generate a self-signed keystore for JAR signing using keytool."""
    if keystore_path.exists():
        return
    keystore_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "keytool", "-genkeypair",
        "-alias", "rsproxpy",
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", "3650",
        "-keystore", str(keystore_path),
        "-storepass", password,
        "-keypass", password,
        "-dname", "CN=RSProx-Py, OU=Dev, O=Local, L=Local, ST=Local, C=AU",
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True, timeout=30)
        logger.info(f"Generated fake keystore at {keystore_path}")
    except FileNotFoundError:
        logger.warning("keytool not found — JAR signing will be skipped. "
                        "Ensure Java is installed and in PATH.")
    except subprocess.CalledProcessError as e:
        logger.warning(f"keytool failed: {e.stderr.decode()}")


def sign_jar(jar_path: Path, keystore_path: Path, password: str = "123456"):
    """Sign a JAR file using jarsigner."""
    cmd = [
        "jarsigner",
        "-keystore", str(keystore_path),
        "-storepass", password,
        "-keypass", password,
        "-signedjar", str(jar_path),
        str(jar_path),
        "rsproxpy",
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True, timeout=60)
        logger.info(f"  Signed {jar_path.name}")
    except FileNotFoundError:
        logger.warning("jarsigner not found — skipping JAR signing")
    except subprocess.CalledProcessError as e:
        logger.warning(f"jarsigner failed for {jar_path.name}: {e.stderr.decode()}")


# ---------------------------------------------------------------------------
# Main patching orchestrator
# ---------------------------------------------------------------------------

def patch_runelite_jars(
    repo_dir: Path,
    proxy_modulus: str,
    proxy_port: int = 43701,
    http_port: int = 43600,
    varp_count: int = 5000,
    keystore_path: Optional[Path] = None,
    sign: bool = True,
) -> JarPatchResult:
    """
    Patch all RuneLite JARs in the repository directory.

    Finds and patches:
      - injected-client-*.jar (RSA modulus, port, varp count, localhost)
      - client-*.jar (WorldClient HTTP port, localhost)
      - runelite-api-*.jar (no patches needed for private server use)

    Args:
        repo_dir: Path to RuneLite's downloaded JARs (~/.runelite/repository2/)
        proxy_modulus: Hex string of the proxy's RSA modulus
        proxy_port: TCP port the proxy listens on
        http_port: HTTP port for jav_config/worldlist/gamepack
        varp_count: Number of varps the server supports
        keystore_path: Path to keystore for JAR signing
        sign: Whether to re-sign JARs after patching
    """
    result = JarPatchResult(success=False)

    if keystore_path is None:
        from config import RSPROX_HOME
        keystore_path = RSPROX_HOME / "signkey" / "fake-cert.jks"

    if sign:
        generate_fake_keystore(keystore_path)

    # Find JARs
    injected_jars = list(repo_dir.glob("injected-client-*.jar"))
    client_jars = list(repo_dir.glob("client-*.jar"))

    if not injected_jars:
        result.errors.append(f"No injected-client-*.jar found in {repo_dir}")
        logger.error(result.errors[-1])
        return result

    # --- Patch injected-client JAR (the big one) ---
    for jar_path in injected_jars:
        if "-patched" in jar_path.name:
            continue
        logger.info(f"Patching {jar_path.name}...")
        entries = read_jar(jar_path)
        strip_jar_signatures(entries)

        # 1. RSA modulus
        old_mod = patch_rsa_modulus(entries, proxy_modulus)
        if old_mod:
            result.old_modulus = old_mod
            result.patches.append(f"RSA modulus replaced in {jar_path.name}")

        # 2. Localhost
        if patch_localhost(entries):
            result.patches.append(f"Localhost patched in {jar_path.name}")

        # 3. Game port
        n = patch_port(entries, proxy_port)
        if n:
            result.patches.append(f"Port 43594→{proxy_port} ({n}x) in {jar_path.name}")

        # 4. Varp count
        n = patch_varp_count(entries, varp_count)
        if n:
            result.patches.append(f"Varp count 5000→{varp_count} ({n}x) in {jar_path.name}")

        # 5. Server URL redirects (world list, auth, hostname)
        url_patches = patch_server_urls(entries, "127.0.0.1", http_port)
        result.patches.extend(f"{p} in {jar_path.name}" for p in url_patches)

        # Write patched JAR
        # Overwrite the original directly
        write_jar(entries, jar_path)

        #if sign:
         #   sign_jar(patched_path, keystore_path)

        result.jars_patched += 1

    # --- Patch client JAR (RuneLite's own client code) ---
    for jar_path in client_jars:
        if "-patched" in jar_path.name:
            continue
        logger.info(f"Patching {jar_path.name}...")
        entries = read_jar(jar_path)
        strip_jar_signatures(entries)

        # WorldClient / ClientLoader HTTP port
        n = patch_world_client_port(entries, http_port)
        if n:
            result.patches.append(f"HTTP port 43600→{http_port} ({n}x) in {jar_path.name}")

        # Localhost in client too
        if patch_localhost(entries):
            result.patches.append(f"Localhost patched in {jar_path.name}")

        patched_path = jar_path.parent / jar_path.name.replace(".jar", "-patched.jar")
        write_jar(entries, patched_path)

        #if sign:
        #    sign_jar(patched_path, keystore_path)

        result.jars_patched += 1

    result.success = result.jars_patched > 0
    logger.info(f"Patching complete: {result.jars_patched} JARs, {len(result.patches)} patches")
    for p in result.patches:
        logger.info(f"  ✓ {p}")
    for e in result.errors:
        logger.error(f"  ✗ {e}")

    return result
