from content.bosses.toa import toa_mechanics
from content.bosses.toa.toa_scaling import EncounterStage


OSMUMTEN = 11690
SPAWNS = (
    (OSMUMTEN, 3808, 5158),
    (11750, 3807, 5153),
    (11746, 3792, 5152),
    (11747, 3820, 5152),
)
ACTIVE_FORMS = (11751, 11748, 11749)
NORTH, WEST, EAST = 1, 3, 4


def build(manager, instance):
    raid = instance.toa_raid
    previous = raid.game_state.pop("wardens1", ())
    for actor in previous:
        manager.npcs.remove(instance, actor)

    room = raid.room_states["wardens1"]

    def valid():
        return (instance.toa_raid is raid and raid.room_states.get(raid.current_room) is room
                and room.stage == EncounterStage.NOT_STARTED and not raid.tombs_failure)

    def ready(actors):
        ghost, _, elidinis, tumeken = actors
        ghost.last_direction = NORTH
        elidinis.last_direction = EAST
        tumeken.last_direction = WEST
        for actor in actors:
            actor.movement_locked = True
        raid.game_state["wardens1"] = actors

    manager.spawn_room_npcs(instance, SPAWNS, ready, valid=valid)


def interact(manager, instance, player, npc, begin, start_challenge):
    raid = instance.toa_raid
    actors = raid.game_state.get("wardens1")
    if raid.current_room != "wardens1" or not actors or actors[0] is not npc:
        return
    room = raid.room_states["wardens1"]
    if room.stage != EncounterStage.NOT_STARTED:
        return
    if not manager.npcs.live_group(instance, actors):
        build(manager, instance)
        return
    if not begin:
        manager._mes(player, "Osmumten is ready. Select 'Begin' to start the challenge.")
        return
    if not toa_mechanics.in_challenge(instance, room, player):
        manager._mes(player, "You need to be inside the challenge area to begin.")
        return
    start_challenge(instance, room)


def activate(manager, instance, world):
    ghost, *combatants = instance.toa_raid.game_state["wardens1"]
    for actor, form in zip(combatants, ACTIVE_FORMS, strict=True):
        world.change_type(actor, form)
    ghost.anim_id = 5546
    manager.schedule_in_region(instance, 2, lambda: manager.npcs.remove(instance, ghost))
