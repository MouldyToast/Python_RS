"""Arceuus Death Charge, bound to the same kill hooks as NPC loot."""

from api.combat.combat_position import edge_distance
from api.combat.combat_weapon.special_attack_energy import add_special_energy
from api.combat.death.npc_death_hooks import NpcDeathKillHook
from api.player_output.output import _send_player_spotanim
from api.player_output.ui_api import mes
from content.skills.magic import arceuus_defs as ad
from engine.plugin.module.plugin_module import PluginModule
from typing import Callable


class DeathChargeModule(PluginModule):
    def bind(self, bindings):
        bindings.add_set_binding(NpcDeathKillHook, DeathChargeKillHook)


class DeathChargeKillHook(NpcDeathKillHook):
    def __init__(self, tick: Callable[[], int]):
        self.tick = tick

    def on_kill(self, context):
        player, npc = context.hero, context.npc
        if not getattr(player, "death_charge_active", False):
            return
        if self.tick() >= player.death_charge_until:
            return
        last_pvp = getattr(player, "last_combat_pvp", None)
        if last_pvp is not None and self.tick() - last_pvp <= 10:
            return
        if player.cur_level != npc.level or edge_distance(player, npc) > 16:
            return

        add_special_energy(player, 150)
        player.death_charge_charges -= 1
        if not player.death_charge_charges:
            player.death_charge_active = False
            player.death_charge_until = 0
            player.varps.set_varbit(ad.DEATH_CHARGE_ACTIVE_VARBIT, 0)
        _send_player_spotanim(player, ad.DEATH_CHARGE_UPGRADED_END_GFX
                              if player.death_charge_upgraded else ad.DEATH_CHARGE_END_GFX)
        mes(player, "<col=a53fff>Some of your special attack energy has been restored.</col>")
