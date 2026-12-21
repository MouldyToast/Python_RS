from dataclasses import dataclass
import random

from api.combat.hit.npc_hit_processor import land_hit
from api.mechanics.toxins.player_poison import TICK_INTERVAL, damage_for_severity
from api.npc.status_immunities import npc_toxin_immunities

VENOM_START_DAMAGE = 6
VENOM_MAX_DAMAGE = 20
NPC_GREEN_HITMARK = 66


@dataclass
class NpcToxin:
    npc: object
    generation: int
    owner: object
    venom: bool
    severity: int
    next_tick: int


class NpcToxins:
    def __init__(self):
        self._active = {}

    def try_blowpipe_venom(self, npc, session, tick):
        if random.randrange(4) != 0:
            return False
        return self.apply(npc, session, tick, VENOM_START_DAMAGE, venom=True)

    def apply(self, npc, session, tick, severity, *, venom=False):
        if npc.dead or severity <= 0:
            return False
        poison_immune, venom_immune = npc_toxin_immunities()
        if venom and npc.type_id in venom_immune:
            venom = False
            severity *= 5
        if not venom and npc.type_id in poison_immune:
            return False
        current = self._active.get(npc.index)
        next_tick = tick + TICK_INTERVAL
        if current and current.npc is npc and current.generation == npc.spawn_generation:
            if current.venom or (not venom and severity <= current.severity):
                return False
            next_tick = current.next_tick
        self._active[npc.index] = NpcToxin(npc, npc.spawn_generation, session.combat.identity,
                                           venom, severity, next_tick)
        return True

    def pending_npcs(self):
        return ((effect.npc, effect.generation) for effect in self._active.values())

    def process(self, server, npc_combat, seq_durations, sessions, tick):
        if not self._active:
            return
        online = {session.combat.identity: session for session in sessions if session.logged_in}

        for index, status in list(self._active.items()):
            npc = status.npc
            if (server.npc_world.get(index) is not npc or npc.dead
                    or npc.spawn_generation != status.generation or npc.hp <= 0):
                del self._active[index]
                continue
            if tick < status.next_tick:
                continue

            damage = status.severity if status.venom else damage_for_severity(status.severity)
            status.severity = (min(VENOM_MAX_DAMAGE, status.severity + 2)
                               if status.venom else status.severity - 1)
            status.next_tick = tick + TICK_INTERVAL
            session = online.get(status.owner)
            state = session.combat if session is not None else None
            land_hit(npc_combat, seq_durations, session, state, npc, damage,
                     toxin_hitmark=NPC_GREEN_HITMARK)
            if npc.dead or status.severity <= 0:
                del self._active[index]
