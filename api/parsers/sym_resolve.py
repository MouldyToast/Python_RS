import logging
import re
from functools import cache
from pathlib import Path

from net.interface_codecs import pack_combined

logger = logging.getLogger("rsprox.parsers")

_loader = None


def init_resolver(loader):
    global _loader
    _loader = loader


def resolve_sym(kind, name):
    if isinstance(name, int):
        return name
    if _loader is None:
        raise RuntimeError("Call init_resolver() before registering named handlers")

    if kind == "inv":
        if name not in _loader.inv_names:
            raise KeyError(f"Unknown inv sym: {name!r}")
        return _loader.inv_names[name]
    if kind in ("obj", "loc", "npc"):
        names = load_sym_names(_loader.path, f"{kind}.sym")
        if name not in names:
            raise KeyError(f"Unknown {kind} sym: {name!r}")
        return names[name]
    if kind in ("component", "component_tuple"):
        pair = _loader.component_ids.get(name)
        if pair is None:
            raise KeyError(f"Unknown component: {name!r}")
        return pair if kind == "component_tuple" else pack_combined(*pair)
    if kind == "interface":
        interface = _loader.interface_names.get(name)
        if interface is None:
            raise KeyError(f"Unknown interface: {name!r}")
        return interface[0] if isinstance(interface, tuple) else interface
    raise ValueError(f"resolve_sym: unknown kind {kind!r}")


def symbol_rows(root, filename, *, required=False):
    path = root / "symbols" / filename
    if not required and not path.is_file():
        logger.warning("Missing %s", path)
        return
    with path.open(encoding="utf-8", errors="strict" if required else "replace") as source:
        for line in source:
            parts = line.rstrip("\n").split("\t")
            if required and (len(parts) < 2 or not parts[0].isdigit() or not parts[1]):
                raise ValueError(f"Malformed symbol in {path}: {line!r}")
            if len(parts) >= 2:
                yield parts


def read_symbol_maps(root, filename, *, required=False, long_varps=None):
    """Read both directions together. Aliases retain the last reverse label."""
    by_name, by_id = {}, {}
    for parts in symbol_rows(root, filename, required=required):
        key, name = parts[:2]
        if not key.isdigit():
            continue
        symbol_id = int(key)
        if required and name in by_name and by_name[name] != symbol_id:
            raise ValueError(f"Conflicting {filename} symbol {name!r}")
        if long_varps is not None:
            if required and (len(parts) < 3 or not parts[2]):
                raise ValueError(f"Missing varp type for {name!r}")
            is_long = len(parts) > 2 and parts[2] == "long"
            if symbol_id in by_id and is_long != (symbol_id in long_varps):
                raise ValueError(f"Conflicting varp width for {symbol_id}")
            if is_long:
                long_varps.add(symbol_id)
        by_name[name] = symbol_id
        by_id[symbol_id] = name
    if required and not by_id:
        raise ValueError(f"Empty {filename}")
    return by_name, by_id


_symbol_maps = cache(read_symbol_maps)


def load_sym_names(dumps_path, filename):
    if dumps_path is None:
        return {}
    return _symbol_maps(Path(dumps_path).absolute(), filename)[0]


def read_spot_names(path):
    by_name, by_id = {}, {}
    text = path.read_text(encoding="utf-8", errors="replace")
    for match in re.finditer(r"^//[ \t]+(\d+)[ \t]*\n\[([^\]\n]+)\][ \t]*$", text, re.MULTILINE):
        spot_id, name = int(match[1]), match[2]
        by_name[name] = spot_id
        by_id[spot_id] = name
    return by_name, by_id


_spot_names = cache(read_spot_names)


def _sym(server, filename):
    loader = getattr(server, "dumps_loader", None)
    if loader is None:
        return {}, {}
    if filename == "midi.sym" and getattr(loader, "midi_names", None):
        return loader.midi_names, loader.midi_ids
    if filename == "dbrow.sym" and getattr(loader, "dbrow_names", None):
        return loader.dbrow_names, loader.dbrow_ids
    root = Path(loader.path).absolute()
    if filename == "spotanim.sym":
        spot_dump = root / "config" / "dump.spot"
        if spot_dump.is_file():
            return _spot_names(spot_dump)
    return _symbol_maps(root, filename)


def _resolve_id(server, filename, token, what, dump=None):
    from api.cheat.commands import CommandError
    if token.lstrip("-").isdigit():
        return int(token)
    by_name, by_id = _sym(server, filename)
    if token in by_name:
        return by_name[token]

    norm = token.replace("_", " ").lower()
    display = _display_names(server, dump) if dump else {}

    exact = [i for i, n in display.items() if n.lower() == norm]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        sample = ", ".join(
            f"{display[i]}({i}={by_id.get(i, '?')})" for i in sorted(exact)[:8])
        raise CommandError(
            f"{len(exact)} {what}s named '{token}': {sample}"
            f"{' ...' if len(exact) > 8 else ''} - use the id")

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


def _display_names(server, dumpfile):
    loader = getattr(server, "dumps_loader", None)
    if loader is None:
        return {}
    return _read_display_names(Path(loader.path).absolute() / "config" / dumpfile)


@cache
def _read_display_names(path):
    names = {}
    if path.is_file():
        current = None
        with path.open(encoding="utf-8", errors="replace") as source:
            for line in source:
                line = line.strip()
                if line.startswith("// ") and line[3:].isdigit():
                    current = int(line[3:])
                elif line.startswith("name=") and current is not None:
                    names[current] = line[5:]
    return names
