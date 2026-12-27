from api.config import refs
from api.combat.encounter_targeting import can_target_player
from api.instances.instance_manager import get_instance_manager
from content.bosses.toa.toa_scaling import (
    EncounterStage,
    # Encounter metadata
    CHALLENGE_SPAWNS, CHALLENGE_BOUNDS,
    OUTSIDE_LOCATION,
    TELEPORT_GFX, TELEPORT_SOUND,
    FINAL_ENCOUNTER, PUZZLE_ROOMS, BOSS_ROOMS,
    # Path system
    TOAPath, PATH_NAMES, PATH_TO_PUZZLE, PATH_TO_BOSS, ROOM_TO_PATH,
    # Invocation queries
    get_permitted_deaths, get_time_limit_minutes,
    is_on_a_diet, is_dehydration,
    is_overly_draining, is_quiet_prayers, is_deadly_prayers,
    # Formulas
    death_point_penalty, compute_completion, format_time,
    get_raid_mode, minutes_to_ticks,
    randomized_entry, randomized_outside,
    inside_challenge_area,
)


_BOSS_CHALLENGE_NAMES = {
    "zebak":    "Zebak",
    "kephri":   "Kephri",
    "akkha":    "Akkha",
    "baba":     "Ba-Ba",
    "wardens1": "The Wardens",
    "wardens2": "The Wardens",
}


def in_challenge(instance, room, player):
    state = instance.toa_raid.player_states.get(player.username.lower())
    return (state is not None and state.room is room
            and inside_challenge_area(room.room_key, player.cur_x, player.cur_z, player.cur_level))


def challenge_targets(manager, session):
    raid = session.toa_raid
    room = raid.room_states[raid.current_room]
    if room.stage != EncounterStage.STARTED:
        return
    for player in manager._players_in(session):
        state = raid.player_states.get(player.username.lower())
        if (state and not state.is_ghost and can_target_player(player)
                and in_challenge(session, room, player)):
            yield player


# ======================================================================
# ChallengeResult — timing record per room completion
# ======================================================================
#
# Source: ChallengeResult.java.

class ChallengeResult:
    __slots__ = ("duration_ticks", "room_key")

    def __init__(self, duration_ticks, room_key):
        self.duration_ticks = duration_ticks
        self.room_key = room_key


class PlayerRaidState:
    __slots__ = ("username", "individual_deaths", "points",
                 "damage_done", "damage_taken", "is_ghost", "ghost_type", "hidden_tabs",
                 "locust_drops", "protect_item_at_death", "room", "prior_range")

    def __init__(self, username):
        self.username = username
        self.room = None
        self.prior_range = None
        self.individual_deaths = 0
        self.points = 0
        self.damage_done = 0
        self.damage_taken = 0
        self.is_ghost = False
        self.ghost_type = None
        self.hidden_tabs = {}
        self.locust_drops = []
        self.protect_item_at_death = False


# ======================================================================
# RoomState — per-room lifecycle state
# ======================================================================
#
# Source: TOARaidArea fields (stage, challengeTime, teamSize).

class RoomState:
    __slots__ = ("room_key", "stage", "challenge_start_tick",
                 "team_size", "name", "exit_npc")

    def __init__(self, room_key):
        self.room_key = room_key
        self.exit_npc = None
        self.stage = EncounterStage.NOT_STARTED
        self.challenge_start_tick = 0
        self.team_size = 0
        self.name = ""          # set on first start (barrier or crystal)


