import logging

from api.script.script_dsl import on_op_npc_generic, on_op_npc_t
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
            disengage_on_logout(server.npc_world, session)

        bus.subscribe_unbound("session_logout", combat_logout)

        def attack_npc(session, npc, info, interaction=None, tick=None, **_):
            handle_attack_click(
                npc_combat, combat.equipment, combat.autocast_slot_to_child, combat.seq_durations,
                server, session, info, tick=server.tick if tick is None else tick, interaction=interaction,
            )

        for op in range(1, 6):
            on_op_npc_generic(bus, op, "attack", attack_npc)

        combat_spells = server.magic_spell_registry.combat_spells()
        for spell in combat_spells:
            def cast_npc(session, npc, info, spell=spell):
                if bus.contains("if_button", spell.component):
                    return
                handle_cast_click(npc_combat, session, npc, spell, server.magic_rune_manager,
                                  server.npc_world, bus, server.tick)

            on_op_npc_t(bus, spell.component, cast_npc)

        logger.info("Registered %d NPC combat spell components", len(combat_spells))
