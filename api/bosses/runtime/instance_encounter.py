"""Drive a BossSpec's phase abilities on the instance tick queue."""

import logging
from functools import partial

from api.bosses.runtime.effect_interpreter import EffectInterpreter
from engine.world import current_world
from api.combat.encounter_targeting import can_target_player

logger = logging.getLogger("rsprox.bosses")


def start_instance_encounter(manager, server, instance, player, npc, phases,
                             *, script, on_close):
    """Bind a spec to an instance owner and start its ordered phase entries."""
    registry = current_world().encounters
    entry = registry.lookup(npc.type_id)
    if entry is None or not entry.spec.instance_driven:
        raise ValueError(f"NPC {npc.type_id} has no instance-driven boss spec")
    encounter = registry.of(npc, entry)
    if encounter.instance_run is not None:
        return encounter.instance_run

    run = InstanceEncounter(manager, server, instance, player, encounter, entry,
                            script, on_close)
    encounter.instance_run = run
    run.start(phases)
    return run


class InstanceEncounter:
    def __init__(self, manager, server, instance, player, encounter, entry,
                 script, on_close):
        self.registry = current_world().encounters
        self.manager = manager
        self.server = server
        self.instance = instance
        self.region = instance.region
        self.player = player
        self.encounter = encounter
        self.entry = entry
        self.script = script
        self._initial_lock = encounter.npc.movement_locked
        self._on_close = on_close
        self._closed = False
        self._timeline = None
        self._interpreter = None

    def start(self, phases):
        self._timeline = self._run_phases(iter(phases))
        self._run_if_active(self._resume)

    def _active(self):
        npc, player = self.encounter.npc, self.player
        return (
            self.instance.region is self.region
            and self.manager.session_for_player(player) is self.instance
            and self.manager.npcs.is_live(self.instance, npc)
            and self.registry.current(npc) is self.encounter
            and can_target_player(player) and npc.hp > 0
            and player.cur_level == npc.level
            and self.region.contains(player.cur_x, player.cur_z)
        )

    def schedule(self, ticks, callback):
        """Queue work scoped to this encounter, across any phase changes."""
        self.manager.schedule(ticks, partial(self._run_if_active, callback))

    def _run_if_active(self, callback):
        if self._closed:
            return
        if not self._active():
            self.close()
            return
        try:
            callback()
        except Exception:
            self.close()
            raise

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._timeline = self._interpreter = None
        # The registry may already contain a different encounter in this slot.
        npc = self.encounter.npc
        if self.registry.current(npc) is self.encounter:
            npc.movement_locked = self._initial_lock
            self.registry.remove_current(self.encounter)
        try:
            self._on_close()
        except Exception:
            logger.exception("Encounter cleanup failed for NPC %s in slot %s, instance %s",
                             npc.type_id, npc.index, self.instance.id)

    def _resume(self):
        engine = self._interpreter
        if engine is not None:
            engine.tick = self.manager._tick()
            engine.defs = self.server.combat_system.npc_combat.get(engine.npc.type_id)
        ticks = next(self._timeline, None)
        if ticks is None:
            self.close()
        elif not self._closed:
            self.schedule(ticks, self._resume)

    def _run_phases(self, phases):
        combat = self.server.combat_system
        npc = self.encounter.npc
        for name in phases:
            phase = self.entry.spec.phases[name]
            tick = self.manager._tick()
            self.encounter.transition_to(name, tick)
            npc.movement_locked = phase.lock_movement
            self._interpreter = EffectInterpreter(
                combat.equipment, self.player, self.player.combat, npc,
                combat.npc_combat.get(npc.type_id), self.entry, self.encounter, tick,
            )
            yield from self._interpreter.run_timed(self.entry.spec.abilities[phase.entry])
