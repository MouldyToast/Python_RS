from functools import partial
from random import randint

from api.config import refs
from api.player_output.ui_api import OVERLAY_ATMOSPHERE, if_close_overlay, if_open_overlay, run_client_script
from engine.game.player_queue import queue_action

from api.player_output.dialogs import Dialogue
from content.bosses.toa import nexus, toa_mechanics, toa_party, wardens
from content.bosses.toa.toa_scaling import (
    CHALLENGE_SPAWNS, EncounterStage, PATH_NAMES, PATH_TO_BOSS, PUZZLE_ROOMS, ROOM_TO_PATH,
)
from engine.game.movement import force_walk, run_movement


OSMUMTEN_NPC_ID = 11689

OSMUMTEN_LOCATIONS = {
    "zebak":    (3928, 5408),
    "kephri":   (3558, 5408),
    "akkha":    (3673, 5407),
    "baba":     (3817, 5408),
    "tomb":     (3680, 5143),
}


NORTH, WEST, EAST = 1, 3, 4
BARRIER = 45135
OPEN_BARRIER = 29733
CRONDIS_EXIT = ((3922, 5279), (3922, 5280), (3922, 5281))
BARRIER_STEP = 2
BOSS_CRYSTALS = {45506: "zebak", 45505: "kephri", 45754: "baba", 45866: "akkha"}
WARDENS_CRYSTAL = 45579
PUZZLE_EXITS = {45131: "het", 45397: "crondis", 45337: "scabaras", 45500: "apmeken"}


ALL_EXIT_LOCS = {
    45128,  # toa_door_exit (generic)
    45130,  # toa_door_exit_small
    45144,  # toa_entrance_kephri_main
    45844,  # toa_entrance_baba02
    46055,  # toa_entrance_akkha01
    45453,  # toa_crondis_exit
    45543,  # toa_zebak_exit
    45129,  # toa_door_exit_wardens
}


RETURN_TILES = {
    "baba": (3559, 5146, 2), "kephri": (3558, 5154, 0),
    "akkha": (3541, 5146, 2), "zebak": (3544, 5154, 0),
}
FADE = refs.interfaces.fade_overlay


def fade_move(player, manager, arrive, ticks=4):
    """Move under the black overlay, then restore the HUD two ticks later."""
    token = object()

    def fade(out):
        if_open_overlay(player, FADE, OVERLAY_ATMOSPHERE, data=token)
        run_client_script(player, refs.client_scripts.fade_overlay, 0, 255 if out else 0, 0, 0 if out else 255, 50)

    def finish(player, arrived):
        if player.ui.overlay_data.get(FADE) is not token:
            return
        try:
            instance = arrive() if arrived and manager._server._players.get(player.player_index) is player else None
        except Exception:
            if_close_overlay(player, FADE, OVERLAY_ATMOSPHERE)
            raise
        if instance is None:
            if_close_overlay(player, FADE, OVERLAY_ATMOSPHERE)
            return
        fade(False)
        raid = instance.toa_raid
        room = raid.member_room(player)
        attempt = raid.team_deaths

        def reveal(player):
            if player.ui.overlay_data.get(FADE) is not token:
                return
            if_close_overlay(player, FADE, OVERLAY_ATMOSPHERE)
            if (player.logged_in and toa_mechanics.is_raid_member(instance, player)
                    and instance.toa_raid is raid and raid.team_deaths == attempt and raid.member_room(player) is room):
                toa_party.sync_raid_hud(instance, manager, roster_changed=True)
                toa_party.open_raid_hud(player, instance.elapsed_ticks(manager._tick()))

        queue_action(player, 2, reveal)

    run_movement(player, ticks, lambda _: fade(True), finish)


