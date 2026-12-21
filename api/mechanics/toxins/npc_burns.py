"""NPC burn stacks from TSPS Burns.plugin.js."""

from dataclasses import dataclass, field

from api.combat.hit.npc_hit_processor import land_hit
from api.instances.instance_manager import get_instance_manager

INTERVAL = 4
MAX_STACKS = 5
BURN_HITMARK = 74
STRONG_IMMUNE = frozenset({
    "tzkal-zuk", "slug prince", "gemstone crab", "mad angel",
    "eclipse moon", "blue moon", "blood moon",
})


@dataclass
class Burn:
    npc: object
    generation: int
    next_tick: int
    stacks: list[tuple[object, int]] = field(default_factory=list)


class NpcBurns:
    def __init__(self):
        self._active = {}

    def apply(self, attacker, npc, tick, *, damage=10, severity="normal"):
        if npc.dead or npc.hp <= 0:
            return False
        if severity != "incendiary":
            name = npc.name.lower()
            if name in STRONG_IMMUNE or (severity == "normal" and
                                         (name == "cerberus" or npc.type_id == 8620)):
                return False
        burn = self._active.get(npc.index)
        if burn is not None and burn.npc is npc and burn.generation == npc.spawn_generation:
            burn.stacks = [(owner, expiry) for owner, expiry in burn.stacks if expiry >= tick]
        if burn is None or burn.npc is not npc or burn.generation != npc.spawn_generation or not burn.stacks:
            burn = self._active[npc.index] = Burn(npc, npc.spawn_generation, tick + INTERVAL)
        if len(burn.stacks) >= MAX_STACKS:
            return False
        burn.stacks.append((attacker.combat.identity, tick + max(1, damage) * INTERVAL))
        return True

    def consume(self, npc):
        burn = self._active.get(npc.index)
        if burn is None or burn.npc is not npc or burn.generation != npc.spawn_generation:
            return 0
        del self._active[npc.index]
        return sum(max(0, (expiry - burn.next_tick) // INTERVAL + 1)
                   for _, expiry in burn.stacks)

    def pending_npcs(self):
        return ((effect.npc, effect.generation) for effect in self._active.values())

    def process(self, server, npc_combat, seq_durations, sessions, tick):
        if not self._active:
            return
        online = {session.combat.identity: session for session in sessions if session.logged_in}

        for index, burn in list(self._active.items()):
            npc = burn.npc
            if (server.npc_world.get(index) is not npc or npc.dead or npc.hp <= 0
                    or npc.spawn_generation != burn.generation):
                del self._active[index]
                continue
            if tick < burn.next_tick:
                continue
            live = [(owner, expiry) for owner, expiry in burn.stacks if expiry >= tick]
            if live:
                owner = live[0][0]
                session = online.get(owner)
                state = session.combat if session is not None else None
                applied = land_hit(npc_combat, seq_durations, session, state, npc, len(live),
                                   toxin_hitmark=BURN_HITMARK)
                instance = get_instance_manager()
                if instance is not None:
                    for credited, _ in live[:applied]:
                        if credited in online:
                            instance.record_damage(npc, online[credited], 1)
            burn.next_tick = tick + INTERVAL
            burn.stacks = [(owner, expiry) for owner, expiry in live if expiry > tick]
            if npc.dead or not burn.stacks:
                del self._active[index]
