"""
toa_mechanics.py — ToA room lifecycle state machine.

Layer 2: Builds on toa_scaling.py (Layer 1).

Provides mutable state containers and transition functions.
Server effects (messages, teleports, anims, packets) are the
controller's responsibility — this module only mutates state and
returns information the controller needs to drive effects.

Source: NR TOARaidArea.java (startRoom, completeRoom, resetRoom,
        handleBarrier, handleTeleportCrystal, sendDeath,
        turnIntoDeadGhost, checkRoomReset),
        TOARaidParty.java (setCompletion, leave),
        toa_foundation_map_v1.md §§ 1-8, 15-16.

Verified against NR rev-239 source on 2026-07-23.
"""

import random

from api.config import refs
from content.bosses.toa.toa_scaling import (
    EncounterStage,
    # Encounter metadata
    CHALLENGE_SPAWNS, CHALLENGE_BOUNDS, ENCOUNTER_MUSIC,
    OUTSIDE_LOCATION, OSMUMTEN_LOCATIONS, OSMUMTEN_NPC_ID,
    GHOST_PLAYER_NPC_ID, TELEPORT_GFX, TELEPORT_SOUND,
    JINGLE_PUZZLE_COMPLETE, JINGLE_BOSS_KILL, JINGLE_WIPE,
    FINAL_ENCOUNTER, PUZZLE_ROOMS, BOSS_ROOMS,
    CONSOLATION_ITEM, CONSOLATION_MIN, CONSOLATION_MAX,
    GRACE_ROOM_COMPLETE, GRACE_ROOM_LEAVE,
    VIEW_DISTANCE_ARENA, VIEW_DISTANCE_NORMAL,
    # Path system
    TOAPath, PATH_NAMES, PATH_TO_PUZZLE, PATH_TO_BOSS, ROOM_TO_PATH,
    # Invocation queries
    get_permitted_deaths, get_time_limit_minutes,
    is_on_a_diet, is_dehydration,
    is_overly_draining, is_quiet_prayers, is_deadly_prayers,
    # Formulas
    death_point_penalty, compute_completion, format_time,
    get_raid_mode, minutes_to_ticks,
    randomized_spawn, randomized_entry, randomized_outside,
    osmumten_facing, inside_challenge_area,
)


# ======================================================================
# Challenge names
# ======================================================================
#
# Source: TOARaidArea.getCurrentChallengeName(boolean path).
# Barrier entry (puzzle rooms) → "Path of {name}".
# Crystal entry (boss rooms) → boss name.

_PATH_CHALLENGE_NAMES = {
    TOAPath.APMEKEN:  "Path of Apmeken",
    TOAPath.SCABARAS: "Path of Scabaras",
    TOAPath.HET:      "Path of Het",
    TOAPath.CRONDIS:  "Path of Crondis",
}

_BOSS_CHALLENGE_NAMES = {
    "zebak":    "Zebak",
    "kephri":   "Kephri",
    "akkha":    "Akkha",
    "baba":     "Ba-Ba",
    "wardens1": "The Wardens",
    "wardens2": "The Wardens",
}


def challenge_name_barrier(room_key):
    """Challenge name for barrier entry: 'Path of {name}'.
    Source: getCurrentChallengeName(true)."""
    path = ROOM_TO_PATH.get(room_key)
    if path is not None:
        return _PATH_CHALLENGE_NAMES.get(path, room_key)
    return _BOSS_CHALLENGE_NAMES.get(room_key, room_key)


def challenge_name_crystal(room_key):
    """Challenge name for crystal entry: boss name.
    Source: getCurrentChallengeName(false)."""
    return _BOSS_CHALLENGE_NAMES.get(room_key, room_key)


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


# ======================================================================
# PlayerRaidState — per-player state within a raid
# ======================================================================
#
# Source: TOAPlayerData.java, TOAManager per-player fields.

class PlayerRaidState:
    __slots__ = ("username", "individual_deaths", "points",
                 "damage_done", "damage_taken", "is_ghost")

    def __init__(self, username):
        self.username = username
        self.individual_deaths = 0
        self.points = 0
        self.damage_done = 0
        self.damage_taken = 0
        self.is_ghost = False


