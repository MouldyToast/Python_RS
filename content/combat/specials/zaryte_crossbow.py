"""Evoke from TSPS ZaryteCrossbow.SpecialAttack.js."""

from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


_PROFILE = SpecType(
    name="Evoke",
    accuracy_mult=2.0,
    effects=("guaranteed_bolt_proc_on_accurate_hit",),
    seq_id=9166,
    projectile_spotanim_id=1995,
    attack_synth_id=2695,
)

EVOKE = CrossbowSpecial(
    sequence=_PROFILE.seq_id, projectile=_PROFILE.projectile_spotanim_id,
    trajectory=PROJ_BOLT._replace(start_height=176, progress=72),
    sound=_PROFILE.attack_synth_id, guaranteed_on_accuracy=True,
)


SPECIAL = CombatSpecial(
    id="zaryte_crossbow",
    item_ids=(26374, 27186),
    profile=_PROFILE,
    energy_tenths=750,
    can_attack=EVOKE.can_attack,
    attack=EVOKE.attack,
)


class ZaryteCrossbowSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
