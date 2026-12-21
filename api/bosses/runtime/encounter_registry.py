__all__ = ["EncounterRegistry", "RegisteredSpec", "encounter_registry"]

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping

from api.bosses.spec.boss_spec import BossSpec


@dataclass(frozen=True)
class RegisteredSpec:
    """One registered behavior spec: the frozen BossSpec plus its
    resolution table (RSCM name string -> resolved id / PROJ_* tuple,
    built ONCE at registration by boss_combat.register - never in the
    swing loop) and the source module for error messages."""

    npc_type_id: int
    spec: BossSpec
    resolved: Mapping[str, Any] = field(default_factory=dict)
    source: str = "?"


class EncounterRegistry:
    def __init__(self):
        self._specs: Dict[int, RegisteredSpec] = {}
        self._encounters: Dict[int, Any] = {}   # npc.index -> BossEncounter

    # -- registration (startup) ------------------------------------------

    def register(self, npc_type_id, spec, resolved, source):
        """Kotlin: register(npcTypeId, spec). Raises ValueError on a
        duplicate npc_type_id (deterministic routing - collected into the
        loader's startup-error list)."""
        prior = self._specs.get(npc_type_id)
        if prior is not None:
            raise ValueError(
                f"npc_type_id {npc_type_id} already registered by "
                f"{prior.source} - duplicate registration from {source}")
        self._specs[npc_type_id] = RegisteredSpec(
            npc_type_id=npc_type_id, spec=spec, resolved=dict(resolved),
            source=source)

    def lookup(self, npc_type_id):
        """The registry-first check in _npc_swing: RegisteredSpec or None."""
        return self._specs.get(npc_type_id)

    # -- live encounters ---------------------------------------------------

    def of(self, npc, entry):
        from api.bosses.runtime.boss_encounter import BossEncounter
        enc = self._encounters.get(npc.index)
        if enc is None or enc.npc is not npc:
            enc = BossEncounter(npc, entry.spec)
            self._encounters[npc.index] = enc
        return enc

    def active_npcs(self):
        return (encounter.npc for encounter in self._encounters.values())

    def current(self, npc):
        encounter = self._encounters.get(npc.index)
        if encounter is not None and encounter.npc is npc:
            return encounter
        return None

    def end(self, npc):
        """Close the current life and release any instance-owned effects."""
        encounter = self.current(npc)
        if encounter is None:
            return
        if encounter.instance_run is not None:
            encounter.instance_run.close()
        else:
            self.remove_current(encounter)

    def remove_current(self, encounter):
        """Remove the encounter only while it owns its NPC slot."""
        index = encounter.npc.index
        if self._encounters.get(index) is encounter:
            self._encounters.pop(index)

    # -- introspection / tests --------------------------------------------

    def spec_count(self):
        return len(self._specs)

    def registered_ids(self):
        return sorted(self._specs)

    def clear(self):
        """Test harness reset - never called by the server."""
        self._specs.clear()
        self._encounters.clear()


# Module singleton (Kotlin @Singleton, PluginScript no-DI convention).
encounter_registry = EncounterRegistry()



