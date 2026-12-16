"""Default NPC combat triggers and spell approach handlers."""
from collections.abc import Set
from functools import partial

from api.areas.multiway import in_multiway
from api.combat.combat_commons import COMBAT_ACTIVECOMBAT_DELAY, cancel
from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
from api.combat.pvn_combat import PvNCombat
from api.death.npc_attack_validate_hook import Deny, NpcAttackValidateHook, NpcAttackValidateResult
from api.player_output.output import _msg
from api.script.script_dsl import on_ap_npc_t
from api.script_advanced.npc_script_event_extensions import on_default_ap_npc2, on_default_op_npc2
from api.spells.magic_spell_registry import MagicSpellRegistry
from api.player.player_extensions import clear_route
from engine.plugin.scripts.plugin_script import PluginScript


class PvNCombatScript(PluginScript):
    def __init__(self, combat: PvNCombat, spells: MagicSpellRegistry, runes: MagicRuneManager,
                 attack_validate_hooks: Set[NpcAttackValidateHook]):
        self.combat = combat
        self.spells = spells
        self.runes = runes
        self.attack_validate_hooks = attack_validate_hooks

    def startup(self, context):
        on_default_ap_npc2(context, self.attempt_combat_ap)
        on_default_op_npc2(context, self.attempt_combat_op)
        for spell in self.spells.combat_spells():
            on_ap_npc_t(context, spell.component, partial(self.attempt_combat_spell, spell))

    def attempt_combat_ap(self, session, npc, interaction, tick, **_):
        if self.check_attack(session, npc, tick, approach=interaction):
            self.combat.attack(session, npc, tick, interaction, approach=True)

    def attempt_combat_op(self, session, npc, interaction, tick, **_):
        if self.check_attack(session, npc, tick):
            self.combat.attack(session, npc, tick, interaction)

    def attempt_combat_spell(self, spell, session, npc, interaction, tick, **_):
        # Check access and requirements without spending runes before target validation.
        if self.runes is None or not self.runes.can_cast_spell(session, spell):
            self.stop(session)
            return
        if self.check_attack(session, npc, tick):
            self.combat.attack(session, npc, tick, interaction, spell=spell)

    @staticmethod
    def stop(player):
        cancel(player)
        if player.route_request is not None or player.route_destination.is_not_empty():
            clear_route(player)

    def check_attack(self, player, npc, tick, approach=None):
        state = player.combat
        if (npc.dead or state.dying_ticks >= 0 or self.combat.npc_world.get(npc.slot_id) is not npc
                or (npc.max_hp > 0 and npc.hp <= 0)):
            self.stop(player)
            return False
        bypass = False
        for hook in self.attack_validate_hooks:
            result = hook.validate(player, npc)
            if isinstance(result, Deny):
                _msg(player, result.message)
                if (approach is not None and not getattr(hook, "stops_approach", False)
                        and self.combat.attack_mode(player) == ("melee", 1)):
                    cancel(player)
                    approach.set_ap_range(-1)
                else:
                    self.stop(player)
                return False
            if result is NpcAttackValidateResult.BYPASS_SINGLE_WAY_PVN_RESTRICTION:
                bypass = True
        if not npc.defn or not any((op or "").lower() == "attack" for op in npc.defn.ops.values()):
            _msg(player, "You can't attack this npc.")
            self.stop(player)
            return False
        if getattr(npc, "pvp_interruption_until", 0) > tick:
            _msg(player, "You can't attack that monster right now.")
            self.stop(player)
            return False
        if bypass or in_multiway(player):
            return True
        if (state.last_combat + COMBAT_ACTIVECOMBAT_DELAY >= tick
                and state.aggressive_npc_index not in (-1, npc.slot_id)):
            _msg(player, "I'm already under attack.")
        elif (npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick
              and npc.aggressive_player not in (-1, player.slot_id)):
            _msg(player, "Someone else is fighting that.")
        else:
            return True
        self.stop(player)
        return False
