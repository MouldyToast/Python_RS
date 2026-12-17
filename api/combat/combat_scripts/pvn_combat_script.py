import logging

from api.script.script_dsl import on_op_npc_generic, on_op_npc_t_id
from engine.events.event_bus import PluginScript

logger = logging.getLogger("rsprox.combat")


class PvNCombatScript(PluginScript):
    def startup(self, bus, server):
        from api.combat.combat_scripts.combat_nvp import disengage_on_logout
        from api.combat.combat_scripts.combat_pvn import (
            handle_attack_click, handle_cast_click)

        combat = server.combat_system
        npc_combat = combat.npc_combat

        def combat_logout(session, **_):
            world = server.npc_world
            disengage_on_logout(world, session)
            state = getattr(session, "combat", None)
            if state and state.deaths:
                for npc, ticks in state.deaths:
                    if world.get(npc.index) is npc:
                        combat.offline_combat.deaths.append([npc, ticks])
                state.deaths.clear()

        bus.subscribe_unbound("session_logout", combat_logout)

        _equip = combat.equipment
        _ac_map = combat.autocast_slot_to_child
        _seq = combat.seq_durations

        def attack_npc(session, npc, info, _nc=npc_combat,
                       _server=server, _eq=_equip, _ac=_ac_map,
                       _sd=_seq, interaction=None, tick=None, **_):
            t = tick if tick is not None else _server.tick
            handle_attack_click(_nc, _eq, _ac, _sd, _server,
                                session, info, tick=t,
                                interaction=interaction)

        for op in (1, 2, 3, 4, 5):
            on_op_npc_generic(bus, op, "attack", attack_npc)

        # ── OPNPCT — combat spell components on NPCs ────────────────
        # OpenRune PvNCombatScript.kt:
        #   for (spell in spells.combatSpells())
        #       onApNpcT(spell.component) { attemptCombatSpell(it.npc, spell) }
        #
        # Iterates every MagicSpellType.Combat spell from the cache
        # registry (all four books: standard, ancient, lunar, arceuus).
        # The MagicSpell is captured in each closure and passed to
        # handle_cast_click — no component-to-spell re-lookup needed.
        # Spells with no SpellAttack implementation yet (debuffs,
        # mark of darkness, etc.) will reach attack_magic_spell's
        # "unregistered" fallback gracefully at combat time.
        registry = server.magic_spell_registry
        combat_spells = registry.combat_spells()
        for spell in combat_spells:
            def cast_npc(session, npc, info, _nc=npc_combat,
                         _server=server, _spell=spell, **_):
                handle_cast_click(_nc, session, info, tick=_server.tick,
                                  bus=_server.bus, spell=_spell)
            on_op_npc_t_id(bus, spell.component, cast_npc)

        logger.info(
            f"combat plugin: attack ops 1-5, "
            f"{len(combat_spells)} OPNPCT spell components")