class RaidTravel:
    def __init__(self, bus, manager, advance, leave, start_challenge):
        self.manager = manager
        self.advance = advance
        self.leave = leave
        self.start_challenge = start_challenge
        for loc in ALL_EXIT_LOCS:
            bus.subscribe_if_absent("loc_op1", loc, self.abandon)
        for op in (1, 2):
            event = f"loc_op{op}"
            bus.subscribe_if_absent(event, nexus.WARDENS_OPEN, partial(self.nexus, room="wardens1", quick=op == 2))
            for room, path in nexus.PATH_DOORS.items():
                for door in (path.opened, path.unselected):
                    bus.subscribe_if_absent(event, door, partial(self.nexus, room=room, quick=op == 2))
            bus.subscribe_if_absent(event, BARRIER, partial(self.barrier, quick=op == 2))
            for loc, boss in BOSS_CRYSTALS.items():
                bus.subscribe_if_absent(event, loc, partial(self.crystal, boss=boss, quick=op == 2))
            for door, puzzle in PUZZLE_EXITS.items():
                bus.subscribe_if_absent(event, door, partial(self.puzzle_exit, puzzle=puzzle, quick=op == 2))
        bus.subscribe_if_absent("loc_op1", WARDENS_CRYSTAL, partial(self.crystal, boss="wardens1"))
        for op in (1, 3):
            bus.subscribe_if_absent(f"npc_op{op}", OSMUMTEN_NPC_ID, self.osmumten)
            bus.subscribe_if_absent(f"npc_op{op}", wardens.OSMUMTEN, partial(self.wardens_ghost, begin=op == 3))

    def wardens_ghost(self, session, npc, *, begin, **_):
        instance = self.active_instance(session)
        if instance is not None:
            wardens.interact(self.manager, instance, session, npc, begin, self.start_challenge)

    def instance_for(self, player, *, wardens_handover=False):
        instance = self.manager.session_for_player(player)
        if not player.logged_in or not toa_mechanics.is_raid_member(instance, player):
            return None
        raid = instance.toa_raid
        # A ghost may follow a completed handover to the ledge, never start it.
        if (wardens_handover and raid.current_room == "wardens2"
                and raid.member_room(player).room_key == "wardens1"
                and raid.member_room(player).stage == EncounterStage.COMPLETED):
            return instance
        denial = toa_mechanics.travel_refusal(instance, player)
        if denial:
            self.manager._mes(player, denial)
            return None
        return instance

    def active_instance(self, player):
        instance = self.instance_for(player)
        if instance is not None and instance.toa_raid.member_room(player) is instance.toa_raid.room:
            return instance
        return None

    def confirm(self, player, instance, interaction, title, action, options=("Yes.", "No."), *, follow=False):
        raid = instance.toa_raid
        room = raid.member_room(player)
        stage = room.stage
        wipes = raid.team_deaths

        def current():
            return (self.instance_for(player) is instance and instance.toa_raid is raid
                    and raid.member_room(player) is room and (follow or raid.room is room)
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
                     ("Yes, abandon the raid.", "No, I want to stay."), follow=True)

    def nexus(self, session, *, room, quick, interaction=None, **_):
        instance = self.instance_for(session)
        if instance is None or instance.toa_raid.member_room(session).room_key != "nexus":
            return
        raid = instance.toa_raid
        if raid.member_room(session) is not raid.room:
            self.advance(instance, raid.current_room, session)
            return
        leader = instance.owner
        if leader not in raid.original_players or leader not in instance.occupants:
            leader = next(name for name in raid.original_players if name in instance.occupants)
        if session.username.lower() != leader:
            self.manager._mes(session, f"Your leader, {leader}, must enter first.")
            return

        if room == "wardens1":
            if not raid.all_paths_cleared():
                self.manager._mes(session, "You must complete all four paths before entering the Wardens' chamber.")
                return
            tile = nexus.WARDENS_TILE
            if interaction and (interaction.target_x, interaction.target_z) != tile:
                return
            if instance.loc_world.live_loc_is(*tile, 0, nexus.WARDENS_OPEN)[0] is None:
                return
            question = "Do you wish to proceed to the lower level?"
        else:
            path = ROOM_TO_PATH[room]
            if path in raid.paths_cleared:
                self.manager._mes(session, "You have already completed this path.")
                return
            question = f"Do you wish to walk the Path of {PATH_NAMES[path]}?"

        def proceed():
            self.advance(instance, room, session)

        if quick:
            proceed()
        else:
            self.confirm(session, instance, interaction, question, proceed)

    def open_crondis_exit(self, instance):
        world = instance.loc_world
        for tile in CRONDIS_EXIT:
            world.swap_if_live(*tile, 0, BARRIER, OPEN_BARRIER)

    def puzzle_exit(self, session, *, puzzle, quick, interaction=None, **_):
        instance = self.instance_for(session)
        if instance is None or instance.toa_raid.member_room(session).room_key != puzzle:
            return
        room = instance.toa_raid.member_room(session)
        if room is None or room.stage != EncounterStage.COMPLETED:
            self.manager._mes(session, "You can't proceed until the challenge is complete.")
            return

        def proceed():
            raid = instance.toa_raid
            target = PATH_TO_BOSS[ROOM_TO_PATH[puzzle]] if raid.room is room else raid.current_room
            self.advance(instance, target, session)

        if quick:
            proceed()
        else:
            self.confirm(session, instance, interaction, "Are you ready to proceed?", proceed, follow=True)

    def spawn_osmumten(self, instance):
        raid = instance.toa_raid
        key = raid.current_room
        room = raid.room_states[key]
        x, z = OSMUMTEN_LOCATIONS[key]

        def valid():
            return (instance.toa_raid is raid and raid.room_states.get(raid.current_room) is room
                    and (key == "tomb" or room.stage == EncounterStage.COMPLETED))

        def ready(actors):
            npc, = actors
            room.exit_npc = npc
            if key == "tomb":
                npc.last_direction = NORTH
            else:
                npc.last_direction = EAST if CHALLENGE_SPAWNS[key][0] > x else WEST

        self.manager.spawn_room_npcs(instance, ((OSMUMTEN_NPC_ID, x, z),), ready, valid=valid)

    def osmumten(self, session, npc, **_):
        instance = self.instance_for(session)
        if instance is None or not self.manager.npcs.is_live(instance, npc):
            return
        raid = instance.toa_raid
        room = raid.member_room(session)
        if room.exit_npc is not npc:
            return
        if room.room_key == "tomb":
            self.leave(session)
        elif room.room_key in RETURN_TILES and room.stage == EncounterStage.COMPLETED:
            if room is not raid.room and raid.current_room != "nexus":
                self.advance(instance, raid.current_room, session)
                return
            x, z, spread = RETURN_TILES[room.room_key]
            self.advance(instance, "nexus", session, destination=(x + randint(0, spread), z, 0))

    def enter_challenge(self, player, instance, interaction, quick, enter):
        raid = instance.toa_raid
        room = raid.room_states[raid.current_room]
        if room.stage != EncounterStage.NOT_STARTED or room.room_key == "wardens1":
            enter()
            return

        def begin():
            if not self.start_challenge(instance, room, enter):
                self.manager._mes(player, "The challenge is unavailable. Please try again shortly.")

        if quick:
            begin()
        else:
            self.confirm(player, instance, interaction, "Begin the challenge?", begin)

    def crystal(self, session, *, boss, quick=False, interaction=None, **_):
        instance = self.instance_for(session, wardens_handover=boss == "wardens1")
        if instance is None:
            return
        raid = instance.toa_raid
        room = raid.member_room(session)
        if boss == "wardens1" and room.room_key in ("wardens1", "wardens2"):
            if room is not raid.room:
                self.advance(instance, raid.current_room, session)
                return
            if room.stage == EncounterStage.COMPLETED:
                self.advance(instance, "wardens2" if room.room_key == "wardens1" else "tomb", session)
                return
            boss = room.room_key
        if room is not raid.room or room.room_key != boss:
            return
        enter = partial(self.manager._telejump, session, *CHALLENGE_SPAWNS[boss])
        self.enter_challenge(session, instance, interaction, quick, enter)

    def barrier(self, session, info, *, quick, interaction=None, **_):
        instance = self.instance_for(session)
        if instance is None or instance.toa_raid.member_room(session).room_key not in PUZZLE_ROOMS:
            return
        if instance.toa_raid.member_room(session) is not instance.toa_raid.room:
            self.advance(instance, instance.toa_raid.current_room, session)
            return
        raid = instance.toa_raid
        room = raid.room_states[raid.current_room]
        if toa_mechanics.in_challenge(instance, room, session):
            if room.stage == EncounterStage.STARTED:
                self.manager._mes(session, "You can't leave until the challenge is over.")
                return
            if room.stage == EncounterStage.NOT_STARTED:
                return
        x = info.get("x") if isinstance(info, dict) else getattr(info, "x", None)
        z = info.get("z") if isinstance(info, dict) else getattr(info, "z", None)
        if x is not None and z is not None:
            self.enter_challenge(session, instance, interaction, quick, partial(self._walk_barrier, session, x, z))

    @staticmethod
    def _walk_barrier(session, bx, bz):
        step = -BARRIER_STEP if bx < session.cur_x else BARRIER_STEP
        session.player_info_state.set_face_square(bx, bz)
        run_movement(session, BARRIER_STEP, lambda player: force_walk(player, player.cur_x + step, player.cur_z))
