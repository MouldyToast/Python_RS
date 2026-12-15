"""Import normal attack animations from pinned TSPS and revision-243 dbtable 78."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from api.combat.combat_weapon.weapon_attack_animations import WEAPON_ATTACKS_PATH
from api.parsers.entity_defs import _parse_config_dump
from tools.import_tsps_weapon_stances import (
    DUMPS, TSPS_CHECKOUT, TSPS_REVISION, TSPS_SOURCE, check_animation_coverage,
)


STYLE_SOURCE = "server/data/definitions/item-combat-styles.json"
SOUND_SOURCE = "server/src/main/typescript/elvarg/game/Sound.ts"
ATTACK_TYPES = {"Stab": "stab", "Slash": "slash", "Crush": "crush", "Magic": "magic",
                "Ranged XP": "range", "Magic XP": "magic"}
XP_STYLES = {"Attack XP": "accurate", "Strength XP": "aggressive",
             "Shared XP": "controlled", "Defence XP": "defensive"}


def cache_styles(path):
    categories = {}
    for row in path.read_text(encoding="utf-8").split("\n\n"):
        if "\ntable=combat_interface_weapon_category\n" not in row:
            continue
        category = int(re.search(r"^data=id,(\d+)$", row, re.M)[1])
        styles = categories[category] = {}
        for child, description in re.findall(r"^data=button,(\d+),[^,]*,([^,]*)", row, re.M):
            tokens = re.findall(r"\(([^)]+)\)", description)
            attack = next((ATTACK_TYPES[t] for t in tokens if t in ATTACK_TYPES), None)
            xp_style = next((XP_STYLES[t] for t in tokens if t in XP_STYLES), None)
            styles[int(child)] = attack, xp_style
    return categories


def import_attacks(rows, styles, objects, cache_categories, sequence_ids, sounds, synth_ids):
    skipped = Counter()
    interfaces = {}
    for name, weapon in styles["weaponInterfaces"].items():
        category = weapon["category"]
        by_child = {}
        spell_children = set()
        for fight_type in weapon["fightTypes"]:
            style = styles["fightTypes"][fight_type]
            child = style["childId"]
            attack_type = style["attackType"].lower()
            cache_attack, xp_style = cache_categories.get(category, {}).get(child, (None, None))
            # Some cache buttons have no damage or XP type (Aim and Fire,
            # Block). Validate their presentation without enabling an attack.
            presentation_only = child in cache_categories.get(category, {}) and cache_attack is None
            if not presentation_only and cache_attack != attack_type:
                skipped["fight styles without a matching rev243 attack type"] += 1
                continue
            tsps_style = style["style"].lower()
            if xp_style is not None and xp_style != tsps_style:
                raise ValueError(f"Revision-243 XP style mismatch for {fight_type}: {xp_style} != {tsps_style}")
            animation = style["animation"]
            npc_animation = style.get("npcAnimation", animation)
            # Powered staff casts supply their own animation. Keep the validated
            # interface for category lookup without exporting sequence zero.
            if name == "POWERED_STAFF" and attack_type == "magic" and animation == npc_animation == 0:
                spell_children.add(child)
                continue
            if not all(seq > 0 and seq in sequence_ids for seq in (animation, npc_animation)):
                skipped["fight styles without valid rev243 sequences"] += 1
                continue
            if child in by_child:
                raise ValueError(f"Duplicate fight style slot {child} for {name}")
            sound = sounds.get(style["sound"], sounds["WEAPON"])
            if sound not in synth_ids:
                sound = None
            if presentation_only:
                by_child[child] = [None, animation, npc_animation, None, sound]
                continue
            entry = [attack_type, animation, npc_animation, tsps_style, sound]
            if attack_type == "range":
                ranged_style = "rapid" if style.get("rapid") else (
                    "longrange" if tsps_style == "defensive" else "accurate"
                )
                entry.append(ranged_style)
            by_child[child] = entry
        if by_child or (spell_children and spell_children == set(cache_categories[category])):
            speed = weapon["speed"]
            if type(speed) is not int or speed <= 0:
                raise ValueError(f"Invalid interface speed for {name}: {speed}")
            interfaces[name] = [category, by_child, speed]

    items = {}
    blocks = {}
    for row in rows:
        item = objects.get(row["id"])
        interface = row.get("weaponInterface")
        if (item is None or item.raw.get("wearpos") not in ("righthand", "lefthand") or
                item.name.strip().casefold() in ("", "null") or
                item.name.strip().casefold() != row["name"].strip().casefold()):
            continue
        block = row.get("blockAnim", 424)
        if block not in sequence_ids:
            raise ValueError(f"Invalid revision-243 block sequence on {item.id}: {block}")
        blocks[item.id] = block
        if item.raw["wearpos"] != "righthand" or interface not in interfaces:
            continue
        attack = row.get("attackAnim", -1)
        sequences = attack.values() if isinstance(attack, dict) else (attack,)
        if any(seq != -1 and (seq <= 0 or seq not in sequence_ids) for seq in sequences):
            raise ValueError(f"Invalid revision-243 attack sequence on {item.id}: {attack}")
        if item.id in items:
            raise ValueError(f"Duplicate TSPS weapon ID {item.id}")
        items[item.id] = [interface, attack] if attack != -1 else [interface]
    return interfaces, items, blocks, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tsps", type=Path, default=TSPS_CHECKOUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read_source(path):
        return subprocess.check_output(
            ["git", "-C", str(args.tsps), "show", f"{TSPS_REVISION}:{path}"]
        )

    objects = _parse_config_dump(DUMPS / "config" / "dump.obj")
    symbols = (DUMPS / "symbols" / "seq.sym").read_text(encoding="utf-8")
    sequence_ids = {int(line.split("\t", 1)[0]) for line in symbols.splitlines() if line}
    synths = (DUMPS / "symbols" / "synth.sym").read_text(encoding="utf-8")
    synth_ids = {int(line.split("\t", 1)[0]) for line in synths.splitlines() if line}
    sound_source = read_source(SOUND_SOURCE).decode()
    sounds = {name: int(seq) for name, seq in re.findall(
        r"static (?:readonly )?(\w+) = new Sound\((\d+),", sound_source
    )}
    for name, alias in re.findall(r"static (?:readonly )?(\w+) = Sound\.(\w+)", sound_source):
        sounds[name] = sounds[alias]
    interfaces, items, blocks, skipped = import_attacks(
        json.loads(read_source(TSPS_SOURCE)), json.loads(read_source(STYLE_SOURCE)), objects,
        cache_styles(DUMPS / "config" / "dump.dbrow"), sequence_ids, sounds, synth_ids,
    )

    def section(mapping):
        return ",\n".join(f'    "{key}": {json.dumps(mapping[key], sort_keys=True)}'
                          for key in sorted(mapping))

    output = (f'{{\n  "source": "{TSPS_REVISION}",\n  "interfaces": {{\n{section(interfaces)}\n'
              f'  }},\n  "items": {{\n{section(items)}\n'
              f'  }},\n  "blocks": {{\n{section(blocks)}\n  }}\n}}\n')
    print(f"{len(items)} items across {len(interfaces)} verified weapon interfaces.")
    print(f"{len(blocks)} block animations including TSPS defaults.")
    for reason, count in sorted(skipped.items()):
        print(f"Skipped {count} {reason}.")
    if args.check:
        if not WEAPON_ATTACKS_PATH.exists() or WEAPON_ATTACKS_PATH.read_text(encoding="utf-8") != output:
            parser.exit(1, "Weapon attack data is out of date. Run the importer without --check.\n")
    else:
        check_animation_coverage(WEAPON_ATTACKS_PATH, items=items, blocks=blocks)
        WEAPON_ATTACKS_PATH.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
