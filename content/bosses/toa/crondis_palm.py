from functools import partial

from engine.game.npc_display import clear_combat_display, show_headbar, show_hitmark

from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_npc, on_op_npc_u_specific
from content.bosses.toa import crondis_container as container
from content.bosses.toa.toa_scaling import EncounterStage


STAGES = (11700, 11701, 11702, 11703, 11704)
SPAWN = (3934, 5278)
WATER_SOUND = 6534
WATERED = 11
DRAINED = 15
GROW_SOUND = 6516
SHRINK_SOUND = 6529
HEADBAR = 11
HEADBAR_SEGMENTS = 120
HEADBAR_INTERVAL = 2


def register(bus, instance_for, complete):
    pour = partial(_pour, instance_for, complete)
    for npc_id in STAGES[:-1]:
        on_op_npc(bus, 1, npc_id, pour)
        on_op_npc_u_specific(bus, npc_id, container.CONTAINER, pour)


def _pour(instance_for, complete, session, npc, info, **_):
    instance = instance_for(session)
    if instance is None or instance.toa_raid.current_room != "crondis":
        return
    state = instance.toa_raid.game_state.get("crondis")
    if state is None or npc is not state["palm"].npc:
        return
    palm = state["palm"]
    if palm.room.stage != EncounterStage.STARTED:
        return
    slot = info["sub"] if "obj" in info else container.held_slot(session)
    amount = container.water(session, slot)
    if not amount:
        mes(session, "You have nothing to water the palm with.")
        return
    if not palm.absorb(npc, amount):
        return
    container.set_water(session, slot, 0)
    session.player_info_state.set_sequence(container.PICKUP)
    _synth_sound(session, WATER_SOUND)
    if palm.water == palm.goal:
        complete(instance, state)
    else:
        mes(session, f"The palm absorbs the water. ({palm.water}/{palm.goal})")


class CrondisPalm:
    def __init__(self, instance, npcs, world, players_in):
        self.players_in = players_in
        self.instance = instance
        self.room = instance.toa_raid.room_states["crondis"]
        self.npcs = npcs
        self.world = world
        self.life_id = None
        self.water = 0

    @property
    def npc(self):
        return self.npcs.find(self.instance.id, self.life_id)

    @property
    def goal(self):
        return 175 + 125 * (max(1, self.room.team_size) - 1)

    def ensure(self, mark_collision):
        if self.npc is not None:
            return True
        npc = self.npcs.spawn(self.instance, STAGES[0], *SPAWN)
        if npc is None:
            return False
        npc.movement_locked = True
        self.life_id = npc.life_id
        mark_collision(npc)
        return True

    def reset(self):
        self.water = 0
        npc = self.npc
        if npc is not None:
            clear_combat_display(npc)
            if npc.type_id != STAGES[0]:
                self.world.change_type(npc, STAGES[0])

    def absorb(self, npc, amount):
        if npc is None or npc is not self.npc or self.room.stage != EncounterStage.STARTED:
            return False
        absorbed = min(amount, self.goal - self.water)
        if absorbed <= 0:
            return False
        self.water += absorbed
        self._show_change(npc, WATERED, amount, GROW_SOUND)
        return True

    def drain(self, amount):
        npc = self.npc
        if npc is None or self.room.stage != EncounterStage.STARTED:
            return
        drained = min(amount, self.water)
        if drained <= 0:
            return
        self.water -= drained
        self._show_change(npc, DRAINED, drained, SHRINK_SOUND)

    @property
    def fill(self):
        return 1 + self.water * (HEADBAR_SEGMENTS - 1) // self.goal if self.water else 0

    def tick(self, elapsed):
        if elapsed % HEADBAR_INTERVAL == 0:
            npc = self.npc
            if npc is not None:
                show_headbar(npc, HEADBAR, self.fill)

    def _show_change(self, npc, mark, amount, sound):
        fill = self.fill
        show_hitmark(npc, mark, amount)
        show_headbar(npc, HEADBAR, fill)
        stage = fill * (len(STAGES) - 1) // HEADBAR_SEGMENTS
        if npc.type_id != STAGES[stage]:
            for player in self.players_in(self.instance):
                _synth_sound(player, sound)
            self.world.change_type(npc, STAGES[stage])
