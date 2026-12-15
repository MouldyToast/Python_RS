"""Regenerate the revision-243 weapon stances from the pinned TSPS checkout."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from api.combat.combat_commons.bas_anim_data import DEFAULT_BAS, WEAPON_STANCES_PATH
from api.parsers.entity_defs import _parse_config_dump


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DUMPS = PROJECT_ROOT / "data" / "osrs-dumps"
TSPS_CHECKOUT = PROJECT_ROOT.parent / "tsps"
TSPS_REVISION = "083efe0615f4aea3bfe443362b3546dd647bd43d"
TSPS_SOURCE = "server/data/definitions/item-gameplay.json"
# PlayerAppearance sequence order: idle, stand turn, forward, back, left, right, run.
# The TSPS CW field maps to walk-left (Venator's _stepleft), CCW to walk-right.
STANCE_FIELDS = (
    "standAnim", "standTurnAnim", "walkAnim", "turn180Anim", "turn90CWAnim", "turn90CCWAnim", "runAnim",
)
# Revision-243 walk-back and female variants for the sequence-restricted weapons,
# keyed by the TSPS forward walk. Both charged and uncharged forms share them.
RESTRICTED_STANCES = {
    15119: (15120, (15126, 15127, 15128, 15129)),  # Obligator
    15136: (15137, (15142, 15143, 15144, 15145)),  # Zorya's tome
}


def restricted_stances(item, stance, sequences):
    allowed = {sequences[name] for name in item.raw["keeponlyduringseqs"].split(",")}
    idle, _, walk, _, _, _, run = stance
    back, (female_idle, female_walk, female_back, female_run) = RESTRICTED_STANCES[walk]
    # TSPS's movement selector falls back to forward walk when a turn or sidestep
    # has no sequence. These items have a dedicated backward walk in the cache.
    fallback = (idle, walk, walk, back, walk, walk, run)
    male = tuple(seq if seq in allowed else substitute for seq, substitute in zip(stance, fallback))
    female = (female_idle, female_walk, female_walk, female_back, female_walk, female_walk, female_run)
    if not set(male + female) <= allowed:
        raise ValueError(f"Movement sequences are not kept by revision-243 item {item.id}")
    return male, female


def import_stances(rows, objects, sequences):
    stances = {}
    female_stances = {}
    skipped = Counter()
    seen = set()
    sequence_ids = set(sequences.values())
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
        if "keeponlyduringseqs" in item.raw:
            stance, female_stances[item_id] = restricted_stances(item, stance, sequences)
        stances[item_id] = stance
    skipped["no TSPS row"] = sum(
        item.raw.get("wearpos") == "righthand" for item in objects.values()
    ) - len(seen)
    return stances, female_stances, skipped


def check_animation_coverage(path, **sections):
    """Stop a refresh from silently dropping previously imported animation IDs."""
    if not path.exists():
        return
    previous = json.loads(path.read_text(encoding="utf-8"))
    for name, rows in sections.items():
        missing = set(map(int, previous[name])) - rows.keys()
        if missing:
            raise ValueError(f"Review lost {name} coverage before replacing {path.name}: {sorted(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=TSPS_CHECKOUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    source = subprocess.check_output(
        ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{TSPS_SOURCE}"]
    )
    objects = _parse_config_dump(DUMPS / "config" / "dump.obj")
    symbols = (DUMPS / "symbols" / "seq.sym").read_text(encoding="utf-8")
    sequences = {name: int(seq) for seq, name in (line.split("\t", 1) for line in symbols.splitlines() if line)}
    stances, female_stances, skipped = import_stances(json.loads(source), objects, sequences)

    def format_rows(rows):
        return ",\n".join(f'    "{item_id}": {json.dumps(rows[item_id])}' for item_id in sorted(rows))

    output = f'{{\n  "source": "{TSPS_REVISION}:{TSPS_SOURCE}",\n  "stances": {{\n'
    output += format_rows(stances) + '\n  },\n  "femaleStances": {\n'
    output += format_rows(female_stances) + "\n  }\n}\n"

    previous = (json.loads(WEAPON_STANCES_PATH.read_text(encoding="utf-8"))["stances"]
                if WEAPON_STANCES_PATH.exists() else {})
    current = {str(item_id): list(stance) for item_id, stance in stances.items()}
    added = len(current.keys() - previous.keys())
    removed = len(previous.keys() - current.keys())
    changed = sum(current[key] != previous[key] for key in current.keys() & previous.keys())
    print(f"{len(stances)} verified stances. Added {added}, changed {changed}, removed {removed}.")
    print(f"{len(female_stances)} sequence-restricted items with female stances.")
    print("Skipped " + ", ".join(f"{count} {reason}" for reason, count in sorted(skipped.items())))
    if args.check:
        if not WEAPON_STANCES_PATH.exists() or WEAPON_STANCES_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "Weapon stance data is out of date. Run the importer without --check.\n")
    else:
        check_animation_coverage(WEAPON_STANCES_PATH, stances=stances, femaleStances=female_stances)
        WEAPON_STANCES_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