# ======================================================================
# RoomState — per-room lifecycle state
# ======================================================================
#
# Source: TOARaidArea fields (stage, challengeTime, teamSize).

class RoomState:
    __slots__ = ("room_key", "stage", "challenge_start_tick",
                 "team_size", "name")

    def __init__(self, room_key):
        self.room_key = room_key
        self.stage = EncounterStage.NOT_STARTED
        self.challenge_start_tick = 0
        self.team_size = 0
        self.name = ""          # set on first start (barrier or crystal)


# ======================================================================
# RaidState — per-instance raid state
# ======================================================================
#
# Source: TOARaidParty fields, TOARaidArea fields, TOAManager session.

class RaidState:
    """Mutable raid state container.  One per active ToA instance.

    Created when the raid starts (first player enters from lobby).
    Destroyed when the instance ends.
    """

    def __init__(self, invocations, raid_level, player_usernames):
        """
        Args:
            invocations: [int, int, int] bitfield array from the party.
            raid_level: sum of active invocation level modifiers.
            player_usernames: list of usernames at raid creation time.
        """
        # ── core identity ──
        self.invocations = list(invocations)
        self.raid_level = raid_level
        self.mode = get_raid_mode(raid_level)

        # ── room navigation ──
        self.current_room = "nexus"
        self.room_states = {}                   # room_key → RoomState

        # ── path progression ──
        self.paths_cleared = set()              # path indices (TOAPath.*)
        self.current_path = None                # TOAPath.* while in a path
        self.boss_levels = [0] * TOAPath.COUNT  # per-path boss levels

        # ── timing ──
        self.start_tick = 0                     # set on first path entry
        self.total_time = -1                    # set at completion

        # ── death tracking ──
        self.total_deaths = 0                   # cumulative, all rooms
        self.team_deaths = 0                    # wipe count
        self.permitted_deaths = get_permitted_deaths(invocations)
        self.time_limit_minutes = get_time_limit_minutes(invocations)
        self.failed_time_challenge = False
        self.completed_raid_level = -1

        # ── results ──
        self.challenge_results = []             # list[ChallengeResult]

        # ── failure ──
        self.tombs_failure = False

        # ── players ──
        self.original_players = list(player_usernames)
        self.player_states = {}                 # username → PlayerRaidState
        for uname in player_usernames:
            self.player_states[uname] = PlayerRaidState(uname)

        # ── restriction flags (precomputed once) ──
        self.on_a_diet = is_on_a_diet(invocations)
        self.dehydration_active = is_dehydration(invocations)
        self.overly_draining = is_overly_draining(invocations)
        self.quiet_prayers = is_quiet_prayers(invocations)
        self.deadly_prayers = is_deadly_prayers(invocations)

    # ── helpers ──

    def get_or_create_room(self, room_key):
        """Get existing RoomState or create a fresh one."""
        if room_key not in self.room_states:
            self.room_states[room_key] = RoomState(room_key)
        return self.room_states[room_key]

    def total_challenge_ticks(self):
        """Sum of all completed room durations."""
        return sum(r.duration_ticks for r in self.challenge_results)

    def can_retry(self):
        """Can the party retry after a wipe?"""
        if self.permitted_deaths == -1:
            return True
        return self.team_deaths < self.permitted_deaths

    def remaining_attempts(self):
        """Remaining wipe attempts. -1 = unlimited."""
        if self.permitted_deaths == -1:
            return -1
        return max(0, self.permitted_deaths - self.team_deaths)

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

def start_room(room, raid, current_tick, challenge_name):
    """NOT_STARTED → STARTED.  Lock team size, start the clock.

    Args:
        room: RoomState to transition.
        raid: RaidState (reads original_players).
        current_tick: current game cycle.
        challenge_name: display name (from challenge_name_barrier
                        or challenge_name_crystal).

    Source: TOARaidArea.startRoom() lines 291-296.
    """
    room.challenge_start_tick = current_tick
    room.stage = EncounterStage.STARTED
    room.team_size = len(raid.original_players)
    room.name = challenge_name

    # Start the raid timer on the first non-nexus room.
    # Source: TOAManager.enter() lines 260-265.
    if raid.start_tick == 0 and room.room_key != "nexus":
        raid.start_tick = current_tick


