"""
sym_resolve.py — name/id resolution over osrs-dumps symbols + config
dumps.
"""

__all__ = ["_display_names", "_load_seq_ids", "_resolve_id", "_sym",
           "load_sym_names"]

import logging
from pathlib import Path

logger = logging.getLogger("rsprox.parsers")


_SYM_CACHE = {}

def _sym(server, filename):
    """Return name-to-ID and ID-to-name maps from the active dumps."""
    loader = getattr(server, "dumps_loader", None)
    if loader is None:
        return {}, {}

    root = Path(loader.path)
    cache_key = (root.resolve(), filename)
    if cache_key in _SYM_CACHE:
        return _SYM_CACHE[cache_key]

    by_name, by_id = {}, {}
    spot_dump = root / "config" / "dump.spot"
    if filename == "spotanim.sym" and spot_dump.is_file():
        import re

        text = spot_dump.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(
            r"^//[ \t]+(\d+)[ \t]*\n\[([^\]\n]+)\][ \t]*$",
            text,
            re.MULTILINE,
        ):
            spot_id = int(match[1])
            name = match[2]
            by_name[name] = spot_id
            by_id[spot_id] = name
    else:
        path = root / "symbols" / filename
        if path.is_file():
            for line in path.read_text(
                encoding="utf-8", errors="replace"
            ).splitlines():
                parts = line.strip().split("\t")
                if len(parts) >= 2 and parts[0].isdigit():
                    symbol_id = int(parts[0])
                    name = parts[1]
                    by_name[name] = symbol_id
                    by_id[symbol_id] = name

    _SYM_CACHE[cache_key] = (by_name, by_id)
    return by_name, by_id


def _resolve_id(server, filename, token, what, dump=None):
    """Resolve 'token' to an id.

    Search order: numeric passthrough → exact internal name (sym file)
    → exact display name (the `name=` field in config/<dump>, when a
    dump filename is given — internal names like godwars_bandos_avatar
    often differ completely from display names like 'General Graardor')
    → substring search across BOTH namespaces. Underscores in the token
    match spaces in display names. A unique hit resolves; multiple hits
    list candidates with their internal names for disambiguation."""
    from api.cheat.cheat_handler_builder import CommandError
    if token.lstrip("-").isdigit():
        return int(token)
    by_name, by_id = _sym(server, filename)
    if token in by_name:
        return by_name[token]

    norm = token.replace("_", " ").lower()
    display = _display_names(server, dump) if dump else {}

    # Exact display-name match (e.g. ::npc General_Graardor).
    exact = [i for i, n in display.items() if n.lower() == norm]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        sample = ", ".join(
            f"{display[i]}({i}={by_id.get(i, '?')})" for i in sorted(exact)[:8])
        raise CommandError(
            f"{len(exact)} {what}s named '{token}': {sample}"
            f"{' ...' if len(exact) > 8 else ''} - use the id")

    # Substring search across internal + display names.
    hits = {i: n for n, i in by_name.items() if token.lower() in n.lower()}
    for i, n in display.items():
        if norm in n.lower() and i not in hits:
            hits[i] = f"{n} [{by_id.get(i, '?')}]"
    if len(hits) == 1:
        return next(iter(hits))
    if not hits:
        raise CommandError(f"No {what} matches '{token}'")
    sample = ", ".join(f"{hits[i]}({i})" for i in sorted(hits)[:8])
    raise CommandError(
        f"{len(hits)} {what}s match '{token}': {sample}"
        f"{' ...' if len(hits) > 8 else ''}")


_DISPLAY_CACHE = {}

def _display_names(server, dumpfile):
    """{id: display name} from a config dump (dump.npc / dump.obj).
    Format: '// <id>' comment precedes each block; 'name=<display>'
    inside it. Blocks without a name= line are skipped (unnamed defs).
    Lazily parsed once per dump file and cached."""
    if dumpfile in _DISPLAY_CACHE:
        return _DISPLAY_CACHE[dumpfile]
    out = {}
    loader = getattr(server, "dumps_loader", None)
    if loader is not None:
        path = Path(loader.path) / "config" / dumpfile
        if path.exists():
            cur_id = None
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("// ") and line[3:].isdigit():
                        cur_id = int(line[3:])
                    elif line.startswith("name=") and cur_id is not None:
                        out[cur_id] = line[5:]
            logger.info(f"parsers: {len(out)} display names from {dumpfile}")
    _DISPLAY_CACHE[dumpfile] = out
    return out


def load_sym_names(dumps_path, filename):
    """{name: id} from <dumps_path>/symbols/<filename>.

    dumps_path may be None (returns {}). Uncached, unlike _sym —
    callers load once at boot. Consolidates combat.py._load_sym and
    tab_content._load_seq_ids (batch 1, move #8)."""
    out = {}
    if dumps_path is None:
        return out
    path = Path(dumps_path) / "symbols" / filename
    if not path.exists():
        logger.warning(f"parsers: {path} missing")
        return out
    for line in path.read_text(encoding="utf-8",
                               errors="replace").splitlines():
        parts = line.strip().split("\t")
        if len(parts) >= 2 and parts[0].isdigit():
            out[parts[1]] = int(parts[0])
    return out


def _load_seq_ids(loader):
    """Parse symbols/seq.sym -> {name: id} (DumpsLoader doesn't load it).

    Convenience over load_sym_names for a DumpsLoader instance; kept
    under its tab_content name for content/interfaces/emotes.py and api/cheat/bot.py
    (batch 1, move #8)."""
    out = load_sym_names(Path(loader.path), "seq.sym")
    if not out:
        logger.warning("parsers: seq.sym empty/missing — emote anims disabled")
    return out