class RaidState:
    def __init__(self, invocations, raid_level, player_usernames):
        self.game_state = {}
        self.invocations = list(invocations)
        self.raid_level = raid_level
        self.mode = get_raid_mode(raid_level)

        self.current_room = "nexus"
        self.room_states = {"nexus": RoomState("nexus")}

        self.paths_cleared = set()
        self.boss_levels = [0] * TOAPath.COUNT

        self.start_tick = 0
        self.total_time = -1

        self.total_deaths = 0
        self.team_deaths = 0
        self.permitted_deaths = get_permitted_deaths(invocations)
        self.time_limit_minutes = get_time_limit_minutes(invocations)
        self.failed_time_challenge = False
        self.completed_raid_level = -1

        self.challenge_results = []

        self.tombs_failure = False

        self.original_players = list(player_usernames)
        self.player_states = {name: PlayerRaidState(name) for name in player_usernames}

        self.on_a_diet = is_on_a_diet(invocations)
        self.dehydration_active = is_dehydration(invocations)
        self.overly_draining = is_overly_draining(invocations)
        self.quiet_prayers = is_quiet_prayers(invocations)
        self.deadly_prayers = is_deadly_prayers(invocations)

    @property
    def room(self):
        return self.room_states[self.current_room]

    def member_room(self, player):
        return self.player_states[player.username.lower()].room

    def present(self, instance):
        return [p for p in instance.players.values() if self.member_room(p) is self.room]

    def get_or_create_room(self, room_key):
        """Get existing RoomState or create a fresh one."""
        if room_key not in self.room_states:
            self.room_states[room_key] = RoomState(room_key)
        return self.room_states[room_key]

    def total_challenge_ticks(self):
        """Sum of all completed room durations."""
        return sum(r.duration_ticks for r in self.challenge_results)

    def can_retry(self, extra_wipes=0):
        if self.permitted_deaths == -1:
            return True
        return self.team_deaths + extra_wipes < self.permitted_deaths

    def record_wipe(self):
        self.team_deaths += 1
        self.tombs_failure = not self.can_retry()
        if self.tombs_failure:
            return "You failed to survive the Tombs of Amascut."
        if self.permitted_deaths == -1:
            attempts = "You may try again..."
        else:
            remaining = self.permitted_deaths - self.team_deaths
            attempts = f"You have <col=ef1020>{remaining}</col> attempts remaining..."
        return f"Your party failed to complete the challenge. {attempts}"

    def get_player(self, username):
        """Get or create PlayerRaidState for a username."""
        if username not in self.player_states:
            self.player_states[username] = PlayerRaidState(username)
        return self.player_states[username]

    def all_paths_cleared(self):
        """True if all 4 paths are complete."""
        return len(self.paths_cleared) >= TOAPath.COUNT


# ======================================================================
# Room lifecycle transitions
# ======================================================================
#
# These functions mutate state.  They do NOT perform server effects
# (messages, teleports, music, animations).  The controller reads
# the return values and state to decide what effects to perform.

def can_start_room(room, raid):
    return (room.stage == EncounterStage.NOT_STARTED and raid.room_states.get(raid.current_room) is room
            and (room.room_key in PUZZLE_ROOMS or room.room_key in _BOSS_CHALLENGE_NAMES))


def start_room(room, raid, current_tick):
    if not can_start_room(room, raid):
        return False
    if room.room_key in PUZZLE_ROOMS:
        room.name = f"Path of {PATH_NAMES[ROOM_TO_PATH[room.room_key]]}"
    else:
        room.name = _BOSS_CHALLENGE_NAMES[room.room_key]
    room.challenge_start_tick = current_tick
    room.stage = EncounterStage.STARTED
    room.team_size = len(raid.original_players)
    if raid.start_tick == 0:
        raid.start_tick = current_tick
    return True


