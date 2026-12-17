from api.combat.combat_weapon.special_attack_energy import add_special_energy
from api.combat.death.npc_death_hooks import NpcDeathKillHook
from api.config import refs
from api.player_output.output import _send_player_spotanim
from api.player_output.ui_api import mes, run_client_script
from content.skills.magic import arceuus_defs as ad
from engine.events.event_bus import PluginModule
from engine.game.inv import _get_inv, inv_remove, inv_send
from engine.game.player_queue import is_delayed
from engine.game.projectile import tile_distance

MAX_DISTANCE = 16
PVP_GRACE_TICKS = 10
RESTORED_ENERGY = 150


def read_rite(session, slot, obj_id, **_):
    if is_delayed(session) or session.hp <= 0 or session.combat.dying_ticks >= 0:
        return
    upgrade = refs.varbits.death_charge_scroll_used
    if session.varps.get_varbit(upgrade):
        mes(session, "You have already learned the rite of vile transference.")
        return
    inv = _get_inv(session)
    if inv_remove(inv, obj_id, slot=slot):
        inv_send(session, inv)
        session.varps.set_varbit(upgrade, 1)
        mes(session, "You study the rite. Your Death Charge spell has been permanently upgraded.")


def end_death_charge(player):
    player.combat.death_charge_charges = 0
    player.varps.set_varbit(refs.varbits.arceuus_death_charge_active, 0)
    run_client_script(player, refs.client_scripts.buff_bar_start, ad.DEATH_CHARGE_ACTIVE_BUFF, 0)
    upgraded = player.varps.get_varbit(refs.varbits.death_charge_scroll_used)
    _send_player_spotanim(player, ad.DEATH_CHARGE_UPGRADED_END_GFX if upgraded else ad.DEATH_CHARGE_END_GFX)


class DeathChargeKillHook(PluginModule, NpcDeathKillHook):
    def bind(self, server):
        self.server = server
        server.npc_death_hooks.add_kill_hook(self)

    def on_kill(self, context):
        player, npc = context.hero, context.npc
        combat = player.combat
        if not combat.death_charge_charges:
            return
        tick = self.server.tick
        if not combat.spell_ticks_left(refs.varbits.arceuus_death_charge_cooldown, tick):
            return
        last_pvp = getattr(player, "last_combat_pvp", None)
        if last_pvp is not None and tick - last_pvp <= PVP_GRACE_TICKS:
            return
        if player.cur_level != npc.level:
            return
        if tile_distance(player.cur_x, player.cur_z, npc.cur_x, npc.cur_z) > MAX_DISTANCE:
            return

        add_special_energy(player, RESTORED_ENERGY)
        mes(player, "<col=a53fff>Some of your special attack energy has been restored.</col>")
        if combat.death_charge_charges == 1:
            end_death_charge(player)
        else:
            combat.death_charge_charges -= 1
