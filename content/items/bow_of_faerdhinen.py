"""Per-shot charge payment from TSPS BowOfFaerdhinen.plugin.js."""

from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN, INACTIVE_BOW_OF_FAERDHINEN
from content.items.crystal_weapon import CrystalWeapon
from engine.plugin.scripts.plugin_script import PluginScript

BOW = CrystalWeapon(
    name="bow of Faerdhinen",
    charged=BOW_OF_FAERDHINEN,
    inactive=INACTIVE_BOW_OF_FAERDHINEN,
    charges_key="bow-of-faerdhinen:charges",
    used_per_percent=2000,
)


def finish_shot(session, slot, fired_item, equip_ctx):
    """Pay after the hit roll. An inactive bow cannot renew the ranged attack."""
    if session.worn[slot] is not fired_item:
        return False
    spent = BOW.use_charge(session, fired_item)
    session.worn[slot] = spent
    return not BOW.finish_depletion(session, slot, spent, equip_ctx)


class BowOfFaerdhinenPlugin(PluginScript):
    def startup(self, context):
        bus = context.event_bus
        BOW.attach(bus)



class BowOfFaerdhinenEffects(WeaponEffectPlugin):
    items = (BOW.charged,)
    effects = WeaponEffects(charges=BOW.charges_of, finish_shot=finish_shot)
