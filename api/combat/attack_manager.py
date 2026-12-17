__all__ = [
    "MAGIC_SPELL_ATTACK_RATE",
    "MAGIC_STAFF_ATTACK_RATE",
    "SpellAttackManager",
    "WeaponAttackManager",
]

import random

from api.combat.combat_commons import (
    ANIM_PRIO_DEFEND, HitType, PendingHit, SYNTH_SPELLFAIL,
    VARBIT_AUTOCAST_SET, cancel,
)
from api.player_output.output import (
    _play_npc_anim, _send_npc_spotanim, _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import (
    STAT_MAGIC, _add_xp, add_magic_defensive_xp, add_magic_xp,
)
from engine.game.proj_types import (
    ProjAnim, proj_end_time, proj_hit_delay,
    PROJ_MAGIC_SPELL, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_magic_defence_roll, player_magic_attack_roll,
)

MAGIC_SPELL_ATTACK_RATE = 5
MAGIC_STAFF_ATTACK_RATE = 4


class SpellAttackManager:
    def __init__(self, rune_manager, equipment, npc_combat,
                 accuracy=None, max_hit=None):
        self.runes = rune_manager
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.accuracy = accuracy
        self.max_hit = max_hit

    def attempt_cast(self, session, attack, target=None, tick=0):
        cast_result = self.runes.attempt_cast(session, attack.spell)
        if cast_result.is_failure:
            self.stop_combat(session)
            return cast_result
        if target is not None:
            from api.combat.combat_weapon.special_attack_registry import equipped_effects
            cast = equipped_effects(self.equipment, session).spell_cast
            if cast:
                cast(session, target, tick)
        self.give_cast_xp(session, attack)
        return cast_result

    @staticmethod
    def give_cast_xp(session, attack):
        _add_xp(session, STAT_MAGIC, int(round(attack.spell.cast_xp * 100)))

    @staticmethod
    def continue_combat_if_autocast(session):
        return session.varps.get_varbit(VARBIT_AUTOCAST_SET) == 1

    @staticmethod
    def stop_combat(session):
        cancel(session)

    @staticmethod
    def give_combat_xp(session, target, attack, damage):
        capped = min(damage, target.hp)
        if attack.defensive:
            add_magic_defensive_xp(session, capped)
        else:
            add_magic_xp(session, capped)

    @staticmethod
    def _used_sunfire(cast_result):
        return (cast_result.consumed_rune
                and getattr(cast_result, "used_sunfire", False))

    def roll_spell_accuracy(self, session, target, attack, cast_result):
        if self.accuracy is not None:
            return self.accuracy.roll_spell_accuracy(
                session, target, attack.spell.obj, attack.spell.spellbook,
                self._used_sunfire(cast_result))
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_ATTACK_MAGIC, worn_bonuses,
        )
        bonuses = worn_bonuses(self.equipment, session)
        atk_roll = player_magic_attack_roll(
            session.stats[STAT_MAGIC][0], bonuses[PARAM_ATTACK_MAGIC])
        defs = self.npc_combat.get(target.type_id)
        def_roll = npc_magic_defence_roll(defs, target)
        return random.random() < hit_chance(atk_roll, def_roll)

    def roll_splash(self, session, target, attack, cast_result):
        return not self.roll_spell_accuracy(session, target, attack,
                                            cast_result)

    def calculate_max_hit(self, session, target, attack, cast_result,
                          base_max_hit,
                          attack_rate=MAGIC_SPELL_ATTACK_RATE):
        if self.max_hit is not None:
            return self.max_hit.get_spell_max_hit(
                session, target, attack.spell.obj, attack.spell.spellbook,
                base_max_hit, attack_rate, self._used_sunfire(cast_result))
        return (0, base_max_hit)

    def roll_max_hit(self, session, target, attack, cast_result,
                     base_max_hit,
                     attack_rate=MAGIC_SPELL_ATTACK_RATE):
        lo, hi = self.calculate_max_hit(session, target, attack,
                                        cast_result, base_max_hit,
                                        attack_rate)
        return random.randint(lo, hi)

    @staticmethod
    def spawn_projectile(session, target, travel_spot,
                         proj=PROJ_MAGIC_SPELL):
        size = target.size
        nx = min(max(session.cur_x, target.cur_x), target.cur_x + size - 1)
        nz = min(max(session.cur_z, target.cur_z), target.cur_z + size - 1)
        dist = max(abs(session.cur_x - nx), abs(session.cur_z - nz))
        client_delay = proj_end_time(proj, dist)
        hit_delay = proj_hit_delay(client_delay)
        if travel_spot is None:
            return client_delay, hit_delay
        projectile = ProjAnim.from_type(
            proj,
            spotanim=travel_spot,
            end_time=client_delay,
            source_index=-(session.player_index + 1),
            target_index=target.index + 1,
            start_coord=(target.level, session.cur_x, session.cur_z),
            end_coord=(target.level, target.cur_x, target.cur_z),
        )
        _broadcast_proj_anim(session, projectile)
        return client_delay, hit_delay

    def queue_magic_hit(self, session, st, target, damage,
                        client_delay, hit_delay=None,
                        *, tick=0, retaliation_delay=None, on_land=None,
                        splash=False, defend_on_impact=False):
        if hit_delay is None:
            hit_delay = 1 + (client_delay // 30)
        if retaliation_delay is None:
            retaliation_delay = hit_delay
        target.retaliate_queue.append(
            (session.player_index, tick + retaliation_delay))
        st.engaged_npcs.add(target.index)
        st.pending_hits.append(PendingHit(
            target_index=target.index, damage=damage, delay=hit_delay,
            hit_type=HitType.MAGIC, source_index=session.player_index,
            target_life=(target, target.spawn_generation), on_land=on_land,
            splash=splash, defend_on_impact=defend_on_impact))
        target.aggressive_player = session.player_index
        target.last_combat = max(target.last_combat, tick)
        if not defend_on_impact:
            defs = self.npc_combat.get(target.type_id)
            _play_npc_anim(st, target, defs.block_anim, ANIM_PRIO_DEFEND, delay=client_delay)
        return hit_delay

    def queue_splash_hit(self, session, st, target,
                         client_delay, hit_delay=None, tick=0):
        return self.queue_magic_hit(
            session, st, target, damage=0,
            client_delay=client_delay, hit_delay=hit_delay,
            retaliation_delay=1, tick=tick)

    @staticmethod
    def play_hit_fx(session, target, client_delay, cast_sound,
                    hit_spot, hit_spot_height, hit_sound):
        if cast_sound is not None:
            _synth_sound(session, cast_sound)
        if hit_spot is not None:
            _send_npc_spotanim(session, target.index, hit_spot,
                               height=hit_spot_height, delay=client_delay)
        if hit_sound is not None:
            _synth_sound(session, hit_sound, delay=client_delay)

    @staticmethod
    def play_splash_fx(session, target, client_delay, cast_sound):
        if cast_sound is not None:
            _synth_sound(session, cast_sound)
        _send_npc_spotanim(session, target.index, SPOT_FAILEDSPELL_IMPACT,
                           height=SPOT_IMPACT_HEIGHT, delay=client_delay)
        _synth_sound(session, SYNTH_SPELLFAIL, delay=client_delay)


class WeaponAttackManager:
    def __init__(self, equipment, npc_combat, spell_attack_manager,
                 accuracy=None, max_hit=None):
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.accuracy = accuracy
        self.max_hit = max_hit
        self.queue_magic_hit = spell_attack_manager.queue_magic_hit

    @staticmethod
    def set_next_attack_delay(st, tick, cycles):
        st.action_delay = tick + cycles

    @staticmethod
    def continue_combat(session):
        return True

    @staticmethod
    def stop_combat(session):
        cancel(session)

    @staticmethod
    def give_combat_xp(session, target, attack, damage):
        capped = min(damage, target.hp)
        add_magic_xp(session, capped)

    def roll_staff_accuracy(self, session, target, attack_style=None,
                            multiplier=1.0, *, final_multiplier=1.0):
        if self.accuracy is not None:
            return self.accuracy.roll_staff_accuracy(
                session, target, attack_style, multiplier, final_multiplier)
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_ATTACK_MAGIC, worn_bonuses,
        )
        bonuses = worn_bonuses(self.equipment, session)
        atk_roll = int(player_magic_attack_roll(
            session.stats[STAT_MAGIC][0],
            bonuses[PARAM_ATTACK_MAGIC]) * multiplier)
        atk_roll = int(atk_roll * final_multiplier)
        defs = self.npc_combat.get(target.type_id)
        def_roll = npc_magic_defence_roll(defs, target)
        return random.random() < hit_chance(atk_roll, def_roll)

    def roll_staff_splash(self, session, target, attack_style=None,
                          multiplier=1.0):
        return not self.roll_staff_accuracy(session, target, attack_style,
                                            multiplier)

    def calculate_staff_max_hit(self, session, target, base_max_hit,
                                multiplier=1.0):
        if self.max_hit is not None:
            return self.max_hit.get_staff_max_hit(
                session, target, base_max_hit, multiplier)
        return int(base_max_hit * multiplier)

    def roll_staff_max_hit(self, session, target, base_max_hit,
                           multiplier=1.0):
        max_hit = self.calculate_staff_max_hit(session, target,
                                               base_max_hit, multiplier)
        return random.randint(1, max(1, max_hit))
