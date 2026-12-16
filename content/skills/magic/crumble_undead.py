"""Crumble Undead spell and its interaction with Vorkath's spawn."""

from api.combat.combat_formulas.combat_attributes import PARAM_UNDEAD
from api.player_output.ui_api import mes
from content.bosses.vorkath.mechanics import ZOMBIFIED_SPAWN
from content.skills.magic.elemental_spells import ElementalSpellAttack
from engine.plugin.scripts.plugin_script import PluginScript


class CrumbleUndeadAttack(ElementalSpellAttack):
    def attack(self, session, target, attack, tick=0):
        if (target.type_id != ZOMBIFIED_SPAWN
                and not (target.defn and target.defn.param_int(PARAM_UNDEAD))):
            mes(session, "Crumble Undead can only target undead creatures.")
            return False
        return super().attack(session, target, attack, tick=tick)

    def _roll_damage(self, session, target, attack, cast_result):
        if target.type_id == ZOMBIFIED_SPAWN:
            return target.hp
        return super()._roll_damage(session, target, attack, cast_result)


class CrumbleUndeadPlugin(PluginScript):
    def startup(self, context, server):
        spell_def = server.entity_defs.objs_by_sym.get("39_crumble_undead")
        if spell_def is None:
            return
        spell = server.magic_spell_registry.get_obj_spell(spell_def.id)
        if spell is None:
            return
        server.spell_attack_repo.register(spell.obj, CrumbleUndeadAttack(
            manager=server.spell_attack_manager,
            entity_defs=server.entity_defs,
            staff_anim=724,
            unarmed_anim=724,
            launch=145,
            travel=146,
            impact=147,
            cast_sound=122,
            hit_sound=124,
            get_max_hit=lambda _: spell.max_hit,
        ))
