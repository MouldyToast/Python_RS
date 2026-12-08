"""Per-shot charge payment from TSPS BowOfFaerdhinen.plugin.js."""

from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN, INACTIVE_BOW_OF_FAERDHINEN
from content.items.crystal_weapon import CrystalWeapon
from engine.events.event_bus import PluginScript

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
    updated = BOW.use_charge(session, fired_item)
    session.worn[slot] = updated
    if updated[0] == BOW_OF_FAERDHINEN:
        return True
    if equip_ctx is not None:
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        after_equipment_change(equip_ctx, session, preserve_special=True)
    return False


class BowOfFaerdhinenPlugin(PluginScript):
    def startup(self, bus, server):
        BOW.attach(bus)
