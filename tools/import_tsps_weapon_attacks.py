"""Import normal attack animations from pinned TSPS and revision-243 dbtable 78."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from api.combat.combat_weapon.weapon_attack_animations import WEAPON_ATTACKS_PATH
from api.parsers.entity_defs import _parse_config_dump
from tools.import_tsps_weapon_stances import DUMPS, TSPS_REVISION, TSPS_SOURCE


STYLE_SOURCE = "server/data/definitions/item-combat-styles.json"
ATTACK_TYPES = {"Stab": "stab", "Slash": "slash", "Crush": "crush", "Magic": "magic",
                "Ranged XP": "range", "Magic XP": "magic"}


def cache_styles(path):
    categories = {}
    for row in path.read_text(encoding="utf-8").split("\n\n"):
        if "\ntable=combat_interface_weapon_category\n" not in row:
            continue
        category = int(re.search(r"^data=id,(\d+)$", row, re.M)[1])
        styles = categories[category] = {}
        for child, description in re.findall(r"^data=button,(\d+),[^,]*,([^,]*)", row, re.M):
            tokens = re.findall(r"\(([^)]+)\)", description)
            styles[int(child)] = next((ATTACK_TYPES[t] for t in tokens if t in ATTACK_TYPES), None)
    return categories


def import_attacks(rows, styles, objects, cache_categories, sequence_ids):
    skipped = Counter()
    interfaces = {}
    for name, weapon in styles["weaponInterfaces"].items():
        category = weapon["category"]
        by_child = {}
        for fight_type in weapon["fightTypes"]:
            style = styles["fightTypes"][fight_type]
            child = style["childId"]
            attack_type = style["attackType"].lower()
            if cache_categories.get(category, {}).get(child) != attack_type:
                skipped["fight styles without a matching rev243 attack type"] += 1
                continue
            animation = style["animation"]
            npc_animation = style.get("npcAnimation", animation)
            if not all(seq > 0 and seq in sequence_ids for seq in (animation, npc_animation)):
                skipped["fight styles without valid rev243 sequences"] += 1
                continue
            if child in by_child:
                raise ValueError(f"Duplicate fight style slot {child} for {name}")
            by_child[child] = [attack_type, animation, npc_animation]
        if by_child:
            interfaces[name] = [category, by_child]

    items = {}
    for row in rows:
        item = objects.get(row["id"])
        interface = row.get("weaponInterface")
        if (item is None or item.raw.get("wearpos") != "righthand" or
                item.name.strip().casefold() in ("", "null") or
                item.name.strip().casefold() != row["name"].strip().casefold() or
                interface not in interfaces):
            continue
        attack = row.get("attackAnim", -1)
        sequences = attack.values() if isinstance(attack, dict) else (attack,)
        if any(seq != -1 and (seq <= 0 or seq not in sequence_ids) for seq in sequences):
            raise ValueError(f"Invalid revision-243 attack sequence on {item.id}: {attack}")
        if item.id in items:
            raise ValueError(f"Duplicate TSPS weapon ID {item.id}")
        items[item.id] = [interface, attack] if attack != -1 else [interface]
    return interfaces, items, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=WEAPON_ATTACKS_PATH.parents[2] / "tsps")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read_source(path):
        return json.loads(subprocess.check_output(
            ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{path}"]
        ))

    objects = _parse_config_dump(DUMPS / "config" / "dump.obj")
    symbols = (DUMPS / "symbols" / "seq.sym").read_text(encoding="utf-8")
    sequence_ids = {int(line.split("\t", 1)[0]) for line in symbols.splitlines() if line}
    interfaces, items, skipped = import_attacks(
        read_source(TSPS_SOURCE), read_source(STYLE_SOURCE), objects,
        cache_styles(DUMPS / "config" / "dump.dbrow"), sequence_ids,
    )

    def section(mapping):
        return ",\n".join(f'    "{key}": {json.dumps(mapping[key], sort_keys=True)}'
                          for key in sorted(mapping))

    output = (f'{{\n  "source": "{TSPS_REVISION}",\n  "interfaces": {{\n{section(interfaces)}\n'
              f'  }},\n  "items": {{\n{section(items)}\n  }}\n}}\n')
    print(f"{len(items)} items across {len(interfaces)} verified weapon interfaces.")
    for reason, count in sorted(skipped.items()):
        print(f"Skipped {count} {reason}.")
    if args.check:
        if not WEAPON_ATTACKS_PATH.exists() or WEAPON_ATTACKS_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "Weapon attack data is out of date. Run the importer without --check.\n")
    else:
        WEAPON_ATTACKS_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
