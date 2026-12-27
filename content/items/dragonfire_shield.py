"""Absorb a dragon's breath on the equipped shield or ward."""
from api.combat.combat_commons.dragonfire_protection import (
    ABSORBING_SHIELDS, CHARGES_KEY, MAX_CHARGES, shield_charges,
)
from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.player_output.output import _send_player_spotanim, _synth_sound
from api.player_output.ui_api import spam
from engine.events.event_bus import PluginScript
from engine.game.item import item_meta, item_stack


class DragonfireShield(PluginScript):
    def startup(self, bus, server):
        self.server = server
        bus.subscribe_unbound("dragonfire_breath", self.absorb)

    def absorb(self, session, **_):
        item = session.worn[WEARPOS_LEFTHAND]
        if not item:
            return
        charged = ABSORBING_SHIELDS.get(item[0], item[0])
        if charged not in ABSORBING_SHIELDS.values():
            return
        count = shield_charges(item)
        if count == MAX_CHARGES:
            spam(session, "Your dragonfire shield is already fully charged.")
            return
        meta = dict(item_meta(item) or {})
        if count + 1 == MAX_CHARGES:
            meta.pop(CHARGES_KEY, None)
        else:
            meta[CHARGES_KEY] = count + 1
        session.worn[WEARPOS_LEFTHAND] = item_stack(charged, item[1], meta)
        after_equipment_change(self.server.combat_system.equip_ctx, session, preserve_special=True)
        spam(session, "Your dragonfire shield glows more brightly.")
        session.player_info_state.set_sequence(6695, 30)
        _send_player_spotanim(session, 1160 + count // 10, delay=30)
        _synth_sound(session, 3750)
        _synth_sound(session, 3740)
