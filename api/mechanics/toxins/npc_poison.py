"""The NPC part of TSPS CombatPoisonEffect, processed before NPC swings."""

from dataclasses import dataclass
import random

from api.combat.combat_commons import CombatState
from api.combat.death.npc_death import process_deaths
from api.combat.hit.npc_hit_processor import land_hit
from api.npc.status_immunities import npc_toxin_immunities

TICK_INTERVAL = 30
VENOM_START_DAMAGE = 6
VENOM_MAX_DAMAGE = 20
NPC_GREEN_HITMARK = 66  # TSPS PlayerSession.hitsplatType, green without a hit source


@dataclass
class NpcToxin:
    npc: object
    generation: int
    owner: str
    venom: bool
    severity: int
    next_tick: int


class NpcToxins:
    def __init__(self):
        self._active = {}
        self._deaths = {}

    def try_blowpipe_venom(self, npc, session, tick):
        """TSPS ToxicBlowpipe.handleAfterHitEffects uses an inclusive 0..3 roll."""
        if random.randrange(4) != 0:
            return False
        return self.apply(npc, session, tick, VENOM_START_DAMAGE, venom=True)

    def apply(self, npc, session, tick, severity, *, venom=False):
        """Apply poison severity or venom damage using the target's immunity."""
        current = self._active.get(npc.slot_id)
        if current and (current.npc is not npc or current.generation != npc.spawn_generation):
            current = None
        if npc.dead or (current and current.venom):
            return False
        poison_immune, venom_immune = npc_toxin_immunities()
        if venom and npc.type_id in venom_immune:
            venom = False
            severity *= 5
        if not venom and npc.type_id in poison_immune:
            return False
        if current:
            if venom or severity > current.severity:
                current.venom = venom
                current.severity = severity
                current.owner = session.username.lower()
        else:
            self._active[npc.slot_id] = NpcToxin(npc, npc.spawn_generation, session.username.lower(),
                                             venom, severity, tick + TICK_INTERVAL)
        return True

    def process(self, server, npc_combat, seq_durations, sessions, tick):
        if not self._active and not self._deaths:
            return
        online = {session.username.lower(): session for session in sessions if session.logged_in}
        for owner, state in list(self._deaths.items()):
            process_deaths(server, npc_combat, online.get(owner), state)
            if not state.deaths:
                del self._deaths[owner]

        for index, status in list(self._active.items()):
            npc = status.npc
            if (server.npc_world.get(index) is not npc or npc.dead
                    or npc.spawn_generation != status.generation or npc.hp <= 0):
                del self._active[index]
                continue
            if tick < status.next_tick:
                continue

            damage = status.severity if status.venom else (status.severity + 4) // 5
            status.severity = (min(VENOM_MAX_DAMAGE, status.severity + 2)
                               if status.venom else status.severity - 1)
            status.next_tick = tick + TICK_INTERVAL
            session = online.get(status.owner)
            state = session.combat if session is not None else CombatState()
            land_hit(npc_combat, seq_durations, session, state, npc, damage,
                     encounters=getattr(server, "encounter_registry", None), toxin_hitmark=NPC_GREEN_HITMARK)
            if npc.dead:
                deaths = self._deaths.setdefault(status.owner, CombatState()).deaths
                deaths.append(state.deaths.pop())
            if npc.dead or status.severity <= 0:
                del self._active[index]
