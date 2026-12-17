"""PvN handlers from TSPS EnchantedBolts.plugin.js."""

from functools import cache
import json
from pathlib import Path
import random
from typing import Callable, NamedTuple

from api.combat.combat_weapon.special_attack_registry import CombatPlugin
from api.combat.ranged.ranged_data import ammunition_base_id
from api.npc.bolt_defences import npc_bolt_defences
from api.player_output.output import _send_npc_spotanim, _synth_sound
from api.stats.stats import STAT_PRAYER, STAT_RANGED, base_level, heal_hitpoints, set_current_level
from api.combat.hit.player_hit_processor import apply_typeless_hit


_KANDARIN_HARD_COMPLETE = 4477
_ZARYTE_CROSSBOWS = (26374, 27186)


class BoltHit(NamedTuple):
    damage: int
    on_land: Callable | None = None
    poison_severity: int = 0


@cache
def _bolts_by_name():
    path = Path(__file__).resolve().parents[2] / "data" / "definitions" / "enchanted-bolts.json"
    with path.open(encoding="utf-8") as source:
        return {name: bolt for bolt in json.load(source)["bolts"] for name in bolt["names"]}


def _life_leech(session, _state, _npc, damage, _tick):
    heal_hitpoints(session, damage // 4)


def _blood_forfeit(session, _state, _npc, _damage, _tick):
    apply_typeless_hit(session, session.hp // 10)


def _clear_mind(npc_defs):
    def restore_prayer(session, _state, npc, _damage, _tick):
        points = npc_defs.get(npc.type_id).ranged // 80
        current = session.stats[STAT_PRAYER][0]
        maximum = base_level(session.stats, STAT_PRAYER)
        if points > 0 and current < maximum:
            set_current_level(session, STAT_PRAYER, min(maximum, current + points))

    return restore_prayer


def roll_bolt_effect(equipment, npc_defs, session, npc, weapon_id, ammo_id,
                     max_hit, accurate, damage, chance_multiplier, *, guaranteed_on_accuracy=False):
    """Roll after base damage and before the target's HP cap."""
    unchanged = BoltHit(damage)
    if chance_multiplier == 0:
        return unchanged
    name = equipment.name(ammunition_base_id(ammo_id))
    bolt = _bolts_by_name().get(name)
    if bolt is None or (not accurate and not bolt["ignoresAccuracy"]):
        return unchanged
    chance = bolt["chance"]["npc"] * chance_multiplier
    if not chance:
        return unchanged
    if not (guaranteed_on_accuracy and accurate):
        if session.varps.get_varbit(_KANDARIN_HARD_COMPLETE) == 1:
            chance *= 1.1
        if random.random() >= chance:
            return unchanged

    effect = bolt["effect"]
    zaryte = weapon_id in _ZARYTE_CROSSBOWS
    on_land = None
    poison_severity = 0
    if effect == "lucky-lightning":
        damage += session.stats[STAT_RANGED][0] // (9 if zaryte else 10)
    elif effect == "sea-curse":
        divisor = 15 if npc.type_id in npc_bolt_defences()["fiery"] else 20
        damage += session.stats[STAT_RANGED][0] // (divisor - 2 * zaryte)
    elif effect == "clear-mind":
        on_land = _clear_mind(npc_defs)
    elif effect == "magical-poison":
        poison_severity = 27 if zaryte else 25
    elif effect == "blood-forfeit":
        if session.hp < 10:
            return unchanged
        damage = min(npc.hp * (22 if zaryte else 20) // 100, 110 if zaryte else 100)
        on_land = _blood_forfeit
    elif effect == "armour-piercing":
        damage = random.randint(0, max_hit * (126 if zaryte else 115) // 100)
    elif effect == "dragons-breath":
        defences = npc_bolt_defences()
        if npc.type_id in defences["dragon"] or npc.type_id in defences["fiery"]:
            return unchanged
        damage += session.stats[STAT_RANGED][0] * (22 if zaryte else 20) // 100
    elif effect == "life-leech":
        if npc.type_id in npc_bolt_defences()["undead"]:
            return unchanged
        damage = random.randint(0, max_hit * (132 if zaryte else 120) // 100)
        on_land = _life_leech

    # TSPS PendingHit sets its delay after emitting the damage hook.
    # The graphic and sound therefore encode zero at this point.
    _send_npc_spotanim(session, npc.index, bolt["spotanim"])
    _synth_sound(session, bolt["sound"])
    return BoltHit(damage, on_land, poison_severity)


class EnchantedBoltsPlugin(CombatPlugin):
    def startup(self, bus, server):
        server.special_attack_registry.roll_bolt_effect = roll_bolt_effect
