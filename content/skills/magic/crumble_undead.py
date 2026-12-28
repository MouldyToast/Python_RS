from api.combat.combat_formulas.combat_attributes import PARAM_UNDEAD
from api.combat.combat_weapon.combat_equipment import offensive_magic_bonus
from api.player_output.ui_api import mes
from content.bosses.vorkath.mechanics import ZOMBIFIED_SPAWN
from content.skills.magic.elemental_spells import DirectSpellAttack
from engine.events.event_bus import PluginScript


class CrumbleUndeadAttack(DirectSpellAttack):
    def attack(self, session, target, attack, tick=0):
        if (target.type_id not in (8062, ZOMBIFIED_SPAWN)
                and not (target.defn and target.defn.param_int(PARAM_UNDEAD))):
            mes(session, "Crumble Undead can only target undead creatures.")
            return False
        return super().attack(session, target, attack, tick=tick)

    def _roll_damage(self, session, target, attack, cast_result):
        if target.type_id == ZOMBIFIED_SPAWN:
            if (offensive_magic_bonus(self.manager.equipment, session) <= -64
                    and self.manager.roll_splash(session, target, attack, cast_result)):
                return None
            return target.hp
        if target.type_id == 8062:
            return target.hp
        return super()._roll_damage(session, target, attack, cast_result)


class CrumbleUndeadPlugin(PluginScript):
    def startup(self, bus, server):
        spell_def = server.entity_defs.objs_by_sym.get("39_crumble_undead")
        if spell_def is None:
            return
        spell = server.magic_spell_registry.get_obj_spell(spell_def.id)
        if spell is None:
            return
        server.spell_attack_repo.register(spell.obj, CrumbleUndeadAttack(
            manager=server.spell_attack_manager,
            entity_defs=server.entity_defs,
            cast_anim=724,
            launch=145,
            travel=146,
            impact=147,
            cast_sound=122,
            hit_sound=124,
            max_hit=spell.max_hit,
        ))
