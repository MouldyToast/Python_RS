from functools import partial

from api.player_output.dialogs import Dialogue
from content.bosses.toa import toa_mechanics
from content.bosses.toa.toa_scaling import (
    CHALLENGE_SPAWNS, EncounterStage, PATH_TO_BOSS, ROOM_TO_PATH,
)


OSMUMTEN_NPC_ID = 11689

OSMUMTEN_LOCATIONS = {
    "zebak":    (3928, 5408),
    "kephri":   (3558, 5408),
    "akkha":    (3673, 5407),
    "baba":     (3817, 5408),
    "tomb":     (3680, 5143),
}


NORTH, WEST, EAST = 1, 3, 4
PUZZLE_EXITS = {45131: "het", 45397: "crondis", 45337: "scabaras", 45500: "apmeken"}


class RaidTravel:
    def __init__(self, bus, manager, advance, leave):
        self.manager = manager
        self.advance = advance
        self.leave = leave
        for op in (1, 3):
            bus.subscribe_if_absent(f"npc_op{op}", OSMUMTEN_NPC_ID, self.osmumten)
        for door, puzzle in PUZZLE_EXITS.items():
            for op in (1, 2):
                bus.subscribe_if_absent(f"loc_op{op}", door, partial(
                    self.puzzle_exit, puzzle=puzzle, quick=op == 2))

    def instance_for(self, player):
        instance = self.manager.session_for_player(player)
        if not player.logged_in or not toa_mechanics.is_raid_member(instance, player):
            return None
        denial = toa_mechanics.travel_refusal(instance, player)
        if denial:
            self.manager._mes(player, denial)
            return None
        return instance

    def confirm(self, player, instance, interaction, title, action, options=("Yes.", "No.")):
        region = instance.region
        raid = instance.toa_raid
        room = raid.get_or_create_room(raid.current_room)
        stage = room.stage
        wipes = raid.team_deaths

        def current():
            return (self.instance_for(player) is instance and instance.region is region
                    and instance.toa_raid is raid and raid.room_states.get(raid.current_room) is room
                    and room.stage == stage and raid.team_deaths == wipes)

        def ask(dialogue):
            if (yield dialogue.choice(title, options)) == 1:
                action()

        Dialogue.for_loc(player, interaction, valid=current).start(ask)

    def abandon(self, session, interaction=None, **_):
        instance = self.instance_for(session)
        if instance is None:
            return

        def leave():
            self.manager._mes(session, "You abandon the raid and leave the Tombs of Amascut.")
            self.leave(session)

        self.confirm(session, instance, interaction, "Abandon the raid?", leave,
                     ("Yes, abandon the raid.", "No, I want to stay."))

    def puzzle_exit(self, session, *, puzzle, quick, interaction=None, **_):
        instance = self.instance_for(session)
        if instance is None or instance.toa_raid.current_room != puzzle:
            return
        room = instance.toa_raid.room_states.get(puzzle)
        if room is None or room.stage != EncounterStage.COMPLETED:
            self.manager._mes(session, "You can't proceed until the challenge is complete.")
            return
        proceed = partial(self.advance, instance, PATH_TO_BOSS[ROOM_TO_PATH[puzzle]])
        if quick:
            proceed()
        else:
            self.confirm(session, instance, interaction, "Are you ready to proceed?", proceed)

    def spawn_osmumten(self, instance):
        key = instance.toa_raid.current_room
        x, z = OSMUMTEN_LOCATIONS[key]
        npc = self.manager.npcs.spawn(instance, OSMUMTEN_NPC_ID, x, z)
        if npc is not None:
            npc.movement_locked = True
            if key == "tomb":
                npc.last_direction = NORTH
            else:
                npc.last_direction = EAST if CHALLENGE_SPAWNS[key][0] > x else WEST

    def osmumten(self, session, npc, **_):
        instance = self.instance_for(session)
        if instance is None or npc.dead or self.manager.npcs.instance_id(npc) != instance.id:
            return
        raid = instance.toa_raid
        if raid.current_room == "tomb":
            self.leave(session)
            return
        room = raid.room_states.get(raid.current_room)
        if room and room.room_key in PATH_TO_BOSS.values() and room.stage == EncounterStage.COMPLETED:
            self.advance(instance, "nexus")
