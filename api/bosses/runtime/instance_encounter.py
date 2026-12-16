"""Drive a BossSpec's phase abilities on the instance tick queue."""

from functools import partial

from api.bosses.runtime.effect_interpreter import EffectInterpreter


def start_instance_encounter(manager, encounter_registry, equipment, instance, player, npc, phases,
                             *, script, on_close):
    """Bind a spec to an instance owner and start its ordered phase entries."""
    entry = encounter_registry.lookup(npc.type_id)
    if entry is None or not entry.spec.instance_driven:
        raise ValueError(f"NPC {npc.type_id} has no instance-driven boss spec")
    encounter = encounter_registry.of(npc, entry)
    if encounter.instance_run is not None:
        return encounter.instance_run

    run = InstanceEncounter(manager, encounter_registry, equipment, instance, player, encounter, entry,
                            script, on_close)
    encounter.instance_run = run
    run.start(phases)
    return run


class InstanceEncounter:
    def __init__(self, manager, encounter_registry, equipment, instance, player, encounter, entry,
                 script, on_close):
        self.manager = manager
        self.encounter_registry = encounter_registry
        self.equipment = equipment
        self.instance = instance
        self.region = instance.region
        self.player = player
        self.encounter = encounter
        self.entry = entry
        self.script = script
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
            self.manager.session_for_id(self.instance.id) is self.instance
            and self.instance.region is self.region
            and self.manager.session_for_player(player) is self.instance
            and self.manager.instance_for_npc(npc) == self.instance.id
            and self.manager.npc_world.get(npc.slot_id) is npc
            and self.encounter_registry.current(npc) is self.encounter
            and player.hp > 0 and npc.hp > 0 and not npc.dead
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
        self.encounter_registry.remove_current(self.encounter)
        self._on_close()

    def _resume(self):
        engine = self._interpreter
        if engine is not None:
            engine.tick = self.manager._tick()
            engine.defs = self.manager.npc_combat.get(engine.npc.type_id)
        ticks = next(self._timeline, None)
        if ticks is None:
            self.close()
        elif not self._closed:
            self.schedule(ticks, self._resume)

    def _run_phases(self, phases):
        npc = self.encounter.npc
        for name in phases:
            phase = self.entry.spec.phases[name]
            tick = self.manager._tick()
            self.encounter.transition_to(name, tick)
            npc.movement_locked = phase.lock_movement
            self._interpreter = EffectInterpreter(
                self.equipment, self.player, self.player.combat, npc,
                self.manager.npc_combat.get(npc.type_id), self.entry, self.encounter, tick,
            )
            yield from self._interpreter.run_timed(self.entry.spec.abilities[phase.entry])
