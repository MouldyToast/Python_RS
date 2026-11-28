"""
multiloc_builder.py — build the multiloc resolution table at startup.

Scans entity_defs.locs for entries with a `multivar` field, resolves
the var name (varbit or varp) and each multiloc value→loc_sym_name
to numeric IDs. Produces a dict suitable for
InteractionDispatcher._multiloc_table:

    {base_loc_id: ("varbit"|"varp", var_id, {value: resolved_loc_id}, default_loc_id|None)}

Called once from game_server.py. ~4,675 multiloc locs in rev 239.
"""

import logging
from pathlib import Path

logger = logging.getLogger("rsprox.multiloc")


def build_multiloc_table(entity_defs, varbit_store, dumps_path):
    """Build {base_loc_id: (var_kind, var_id, {val: loc_id}, default_loc|None)}
    from entity_defs.locs that have multivar + _multilocs fields.

    Resolution order for multivar name:
      1. varbit.sym (most multilocs use varbits)
      2. varp.sym   (a few, like mcannon varp 0, use varps directly)
    """
    dumps_path = Path(dumps_path)

    # Build name → id reverse lookups from sym files.
    varbit_by_name = {}
    varp_by_name = {}
    for filename, target in [("varbit.sym", varbit_by_name),
                             ("varp.sym", varp_by_name)]:
        p = dumps_path / "symbols" / filename
        if not p.exists():
            continue
        with open(p, encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2 and parts[0].isdigit():
                    target[parts[1]] = int(parts[0])

    # Build loc sym_name → loc_id from entity_defs.
    loc_by_name = {}
    for loc_id, defn in entity_defs.locs.items():
        if defn.sym_name:
            loc_by_name[defn.sym_name] = loc_id

    table = {}
    skipped = 0

    for loc_id, defn in entity_defs.locs.items():
        var_name = defn.raw.get("multivar")
        multilocs = defn.raw.get("_multilocs")
        if not var_name:
            continue

        # Resolve var name → (kind, numeric id).
        if var_name in varbit_by_name:
            var_kind = "varbit"
            var_id = varbit_by_name[var_name]
        elif var_name in varp_by_name:
            var_kind = "varp"
            var_id = varp_by_name[var_name]
        else:
            skipped += 1
            logger.debug(f"multiloc {loc_id}: unknown var '{var_name}'")
            continue

        # Resolve each multiloc entry: "index,loc_sym_name" → {int: int}.
        # Entries with idx_str == "default" go into default_loc instead.
        locs = {}
        default_loc = None
        if multilocs:
            for entry in multilocs:
                comma = entry.find(",")
                if comma < 0:
                    continue
                idx_str = entry[:comma]
                loc_sym = entry[comma + 1:]
                resolved = loc_by_name.get(loc_sym)
                if idx_str == "default":
                    if resolved is not None:
                        default_loc = resolved
                    else:
                        logger.debug(
                            f"multiloc {loc_id}[default]: "
                            f"unknown loc sym '{loc_sym}'")
                    continue
                try:
                    idx = int(idx_str)
                except ValueError:
                    continue
                if resolved is not None:
                    locs[idx] = resolved
                else:
                    logger.debug(
                        f"multiloc {loc_id}[{idx}]: "
                        f"unknown loc sym '{loc_sym}'")

        if locs or default_loc is not None:
            table[loc_id] = (var_kind, var_id, locs, default_loc)

    logger.info(
        f"MultilocTable: {len(table)} multiloc locs resolved "
        f"({skipped} skipped — unknown var name)")
    return table