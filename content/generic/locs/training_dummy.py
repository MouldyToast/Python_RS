"""
content/generic/locs/training_dummy.py — the sword training dummy
(loc 1764 `fai_varrock_sword_dummy`, op1 "Attack").

One handler, keyed on the loc TYPE id — every placement of the dummy
on the map (Lumbridge courtyard, Varrock, anywhere) routes here;
coordinates never matter (script_dsl.on_op_loc subscribes on
`loc_op1` with the type id as key, exactly like doors).

Behavior (custom — the authentic loc dummy shows no numbers, just an
Attack-xp trickle until level 8; the number-showing dummy in the real
game is the POH NPC. This is the useful hybrid): each Attack click
plays your real weapon swing (same FX table the PvN swing uses —
anim + sound for the current stance) and reports the max melee hit
computed from LIVE state: current strength level (boosts included),
worn strength bonus, and active prayer percent — the identical
melee_max_hit(...) call the PvN swing makes, so the number IS what
combat would roll against.

Style-aware (post-Merge-2 fix): the handler detects the wielded
style with the REAL mode function (combat_pvn._player_attack_mode)
and reports that style's max hit through the same formula services
the PvN swing uses. Ranged/magic numbers are computed against the
POH combat dummy (npc 2668) as the reference target — the real
game's number-showing dummy, whose cache magic=500 exists precisely
so twisted-bow numbers report at the top of the curve. Melee stays
the direct melee_max_hit call. A staff with no gaugeable base (only
registered powered staves have one) reports an honest message
instead of a wrong melee number.
"""

import logging

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_loc

logger = logging.getLogger("rsprox.content.dummy")

DUMMY_LOC = 1764                 # fai_varrock_sword_dummy


