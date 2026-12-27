"""Per-fight timing and personal bests for private instances."""

from api.instances.instance_settings import (
    INSTANCE_KILL_TIMER_MAX_PLAYERS, INSTANCE_KILL_TIMER_MAX_TICKS, INSTANCE_TICKS_PER_MINUTE,
)


def format_duration(ticks):
    total_seconds = ticks * 60 // INSTANCE_TICKS_PER_MINUTE
    minutes, seconds = divmod(total_seconds, 60)
    if minutes > 0:
        return (f"{minutes} minute{'' if minutes == 1 else 's'} and "
                f"{seconds} second{'' if seconds == 1 else 's'}")
    return f"{seconds} second{'' if seconds == 1 else 's'}"


def tracks_kill_time(session):
    return (not session.is_server_owned and session.spec.record_kill_time
            and session.spec.max_players <= INSTANCE_KILL_TIMER_MAX_PLAYERS)


def start(session, npc, tick):
    if session.spec.counts_as_boss(npc) and tracks_kill_time(session):
        session.boss_fight_start_tick = tick


def complete(session, npc, tick, players, bests, mes):
    if not tracks_kill_time(session):
        return
    # Natural returns reuse the NPC without going through InstanceNpcs.spawn.
    start_tick = session.boss_fight_start_tick
    session.boss_fight_start_tick = None
    if start_tick is None and session.spec.respawn_npcs:
        start_tick = npc.respawn_tick
    if start_tick is None:
        return
    damage = session.damage_contributions
    try:
        for player in players:
            if damage.damage_by_player(player.username) > 0:
                mes(player, report(bests, player.username.lower(), session.key, tick - start_tick))
    finally:
        damage.clear()


def report(bests, username, key, ticks):
    duration = format_duration(ticks)
    if ticks > INSTANCE_KILL_TIMER_MAX_TICKS:
        return (f"<col=ff0000>Your kill time of {duration} was "
                "too long to record a personal best.</col>")
    best = bests.get((username, key))
    if best is None or ticks < best:
        bests[username, key] = ticks
        return f"<col=008000>Kill time: {duration} - a new personal best!</col>"
    return f"Kill time: {duration}. Your personal best remains {format_duration(best)}."
