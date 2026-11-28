"""
rsmod_toml.py — rsmod cache-enricher toml-lite parser.

Moved verbatim from api/combat/combat_weapon/combat_equipment.py
(batch 1, move #10): a weapon-defs file was the wrong home for a
generic parser that api/npc/combat_npc_defs.py also imports for NPC
tomls. [OR: api/parsers] Only the log prefixes changed (combat: →
rsmod_toml:).
"""

__all__ = ["_parse_rsmod_toml"]

import logging
from pathlib import Path

logger = logging.getLogger("rsprox.parsers")


def _parse_rsmod_toml(path, key_field):
    """Parse an rsmod cache-enricher toml -> {name: {key: value}}.

    key_field: 'npc' or 'obj' — the block's identity line.
    Values: int, float, true/false, or quoted string (single or double).
    """
    out = {}
    path = Path(path)
    if not path.exists():
        logger.warning(f"rsmod_toml: {path} not found — enricher data disabled")
        return out
    cur = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line == "[[config]]":
            cur = None
            continue
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if val and val[0] in ("'", '"'):
            val = val[1:-1] if val[-1] == val[0] else val[1:]
        elif val == "true":
            val = True
        elif val == "false":
            val = False
        else:
            try:
                val = int(val)
            except ValueError:
                try:
                    val = float(val)
                except ValueError:
                    pass
        if key == key_field:
            cur = {}
            out[val] = cur
        elif cur is not None:
            cur[key] = val
    logger.info(f"rsmod_toml: {len(out)} {key_field} entries from {path.name}")
    return out
