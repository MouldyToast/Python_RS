"""Regenerate the revision-243 weapon stances from the pinned TSPS checkout."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from api.combat.combat_commons.bas_anim_data import DEFAULT_BAS, WEAPON_STANCES_PATH
from api.parsers.entity_defs import _parse_config_dump


DUMPS = WEAPON_STANCES_PATH.parent / "osrs-dumps"
TSPS_REVISION = "50f1ef12fb128611b8d75fec26337095021cef22"
TSPS_SOURCE = "server/data/definitions/item-gameplay.json"
# PlayerAppearance sequence order: idle, stand turn, forward, back, left, right, run.
# The TSPS CW field maps to walk-left (Venator's _stepleft), CCW to walk-right.
STANCE_FIELDS = (
    "standAnim", "standTurnAnim", "walkAnim", "turn180Anim", "turn90CWAnim", "turn90CCWAnim", "runAnim",
)


def import_stances(rows, objects, sequence_ids):
    stances = {}
    skipped = Counter()
    seen = set()
    for row in rows:
        item_id = row["id"]
        item = objects.get(item_id)
        if item is None or item.raw.get("wearpos") != "righthand":
            continue
        if item_id in seen:
            raise ValueError(f"Duplicate TSPS weapon ID {item_id}")
        seen.add(item_id)
        name = item.name.strip().casefold()
        if name in ("", "null") or name != row["name"].strip().casefold():
            skipped["name mismatch or unnamed"] += 1
            continue
        stance = tuple(row.get(field, default) for field, default in zip(STANCE_FIELDS, DEFAULT_BAS))
        if any(type(seq) is not int or not 0 <= seq < 65535 or seq not in sequence_ids for seq in stance):
            raise ValueError(f"TSPS weapon {item_id} has an invalid revision-243 stance: {stance}")
        stances[item_id] = stance
    skipped["no TSPS row"] = sum(
        item.raw.get("wearpos") == "righthand" for item in objects.values()
    ) - len(seen)
    return stances, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=WEAPON_STANCES_PATH.parents[2] / "tsps")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    source = subprocess.check_output(
        ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{TSPS_SOURCE}"]
    )
    objects = _parse_config_dump(DUMPS / "config" / "dump.obj")
    symbols = (DUMPS / "symbols" / "seq.sym").read_text(encoding="utf-8")
    sequence_ids = {int(line.split("\t", 1)[0]) for line in symbols.splitlines() if line}
    stances, skipped = import_stances(json.loads(source), objects, sequence_ids)
    lines = [f'    "{item_id}": {json.dumps(stances[item_id])}' for item_id in sorted(stances)]
    output = f'{{\n  "source": "{TSPS_REVISION}:{TSPS_SOURCE}",\n  "stances": {{\n'
    output += ",\n".join(lines) + "\n  }\n}\n"

    previous = (json.loads(WEAPON_STANCES_PATH.read_text(encoding="utf-8"))["stances"]
                if WEAPON_STANCES_PATH.exists() else {})
    current = {str(item_id): list(stance) for item_id, stance in stances.items()}
    added = len(current.keys() - previous.keys())
    removed = len(previous.keys() - current.keys())
    changed = sum(current[key] != previous[key] for key in current.keys() & previous.keys())
    print(f"{len(stances)} verified stances. Added {added}, changed {changed}, removed {removed}.")
    print("Skipped " + ", ".join(f"{count} {reason}" for reason, count in sorted(skipped.items())))
    if args.check:
        if not WEAPON_STANCES_PATH.exists() or WEAPON_STANCES_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "Weapon stance data is out of date. Run the importer without --check.\n")
    else:
        WEAPON_STANCES_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