def complete_room(room, raid, current_tick):
    """STARTED → COMPLETED.  Record result.

    Returns a CompleteInfo with everything the controller needs
    for messages, music, rewards, etc.

    Source: TOARaidArea.completeRoom() lines 298-353.
    """
    room.stage = EncounterStage.COMPLETED

    # Record timing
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


def reset_room(room, raid):
    """STARTED → NOT_STARTED (wipe).  Resets room for retry.

    Returns a ResetInfo with consolation item data.
    Source: TOARaidArea.resetRoom() lines 355-365.
    """
    room.stage = EncounterStage.NOT_STARTED

    # Honey locust consolation (unless on_a_diet or raid failed)
    give_consolation = not raid.on_a_diet and not raid.tombs_failure
    consolation_count = random.randint(CONSOLATION_MIN, CONSOLATION_MAX) \
                        if give_consolation else 0

    return ResetInfo(
        give_consolation=give_consolation,
        consolation_item=CONSOLATION_ITEM,
        consolation_count=consolation_count,
        music_track=ENCOUNTER_MUSIC.get("nexus", ""),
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


class ResetInfo:
    """Data returned by reset_room() for the controller to act on."""
    __slots__ = ("give_consolation", "consolation_item",
                 "consolation_count", "music_track")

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


# ======================================================================
# Death processing
# ======================================================================
#
# Source: TOARaidArea.sendDeath() lines 477-543.
#
# The death SEQUENCE is timed (tick 0/1/5/7) and must be driven by
# the controller's scheduler.  This module provides the state
# mutations and data for each phase.

# Tick offsets for the death sequence.
# Source: sendDeath() — ticks == 1 (anim), ticks == 5 (resolve),
#         ticks == 7 (wipe check).
DEATH_ANIM_TICK     = 1
DEATH_RESOLVE_TICK  = 5     # (4 for Ba-Ba pit fall)
DEATH_WIPE_TICK     = 7     # (6 for Ba-Ba pit fall)

DEATH_ANIM_PITFALL_TICK    = 1   # same
DEATH_RESOLVE_PITFALL_TICK = 4
DEATH_WIPE_PITFALL_TICK    = 6


def process_death(raid, room, username, pit_fall=False):
    """Process the resolve phase of a player death (tick 5/4).

    Mutates raid state (total_deaths) and player state (deaths,
    points, ghost flag).

    Returns a DeathInfo with data the controller needs:
    messages to send, spawn location, whether to ghost.

    Source: TOARaidArea.sendDeath() tick 5 block.
    """
    player_state = raid.get_player(username)

    # --- State mutations ---
    raid.total_deaths += 1
    player_state.individual_deaths += 1
    player_state.points = death_point_penalty(player_state.points)

    # Determine spawn location and ghost status
    should_ghost = False
    spawn = None

    if room.room_key == "nexus" or \
       room.stage == EncounterStage.STARTED or \
       room.stage == EncounterStage.NOT_STARTED:
        # Teleport to randomized entry spawn
        spawn = randomized_spawn(room.room_key)
        if room.room_key != "nexus" and \
           room.stage == EncounterStage.STARTED:
            should_ghost = True
            player_state.is_ghost = True
    else:
        # Stage == COMPLETED → teleport to challenge spawn (no random)
        spawn = CHALLENGE_SPAWNS.get(room.room_key)

    # Death message
    if pit_fall:
        death_msg = ("<col=ff3045>You're pushed straight into a "
                     "deep pit! Ouch!</col>")
    else:
        death_msg = (f"You have died. Total deaths: "
                     f"<col=ff0000>{raid.total_deaths}</col>.")

    # Respawn message (if challenge active and others alive)
    respawn_msg = None
    if room.stage == EncounterStage.STARTED:
        # "others alive" is checked by the controller — we provide
        # both variants and let the controller pick based on
        # actual challenge-player count.
        if raid.can_retry():
            respawn_msg = ("You will respawn when your party "
                           "completes or fails the challenge.")
        else:
            respawn_msg = ("You will respawn when your party "
                           "completes the challenge.")

    # Announce to other players
    # Note: NR has a bug where it uses p.getName() (the OTHER player's
    # name) instead of player.getName().  We use the dying player's name.
    announce_msg = (f"<col=ff0000>{username}</col> has died. "
                    f"Total deaths: "
                    f"<col=ff0000>{raid.total_deaths}</col>.")

    return DeathInfo(
        username=username,
        death_msg=death_msg,
        respawn_msg=respawn_msg,
        announce_msg=announce_msg,
        spawn=spawn,
        should_ghost=should_ghost,
        pit_fall=pit_fall,
    )


class DeathInfo:
    """Data returned by process_death() for the controller."""
    __slots__ = ("username", "death_msg", "respawn_msg",
                 "announce_msg", "spawn", "should_ghost", "pit_fall")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# ======================================================================
# Wipe detection
# ======================================================================
#
# Source: TOARaidArea.checkRoomReset() lines 553-585.

def check_wipe(raid, room, alive_players_in_challenge):
    """Check if all players are dead/ghost → wipe.

    Args:
        raid: RaidState.
        room: RoomState.
        alive_players_in_challenge: count of players who are:
            (a) alive (not finished/disconnected), AND
            (b) inside the challenge area OR not a ghost.
            The controller computes this from live player state.

    Returns None if fight continues, otherwise a WipeInfo.

    Source: TOARaidArea.checkRoomReset() lines 553-585.
    """
    # Fight continues if any player is alive+in challenge, or
    # room isn't STARTED.
    if alive_players_in_challenge > 0:
        return None
    if room.stage != EncounterStage.STARTED:
        return None

    # ALL players are dead/ghost → WIPE
    raid.team_deaths += 1
    can_retry = raid.can_retry()

    if can_retry:
        remaining = raid.remaining_attempts()
        if raid.permitted_deaths == -1:
            wipe_msg = ("Your party failed to complete the "
                        "challenge. You may try again...")
        else:
            wipe_msg = ("Your party failed to complete the "
                        "challenge. You have "
                        f"<col=ff0000>{remaining}</col> "
                        "attempts remaining...")
    else:
        wipe_msg = None    # controller triggers triggerTOAFailure
        raid.tombs_failure = True

    return WipeInfo(
        can_retry=can_retry,
        wipe_msg=wipe_msg,
        jingle=JINGLE_WIPE,
    )


class WipeInfo:
    """Data returned by check_wipe() for the controller."""
    __slots__ = ("can_retry", "wipe_msg", "jingle")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# ======================================================================
# Barrier entry decisions
# ======================================================================
#
# Source: TOARaidArea.handleBarrier() lines 142-177.
#
# Returns a string action code that tells the controller what to do.
# The controller handles dialogs, walking, and music.

# Action codes
BARRIER_BLOCK_GHOST  = "block_ghost"      # ghost player → "mysterious force"
BARRIER_WALK_THROUGH = "walk_through"     # COMPLETED → just walk through
BARRIER_BLOCK_EXIT   = "block_exit"       # inside + STARTED → can't leave
BARRIER_ENTER_DIRECT = "enter_direct"     # STARTED + outside → walk in
BARRIER_CONFIRM      = "confirm_start"    # NOT_STARTED → "Begin challenge?"
BARRIER_NOOP         = "noop"             # nothing to do


def barrier_check(room, is_ghost, is_inside_challenge):
    """Determine what happens when a player interacts with a barrier.

    Args:
        room: RoomState for this encounter.
        is_ghost: player is transformed into ghost NPC.
        is_inside_challenge: player is inside the challenge area.

    Returns one of the BARRIER_* action codes.

    Source: TOARaidArea.handleBarrier() lines 142-177.
    """
    if is_ghost:
        return BARRIER_BLOCK_GHOST

    if room.stage == EncounterStage.COMPLETED:
        return BARRIER_WALK_THROUGH

    if is_inside_challenge and room.stage == EncounterStage.STARTED:
        return BARRIER_BLOCK_EXIT

    if not is_inside_challenge:
        if room.stage == EncounterStage.STARTED:
            return BARRIER_ENTER_DIRECT
        return BARRIER_CONFIRM

    return BARRIER_NOOP


# Barrier walk-through constants.
# Source: TOARaidArea.walkBarrier() lines 240-247.
BARRIER_WALK_TILES = 2      # walk 2 tiles through
BARRIER_LOCK_TICKS = 1      # lock for 1 tick during walk


# ======================================================================
# Teleport crystal decisions
# ======================================================================
#
# Source: TOARaidArea.handleTeleportCrystal() lines 179-213.

CRYSTAL_BLOCK_GHOST = "block_ghost"
CRYSTAL_ENTER_DIRECT = "enter_direct"     # wardens or already STARTED
CRYSTAL_CONFIRM      = "confirm_start"    # NOT_STARTED → "Begin challenge?"


def crystal_check(room, is_ghost):
    """Determine what happens when a player uses a teleport crystal.

    Returns one of the CRYSTAL_* action codes.

    Source: TOARaidArea.handleTeleportCrystal() lines 179-213.
    """
    if is_ghost:
        return CRYSTAL_BLOCK_GHOST

    is_wardens = room.room_key in ("wardens1",)

    # Wardens always enters directly (it starts differently).
    # Already-started rooms also enter directly.
    if is_wardens or room.stage == EncounterStage.STARTED:
        return CRYSTAL_ENTER_DIRECT

    if room.stage == EncounterStage.NOT_STARTED:
        return CRYSTAL_CONFIRM

    # COMPLETED — shouldn't normally use crystal, but allow
    return CRYSTAL_ENTER_DIRECT


# ======================================================================
# Consumable restrictions
# ======================================================================
#
# Source: TOARaidArea.eat() lines 437-443,
#         TOARaidArea.drink() lines 445-454.

def can_eat(raid):
    """Can the player eat food in this raid?

    Returns (allowed, message_if_blocked).
    Source: TOARaidArea.eat() lines 437-443.
    """
    if raid.on_a_diet:
        return False, ("You've been prevented from consuming food "
                       "within the Tombs of Amascut")
    return True, ""


def can_drink_hp_potion(raid):
    """Can the player drink an HP-restoring potion?

    Returns (allowed, message_if_blocked).
    The caller must check whether the specific potion boosts HP.
    Source: TOARaidArea.drink() lines 445-454.
    """
    if raid.dehydration_active:
        return False, ("You've been prevented from drinking this "
                       "potion within the Tombs of Amascut")
    return True, ""


# ======================================================================
# Teleport permission
# ======================================================================
#
# Source: TOARaidArea.canTeleport() lines 428-434.

def can_teleport(is_ghost):
    """Can the player teleport?

    Returns (allowed, message_if_blocked).
    """
    if is_ghost:
        return False, "A mysterious force prevents you from doing that."
    return True, ""


# ======================================================================
# Logout processing
# ======================================================================
#
# Source: TOARaidArea.onLogout() lines 271-283.

def process_logout(raid, room, username, is_inside_challenge):
    """Process a player logging out during a raid.

    Mutates raid state if the player should count as dead.

    Returns a LogoutInfo with data the controller needs.

    Source: TOARaidArea.onLogout() lines 271-283.
    """
    should_die = (room.stage == EncounterStage.STARTED and
                  is_inside_challenge)

    if should_die:
        player_state = raid.get_player(username)
        player_state.individual_deaths += 1
        raid.total_deaths += 1

    announce_msg = None
    if should_die:
        announce_msg = (f"<col=ff0000>{username}</col> has logged "
                        f"out. Total deaths: "
                        f"<col=ff0000>{raid.total_deaths}</col>.")

    return LogoutInfo(
        username=username,
        should_die=should_die,
        spawn=randomized_spawn(room.room_key) if should_die
              else None,
        announce_msg=announce_msg,
        encounter_room=room.room_key,
        was_in_challenge=is_inside_challenge,
        unlimited_wipes=(raid.permitted_deaths == -1),
    )


class LogoutInfo:
    """Data returned by process_logout() for the controller."""
    __slots__ = ("username", "should_die", "spawn", "announce_msg",
                 "encounter_room", "was_in_challenge",
                 "unlimited_wipes")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# ======================================================================
# Path completion
# ======================================================================
#
# Source: TOARaidParty.pathsCompleted, boss_levels, pathType.

def mark_path_cleared(raid, room_key):
    """Mark a path as cleared when its boss dies.

    Returns the path index, or None if the room isn't a boss room.
    """
    path_index = ROOM_TO_PATH.get(room_key)
    if path_index is None:
        return None
    raid.paths_cleared.add(path_index)
    return path_index


# ======================================================================
# Player leave (non-logout)
# ======================================================================
#
# Source: TOARaidArea.leave() lines 104-140,
#         TOARaidParty.leave() lines 138-165.

def process_leave(raid, username):
    """Process a player voluntarily leaving the raid.

    Mutates raid state: removes from original players, clears
    player state.

    Source: TOARaidParty.leave() lines 138-165.
    """
    if username in raid.original_players:
        raid.original_players.remove(username)
    ps = raid.player_states.pop(username, None)
    if ps is not None:
        ps.is_ghost = False


# ======================================================================
# Un-ghost a player
# ======================================================================

def unghost_player(raid, username):
    """Clear ghost state for a player (room complete or wipe reset).

    Source: TOARaidArea.completeRoom() / checkRoomReset().
    """
    ps = raid.player_states.get(username)
    if ps is not None:
        ps.is_ghost = False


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


def push_damage(base, damage_factor, is_scream=True):
    """Compute push damage.

    Push damage always hits (no accuracy roll).
    Result is random(scaled_base, scaled_base + 10).

    Args:
        base: 20 for scream push, 8 for wave push.
        damage_factor: from compute_scaling_factors().
        is_scream: True for roar, False for wave.

    Source: Zebak.pushPlayer() damage calc.
    """
    from content.bosses.toa.toa_scaling import get_max_hit
    import random as _rand
    scaled = get_max_hit(base, damage_factor)
    return _rand.randint(scaled, scaled + 10)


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


# ======================================================================
# Complete-room per-player effects checklist
# ======================================================================
#
# These are the per-player effects the controller must perform on
# room completion.  Provided as a list so the controller can iterate.
#
# Source: TOARaidArea.completeRoom() player loop, lines 309-349.

def complete_room_player_effects(info, is_ghost, is_inside_challenge):
    """Determine what effects the controller must apply to one
    player on room completion.

    Args:
        info: CompleteInfo from complete_room().
        is_ghost: player is currently a ghost.
        is_inside_challenge: player is inside the challenge area.

    Returns a dict of flags the controller checks.
    """
    return {
        "close_hp_hud": True,
        "clear_hits": True,
        "reset_camera": True,
        "block_hits": GRACE_ROOM_COMPLETE,

        # Music: main hall track (or reward room if final).
        "unlock_music": ENCOUNTER_MUSIC.get(
            "tomb" if info.is_final else "nexus", ""),

        # Puzzle → jingle only.  Boss → full player reset.
        "play_jingle": JINGLE_PUZZLE_COMPLETE if info.is_puzzle
                       else None,
        "reset_player": not info.is_puzzle,

        # Un-ghost: transform(-1), reopen equipment + inventory tabs.
        "unghost": is_ghost,

        # Teleport players outside challenge area to spawn.
        "teleport_to_spawn": not is_inside_challenge,
        "spawn_coord": CHALLENGE_SPAWNS.get(info.room_key),

        # Remove ToA items on final completion.
        "remove_toa_items": info.is_final,
    }


# ======================================================================
# Osmumten NPC spawning
# ======================================================================
#
# Source: TOARaidArea.spawnTeleportNPC() lines 367-372.

def osmumten_spawn_data(room_key):
    """Get Osmumten NPC spawn data for post-boss-kill.

    Returns (npc_id, x, z, facing) or None if no Osmumten for
    this room.
    """
    loc = OSMUMTEN_LOCATIONS.get(room_key)
    if loc is None:
        return None
    facing = osmumten_facing(room_key)
    return (OSMUMTEN_NPC_ID, loc[0], loc[1], facing)