def complete_room(room, raid, current_tick):
    if room.stage != EncounterStage.STARTED or raid.room_states.get(raid.current_room) is not room:
        return None
    room.stage = EncounterStage.COMPLETED
    if room.room_key in PATH_TO_BOSS.values():
        raid.paths_cleared.add(ROOM_TO_PATH[room.room_key])

    duration = current_tick - room.challenge_start_tick
    result = ChallengeResult(duration, room.room_key)
    raid.challenge_results.append(result)

    is_final = (room.room_key == FINAL_ENCOUNTER)

    # Compute completion if final boss
    if is_final:
        raid.total_time = current_tick - raid.start_tick
        raid.completed_raid_level, raid.failed_time_challenge = \
            compute_completion(
                raid.raid_level,
                raid.total_time,
                raid.time_limit_minutes,
                raid.invocations,
            )

    return CompleteInfo(
        room_key=room.room_key,
        challenge_name=room.name,
        is_puzzle=room.room_key in PUZZLE_ROOMS,
        is_final=is_final,
        duration_ticks=duration,
        duration_str=format_time(duration),
        total_challenge_str=format_time(raid.total_challenge_ticks()),
        total_time_str=format_time(raid.total_time) if is_final else "",
        mode=raid.mode,
        time_limit_minutes=raid.time_limit_minutes,
        failed_time_challenge=raid.failed_time_challenge,
    )


class CompleteInfo:
    """Data returned by complete_room() for the controller to act on."""
    __slots__ = ("room_key", "challenge_name", "is_puzzle", "is_final",
                 "duration_ticks", "duration_str", "total_challenge_str",
                 "total_time_str", "mode", "time_limit_minutes",
                 "failed_time_challenge")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# ======================================================================
# Complete-room messages (formatting)
# ======================================================================
#
# Source: TOARaidArea.completeRoom() message formatting.

def complete_messages(info):
    """Generate the message list for room completion.

    Returns list of (target, text) where target is:
      "all" → send to all players in the room.

    Source: TOARaidArea.completeRoom() lines 329-349.
    """
    msgs = []
    if not info.is_final:
        msgs.append(("all",
            f"Challenge complete: {info.challenge_name}. "
            f"Duration: <col=ef1020>{info.duration_str}</col>. "
            f"Total: <col=ef1020>{info.total_challenge_str}</col>"))
    else:
        msgs.append(("all",
            f"Challenge complete: {info.challenge_name}. "
            f"Duration: <col=ef1020>{info.duration_str}</col>"))
        msgs.append(("all",
            f"Tombs of Amascut: {info.mode} Mode challenge "
            f"completion time: "
            f"<col=ef1020>{info.total_challenge_str}</col>"))
        msgs.append(("all",
            f"Tombs of Amascut: {info.mode} Mode total "
            f"completion time: "
            f"<col=ef1020>{info.total_time_str}</col>"))
        if info.time_limit_minutes != -1:
            if info.failed_time_challenge:
                msgs.append(("all",
                    f"<col=FF0000>Your party failed to beat the "
                    f"overall target time of "
                    f"{info.time_limit_minutes}:00</col>"))
            else:
                msgs.append(("all",
                    f"<col=00FF00>Your party beat the overall "
                    f"target time of "
                    f"{info.time_limit_minutes}:00!</col>"))
    return msgs


def process_death(raid, room, username):
    state = raid.player_states[username]
    raid.total_deaths += 1
    state.individual_deaths += 1
    state.points = death_point_penalty(state.points)
    if room.stage == EncounterStage.COMPLETED and room.room_key in CHALLENGE_SPAWNS:
        return CHALLENGE_SPAWNS[room.room_key]
    return randomized_entry(room.room_key)


def is_raid_member(instance, player):
    raid = getattr(instance, "toa_raid", None)
    name = player.username.lower()
    return (raid is not None and player.private_area is instance
            and instance.players.get(name) is player and name in raid.original_players
            and instance.spec.boundary(player.cur_x, player.cur_z, player.cur_level))


def travel_refusal(instance, player):
    if instance.toa_raid.player_states[player.username.lower()].is_ghost:
        return "A mysterious force prevents you from doing that."
    return None


def teleport_refusal(player, tele_type):
    manager = get_instance_manager()
    instance = manager.session_for_player(player) if manager else None
    if is_raid_member(instance, player):
        return travel_refusal(instance, player)
    return None


