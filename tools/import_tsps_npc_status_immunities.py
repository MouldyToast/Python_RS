"""Import toxin immunity flags from the pinned TSPS status definitions."""

import argparse
import json
from pathlib import Path
import subprocess

from api.npc.status_immunities import NPC_STATUS_IMMUNITIES_PATH
from api.parsers.entity_defs import _parse_config_dump
from tools.import_tsps_npc_ranged_defence import normalize_name
from tools.import_tsps_weapon_stances import DUMPS, TSPS_REVISION

SOURCE = "server/data/definitions/npc-status-immunities.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=NPC_STATUS_IMMUNITIES_PATH.parents[2] / "tsps")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = json.loads(subprocess.check_output(
        ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{SOURCE}"]
    ))
    if data["schema_version"] != 1:
        raise ValueError("Unsupported TSPS NPC status immunity schema")
    npcs = _parse_config_dump(DUMPS / "config" / "dump.npc")
    matches = 0
    immune = {"poison": [], "venom": []}
    for key, row in sorted(data["npcs"].items(), key=lambda pair: int(pair[0])):
        npc_id = int(key)
        npc = npcs.get(npc_id)
        name = normalize_name(row.get("name"))
        if npc is None or not name or name != normalize_name(npc.name):
            continue
        matches += 1
        for status, ids in immune.items():
            if row.get(f"immune_{status}") is True:
                ids.append(npc_id)
    source = f"https://github.com/RSPSApp/tsps/blob/{TSPS_REVISION}/{SOURCE}"
    output = "{\n  \"source\": " + json.dumps(source)
    for status, ids in immune.items():
        lines = ["    " + ", ".join(map(str, ids[i:i + 16])) for i in range(0, len(ids), 16)]
        output += f',\n  "{status}": [\n' + ",\n".join(lines) + "\n  ]"
    output += "\n}\n"
    print(f"{matches} revision-243 records matched by ID and name. "
          f"{len(immune['poison'])} poison immune, {len(immune['venom'])} venom immune.")
    if args.check:
        if NPC_STATUS_IMMUNITIES_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "NPC status immunity data is out of date.\n")
    else:
        NPC_STATUS_IMMUNITIES_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