class TrainingDummyScript(PluginScript):

    def startup(self, context, server):
        bus = context.event_bus
        self.equipment = server.combat_system.equipment
        self.server = server
        on_op_loc(bus, 1, DUMMY_LOC, self._attack)
        logger.info("TrainingDummyScript: Attack handler on loc "
                    f"{DUMMY_LOC} (all placements)")

    def _attack(self, session, dispatcher, info, **_):
        from api.combat.combat_formulas.combat_formulas import (
            melee_max_hit)
        from api.combat.combat_formulas.prayer_bonuses import (
            melee_strength_prayer_pct)
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_MELEE_STRENGTH, WEARPOS_RIGHTHAND, worn_bonuses)
        from api.combat.combat_commons import ANIM_PRIO_ATTACK
        from api.player_output.output import (_msg, _play_player_anim,
                                              _synth_sound)
        from api.stats.stats import STAT_STRENGTH

        weapon = session.worn[WEARPOS_RIGHTHAND]
        wid = weapon[0] if weapon is not None else None
        com_mode = session.varps.get_varp(refs.varps.com_mode)

        # Face the dummy at swing time. The dispatcher's click-time
        # faceLoc resolves while the player is still stationary on
        # the CLICK tick and the walk then overrides it with
        # movement angles — re-arming here resolves on this
        # (stationary) tick, same PLAYER_INFO frame as the swing.
        session.player_info_state.set_face_square(
            info.get("x", session.cur_x), info.get("z", session.cur_z))

        st = getattr(session, "combat", None)

        # Style-aware max hit — detect the wielded mode with the REAL
        # mode function (same call handle_attack_click makes), then
        # report that style's number through the same services the
        # PvN swing uses. Reference target for the ranged/magic
        # services: POH combat dummy npc 2668 (the real game's
        # number-showing dummy; cache magic=500 -> t-bow top-curve).
        cs = self.server.combat_system
        mode = "melee"
        if st is not None:
            try:
                from api.combat.combat_scripts.combat_pvn import (
                    _player_attack_mode)
                mode, _rng = _player_attack_mode(
                    self.equipment, cs.autocast_slot_to_child,
                    session, st, getattr(self.server, "weapon_registry", None))
            except Exception:
                logger.exception("dummy: mode detection failed — "
                                 "reporting melee")
                mode = "melee"

            if mode == "magic":
                sequence, sound = self._cast_presentation(session, weapon)
            else:
                if mode == "ranged":
                    style = self.equipment.ranged_fight_style(wid, com_mode)
                    child, attack_type, sound = style.child, "range", style.launch_sound
                else:
                    child = com_mode
                    attack_type = self.equipment.stance_type_style(wid, child)[0]
                    sound = self.equipment.melee_attack_sound(wid, child)
                sequence = self.equipment.weapon_attack_animation(wid, child, attack_type, against_npc=True)
            if sequence is not None:
                _play_player_anim(session, st, sequence, ANIM_PRIO_ATTACK)
            if sound is not None:
                _synth_sound(session, sound)

        max_hit = None
        label = ""
        if mode == "ranged":
            max_hit, label = self._ranged_max(session, com_mode)
        elif mode == "magic":
            max_hit, label = self._magic_max(session)
        if max_hit is None and mode != "melee":
            # ASCII only — MESSAGE_GAME strings encode latin-1.
            _msg(session, "The dummy can't gauge this weapon - "
                          "attack an NPC target to see real damage.")
        if max_hit is None and mode == "melee":
            # Same max-hit math as combat_pvn _swing step 5 (post-P3):
            # current (boosted) strength level, worn strength bonus,
            # active strength-prayer percent.
            atype, style = self.equipment.stance_type_style(wid, com_mode)
            bonuses = worn_bonuses(self.equipment, session)
            max_hit = melee_max_hit(
                session.stats[STAT_STRENGTH][0], style,
                bonuses[PARAM_MELEE_STRENGTH],
                melee_strength_prayer_pct(session))
            label = f"{atype}/{style}"

        if max_hit is not None:
            _msg(session, f"You swing at the dummy. Your max hit is "
                          f"currently {max_hit} ({label}).")

        # Hit feedback — the real game's dummy wobble (LOC_ANIM,
        # seq 6482 varrock_heavybag_defend). Placement pulled from
        # the event, shape/angle from the live loc lookup.
        from engine.game.loc_world import (_lookup_loc,
                                              _send_loc_anim_to)
        lx = info.get("x", session.cur_x)
        lz = info.get("z", session.cur_z)
        lvl = info.get("level", session.cur_level)
        shape, angle = info.get("shape"), info.get("angle")
        if shape is None:
            shape, angle = _lookup_loc(self.server.loc_world,
                                       lx, lz, lvl, DUMMY_LOC)
        if shape is not None:
            _send_loc_anim_to(session, lx, lz, lvl, shape, angle,
                              6482)
        logger.info(f"[{session.username}] dummy swing: max={max_hit} "
                    f"({label or mode})")

    # ------------------------------------------------------------------
    # style-specific max hits (reference target: POH dummy npc 2668)
    # ------------------------------------------------------------------

    REF_DUMMY_NPC = 2668            # poh_combat_dummy_npc (magic=500)

    def _ref_target(self):
        from types import SimpleNamespace
        # max_hp=0 -> the services' _target_hp falls back to the
        # NpcCombatDef hitpoints (1000 from the cache).
        return SimpleNamespace(type_id=self.REF_DUMMY_NPC, hp=0,
                               max_hp=0)

    def _ranged_max(self, session, com_mode):
        """Ranged max via the PvN service (weapon passives incl.
        t-bow curve vs the magic-500 reference dummy); INTERIM bare
        formula when the service isn't attached — the same fallback
        order swing_ranged uses."""
        try:
            from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND

            weapon = session.worn[WEARPOS_RIGHTHAND]
            style = self.equipment.ranged_fight_style(weapon[0] if weapon else None, com_mode)
            rstyle = style.name
            svc = getattr(self.server.combat_system.npc_combat,
                          "_pvn_ranged_max_hit", None)
            if svc is not None:
                return (svc.get_max_hit(session, self._ref_target(),
                                        style.attack_type, rstyle),
                        f"ranged/{rstyle}")
            from api.combat.combat_formulas.combat_formulas import (
                player_ranged_max_hit)
            from api.combat.combat_formulas.prayer_bonuses import (
                ranged_strength_prayer_pct)
            from api.combat.combat_weapon.combat_equipment import (
                PARAM_RANGED_STRENGTH, worn_bonuses)
            from api.stats.stats import STAT_RANGED
            bonuses = worn_bonuses(self.equipment, session)
            return (player_ranged_max_hit(
                        session.stats[STAT_RANGED][0], rstyle,
                        bonuses[PARAM_RANGED_STRENGTH],
                        ranged_strength_prayer_pct(session)),
                    f"ranged/{rstyle}")
        except Exception:
            logger.exception("dummy: ranged max computation failed")
            return None, ""

    def _cast_presentation(self, session, weapon):
        """Preview the registered cast without executing it or consuming charges."""
        from api.combat.combat_commons import VARBIT_AUTOCAST_SPELL
        from api.combat.combat_scripts.spells_fx_data import SPELLBOOK_INTERFACE

        child = session.combat.cast_spell
        registry = getattr(self.server, "weapon_registry", None)
        caster = registry.get_magic(weapon) if registry and child is None else None
        if caster is None:
            if child is None:
                slot = session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)
                child = self.server.combat_system.autocast_slot_to_child.get(slot)
            spells = getattr(self.server, "magic_spell_registry", None)
            attacks = getattr(self.server, "spell_attack_registry", None)
            if spells and attacks and child is not None:
                spell = spells.get_by_component((SPELLBOOK_INTERFACE << 16) | child)
                caster = attacks.get(spell.obj) if spell else None
        if caster is None or not hasattr(caster, "cast_presentation"):
            return None, None
        return caster.cast_presentation(session, weapon)

    def _magic_max(self, session):
        """Magic max: autocast spell -> spell service on the spell's
        registry base; Tumeken's shadow staff -> staff service on its
        level base. Other staves have no gaugeable base (their damage
        lives in per-staff registered impls) -> None."""
        try:
            from api.combat.combat_commons import (
                VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL)
            from api.combat.combat_scripts.spells_fx_data import (
                SPELLBOOK_INTERFACE)
            from api.combat.combat_scripts.combat_attack_resolver import (
                spellbook)
            from api.combat.combat_weapon.combat_equipment import (
                WEARPOS_RIGHTHAND)
            from api.stats.stats import STAT_MAGIC
            server = self.server
            cs = server.combat_system
            svc = getattr(server, "pvn_magic_max_hit", None)
            if svc is None:
                return None, ""
            # Autocast spell selected -> spell-path number.
            slot = session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)
            if slot > 0 and session.varps.get_varbit(VARBIT_AUTOCAST_SET):
                child = cs.autocast_slot_to_child.get(slot)
                registry = getattr(server, "magic_spell_registry", None)
                spell = (registry.get_by_component(
                            (SPELLBOOK_INTERFACE << 16) | child)
                         if registry is not None and child is not None
                         else None)
                if spell is not None:
                    lo, hi = svc.get_spell_max_hit(
                        session, self._ref_target(), spell.obj,
                        spellbook(session), spell.max_hit,
                        5, False)
                    return hi, "magic/spell"
            # Powered staff: Tumeken's shadow has a known level base.
            # equipment_checks predicates take the worn-slot TUPLE
            # (their _obj_id does item[0]) — pass `weapon`, not the id.
            weapon = session.worn[WEARPOS_RIGHTHAND]
            from api.player.worn.equipment_checks import (
                is_tumekens_shadow)
            if weapon is not None and is_tumekens_shadow(weapon):
                from content.items.tumekens_shadow import base_max_hit
                base = base_max_hit(session.stats[STAT_MAGIC][0])
                return (svc.get_staff_max_hit(
                            session, self._ref_target(), base, 1.0),
                        "magic/staff")
            return None, ""
        except Exception:
            logger.exception("dummy: magic max computation failed")
            return None, ""