def nearby_allies(player):
    manager = get_instance_manager()
    instance = manager.session_for_player(player) if manager else None
    if not is_raid_member(instance, player):
        return
    for ally in manager._players_in(instance):
        if ally is player or not is_raid_member(instance, ally):
            continue
        state = instance.toa_raid.player_states[ally.username.lower()]
        if state.is_ghost or ally.cur_level != player.cur_level:
            continue
        if max(abs(ally.cur_x - player.cur_x), abs(ally.cur_z - player.cur_z)) <= 1:
            yield ally


def consumable_refusal(player, *, raid_only, food, restores_hp):
    manager = get_instance_manager()
    instance = manager.session_for_player(player) if manager else None
    if not is_raid_member(instance, player):
        if raid_only:
            return "You can only consume this within the Tombs of Amascut."
        return None
    raid = instance.toa_raid
    if food and raid.on_a_diet:
        return "You've been prevented from consuming food within the Tombs of Amascut"
    if restores_hp and raid.dehydration_active:
        return "You've been prevented from drinking this potion within the Tombs of Amascut"
    return None


def process_leave(raid, username, *, challenge_logout=False):
    raid.original_players.remove(username)
    raid.player_states.pop(username, None)
    if challenge_logout:
        raid.total_deaths += 1


# ======================================================================
# Swimming state
# ======================================================================
#
# When a player is pushed into water (Zebak roar/wave), they enter
# swimming state: different render animation, can't attack, crocs
# hunt them.
#
# Source: Zebak.pushPlayer() lines 433-467.

# Render animation IDs for swimming state.
# Stand=773, walk/run/all movement slots=772.
SWIM_STAND_ANIM = 773
SWIM_WALK_ANIM  = 772

# Player push animation (played on the pushed player).
PLAYER_PUSHED_ANIM = 4177


def enter_swimming_data():
    """Return the render animation tuple for swimming state.

    The controller applies this via player.set_render_animation().
    Returns (stand, walk, run, walk180, walk90cw, walk90ccw, idle).
    Source: Zebak.pushPlayer() → RenderAnimation(773, 772×6).
    """
    return (SWIM_STAND_ANIM,
            SWIM_WALK_ANIM, SWIM_WALK_ANIM,
            SWIM_WALK_ANIM, SWIM_WALK_ANIM,
            SWIM_WALK_ANIM, SWIM_WALK_ANIM)


def is_swimming_anim(walk_anim):
    """Check if a player's current walk animation is the swim anim.

    Source: getChallengePlayers() override in ZebakEncounter.
    """
    return walk_anim == SWIM_WALK_ANIM


# ======================================================================
# Player push mechanic
# ======================================================================
#
# Shared by: Zebak roar, Zebak tidal wave, Ba-Ba boulders.
#
# The controller handles actual movement/collision; this provides
# the damage and effect constants.
#
# Source: Zebak.pushPlayer() lines 433-467.

# Push distances (tiles)
PUSH_TILES_ROAR = 2      # scream push: 2 tiles east
PUSH_TILES_WAVE = 4      # wave push: 4 tiles in wave direction

# Sound effects for push
PUSH_SOUND_SCREAM = 5888  # roar push hit
PUSH_SOUND_WAVE   = 5868  # wave push hit


def push_damage(damage_factor):
    import random
    from content.bosses.toa.toa_scaling import get_max_hit

    base = get_max_hit(20, damage_factor)
    return random.randint(base, base + 10)


# ======================================================================
# Animation preloading
# ======================================================================
#
# On boss room entry, the client preloads animation data to prevent
# stutter on first play.  CS2 script 1846 = animation preload.
#
# Source: ZebakEncounter.enter() lines 53-62.
#
# Each room module provides its own animation ID list.  This helper
# provides the CS2 script ID the controller uses.

ANIM_PRELOAD_CS2 = refs.client_scripts.preload_keyframeset
