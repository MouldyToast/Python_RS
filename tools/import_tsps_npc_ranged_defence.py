"""Import the three ranged defence bonuses from the pinned TSPS monster dump."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
import subprocess

from api.npc.combat_npc_defs import NPC_RANGED_DEFENCE_PATH
from api.parsers.entity_defs import _parse_config_dump
from tools.import_tsps_weapon_stances import DUMPS, TSPS_REVISION


SOURCE = "server/data/definitions/monsters-complete.json"


def normalize_name(value):
    return " ".join(value.lower().split()) if isinstance(value, str) else ""


def import_defence(rows, npcs):
    groups = defaultdict(list)
    skipped = 0
    for key, row in sorted(rows.items(), key=lambda entry: int(entry[0])):
        npc_id = int(key)
        npc = npcs.get(npc_id)
        name = normalize_name(row.get("name"))
        if npc is None or npc_id != row["id"] or not name or name != normalize_name(npc.name):
            skipped += 1
            continue
        bonuses = tuple(row.get(f"defence_ranged_{kind}") for kind in ("light", "standard", "heavy"))
        if any(value is not None and type(value) is not int for value in bonuses):
            raise ValueError(f"Invalid ranged defence for NPC {npc_id}: {bonuses}")
        if any(value is not None for value in bonuses):
            groups[bonuses].append(npc_id)
    return [
        {"light": light, "standard": standard, "heavy": heavy, "npcIds": ids}
        for (light, standard, heavy), ids in groups.items()
    ], skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=NPC_RANGED_DEFENCE_PATH.parents[2] / "tsps")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = subprocess.check_output(
        ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{SOURCE}"]
    )
    groups, skipped = import_defence(
        json.loads(source), _parse_config_dump(DUMPS / "config" / "dump.npc"),
    )
    source_url = f"https://github.com/RSPSApp/tsps/blob/{TSPS_REVISION}/{SOURCE}"
    output = (f'{{\n  "source": "{source_url}",\n'
              '  "derivedFrom": "OSRS Wiki via RSPSApp/osrsreboxed-db",\n  "groups": [\n')
    output += ",\n".join("    " + json.dumps(group) for group in groups) + "\n  ]\n}\n"
    npc_count = sum(len(group["npcIds"]) for group in groups)
    print(f"{npc_count} revision-243 NPCs across {len(groups)} ranged defence combinations. Skipped {skipped} ID or name mismatches.")
    if args.check:
        if not NPC_RANGED_DEFENCE_PATH.exists() or NPC_RANGED_DEFENCE_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "NPC ranged defence data is out of date. Run the importer without --check.\n")
    else:
        NPC_RANGED_DEFENCE_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
