"""
content/combat_plugin.py — combat + equipment click registrations.

Phase 3 of the event-bus migration (see event_bus_handoff_v1.md).
Migrates every handler registration out of
combat.py CombatSystem._install_handlers() (now _install_data(),
which keeps only the data builds — COMPONENT_EVENTS, EquipCtx,
autocast slot map):

  BUTTON_HANDLERS[inv_comp] = inv_click     → on_if_button_id (inventory:items)
  BUTTON_HANDLERS[worn comp] = worn_click   → on_if_button_id loop (wornitems slots)
  register_generic("npc", "attack", ...)    → on_op_npc_generic, ops 1-5
  register_npct(cast_npc)                   → on_op_npc_t_id per elemental spell

OpenRune ground truth (each registration mirrors one of these):
  api/inv-plugin/.../HeldOpScript.kt
      onIfOverlayButton("component.inventory:items") { opHeldButton(it) }
  api/inv-plugin/.../WornOpScript.kt
      for ((wearpos, component) in mappedComponents)
          onIfOverlayButton(component) { opWornButton(it, wearpos.slot) }
  api/combat/combat-scripts/.../PvNCombatScript.kt
      onDefaultOpNpc2 { attemptCombatOp(it.npc) }
      for (spell in spells.combatSpells())
          onApNpcT(spell.component) { attemptCombatSpell(it.npc, spell) }

Attack-op coverage note: OpenRune registers the player attack on op2
only (onDefaultOpNpc2), but rev-239 dump.npc carries Attack on other
ops too — op1: 13 NPCs, op2: 3,974, op3: 1, op5: 2 (counted with
`grep -c "^opN=Attack" dump.npc`). The legacy GENERIC_HANDLERS lookup
was op-agnostic (`("npc", op_text.lower())` with no op in the key), so
we register the same handler on ops 1-5 to preserve behavior exactly.

OPNPCT note: the legacy register_npct() installed ONE global handler
for every targeted component and handle_cast_click rejected unknown
children itself. Following OpenRune's per-spell onApNpcT keying, we now
register one "npc_t" entry per ELEMENTAL_SPELLS child (interface 218,
magic_spellbook). Non-elemental spellbook components no longer reach
handle_cast_click — the dispatcher logs those as unhandled OPNPCT
(see combat_plugin_patch_v1.md edit to interaction_dispatcher.py).

Handler kwargs convention (established in Session "event bus"):
  if_button        → session=, op=, sub=
  npc_op{N}_text   → session=, npc=, info=
  npc_t            → session=, npc=, info=
All handlers absorb extras with **_ for forward compatibility.
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_op_npc_generic, on_op_npc_t_id

logger = logging.getLogger("rsprox.combat")


class CombatPlugin(PluginScript):
    def startup(self, bus, server):
        # Imports live inside startup so a broken combat module can't
        # block discovery of the other content plugins (load_plugins
        # logs and continues on a failed startup).
        from api.inv_plugin.combat_equipment_ops import (
            handle_inventory_click, handle_worn_click)
        from api.combat.combat_scripts.combat_pvn import (
            handle_attack_click, handle_cast_click)

        combat = server.combat_system      # built before load_plugins
        equip_ctx = combat.equip_ctx       # namedtuple built in _install_data
        npc_combat = combat.npc_combat

        # ── logout cleanup (session_logout) ────────────────────────
        # Was a hardcoded call (+ npc_world constructor param) in
        # PlayerLogoutProcess; the combat domain now hooks the
        # lifecycle event from its own plugin. Fires after the save,
        # before slot cleanup — session.combat/player_index intact,
        # same contract as the old call site.
        def combat_logout(session, players, **_):
            from api.combat.combat_scripts.combat_nvp import (
                disengage_on_logout)
            npc_world = getattr(server, "npc_world", None)
            if npc_world is not None:
                disengage_on_logout(npc_world, session)

        bus.subscribe_unbound("session_logout", combat_logout)

        # ── inventory:items (149:0) click ──────────────────────────
        # OpenRune HeldOpScript.kt: onIfOverlayButton("component.inventory:items")
        # Replaces: BUTTON_HANDLERS[inv_comp] = inv_click (direct assign)
        # `op` is the SHIFTED client button op (rsmod HeldOpScript
        # toHeldOp mapping {2→iop1, 3→iop2, 4→iop3, 6→iop4, 7→iop5});
        # handle_inventory_click owns that translation.
        inv_if, inv_child = combat.inv_comp

        def inv_click(session, op, sub=-1, _ctx=equip_ctx, **_):
            handle_inventory_click(_ctx, session, op, sub)

        on_if_button_id(bus, inv_if, inv_child, inv_click)

        # ── wornitems slots (387:x) — op1 Remove, op10 Examine ─────
        # OpenRune WornOpScript.kt: one onIfOverlayButton per wearpos
        # from enum equipment_tab_to_slots_map (our enum 2775, already
        # resolved into combat.worn_slot_comps).
        # Replaces: BUTTON_HANDLERS[comp] = worn_click loop
        for wearpos, (w_if, w_child) in combat.worn_slot_comps.items():
            def worn_click(session, op, sub=-1, _wp=wearpos,
                           _ctx=equip_ctx, **_):
                handle_worn_click(_ctx, session, _wp, op)
            on_if_button_id(bus, w_if, w_child, worn_click)

        # ── OPNPC "Attack" ──────────────────────────────────────────
        # OpenRune PvNCombatScript.kt: onDefaultOpNpc2 (op2 only);
        # ops 1-5 here per the op-coverage note in the module docstring.
        # Replaces: register_generic("npc", "attack", attack_npc)
        #
        # handle_attack_click now absorbs attack_loop: it fires each
        # tick via the interaction processor and needs the equipment
        # context for mode detection and swing dispatch.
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
            f"combat plugin: inv={combat.inv_comp}, "
            f"{len(combat.worn_slot_comps)} worn slots, attack ops 1-5, "
            f"{len(combat_spells)} OPNPCT spell components")
