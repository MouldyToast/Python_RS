"""Melee charge payment from TSPS BladeOfSaeldor.plugin.js."""

from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from content.items.crystal_weapon import CrystalWeapon
from engine.plugin.scripts.plugin_script import PluginScript

BLADE = CrystalWeapon(
    name="blade of Saeldor",
    charged=23995,
    inactive=23997,
    charges_key="blade-of-saeldor:charges",
    used_per_percent=1000,
)


def start_swing(session, slot, weapon):
    spent = BLADE.use_charge(session, weapon)
    session.worn[slot] = spent
    return spent


class BladeOfSaeldorPlugin(PluginScript):
    def startup(self, context):
        bus = context.event_bus
        BLADE.attach(bus)



class BladeOfSaeldorEffects(WeaponEffectPlugin):
    items = (BLADE.charged,)
    effects = WeaponEffects(start_swing=start_swing, finish_swing=BLADE.finish_depletion)
