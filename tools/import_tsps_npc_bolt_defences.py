"""Import the NPC attributes read by TSPS EnchantedBolts."""

import argparse
import json
from pathlib import Path
import subprocess

from api.npc.bolt_defences import BOLT_DEFENCES_PATH
from api.parsers.entity_defs import _parse_config_dump
from tools.import_tsps_npc_ranged_defence import SOURCE, normalize_name
from tools.import_tsps_weapon_stances import DUMPS, TSPS_REVISION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=BOLT_DEFENCES_PATH.parents[2] / "tsps")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    monsters = json.loads(subprocess.check_output(
        ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{SOURCE}"],
    ))
    npcs = _parse_config_dump(DUMPS / "config" / "dump.npc")
    attributes = {name: [] for name in ("dragon", "fiery", "undead")}
    for key, row in sorted(monsters.items(), key=lambda entry: int(entry[0])):
        npc_id = int(key)
        npc = npcs.get(npc_id)
        name = normalize_name(row.get("name"))
        if npc is None or row["id"] != npc_id or not name or name != normalize_name(npc.name):
            continue
        for attribute in attributes.keys() & set(row.get("attributes") or ()):
            attributes[attribute].append(npc_id)

    source = f"https://github.com/RSPSApp/tsps/blob/{TSPS_REVISION}/{SOURCE}"
    output = f"{{\n  \"source\": {json.dumps(source)},\n  \"attributes\": {{\n"
    groups = []
    for name, ids in attributes.items():
        rows = ["      " + ", ".join(map(str, ids[i:i + 16])) for i in range(0, len(ids), 16)]
        groups.append(f"    {json.dumps(name)}: [\n" + ",\n".join(rows) + "\n    ]")
    output += ",\n".join(groups)
    output += "\n  }\n}\n"
    print(", ".join(f"{len(ids)} {name}" for name, ids in attributes.items()))
    if args.check:
        if BOLT_DEFENCES_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "TSPS NPC bolt defences are out of date.\n")
    else:
        BOLT_DEFENCES_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
