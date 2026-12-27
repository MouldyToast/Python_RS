"""TSPS active regions. Visibility still uses the live eight-tile zone index."""


def mark_pending(npc):
    """Recheck a new route, timer or combat action even outside the previous turn."""
    world = getattr(npc, "_world", None)
    if world is not None:
        world._pending_npcs[npc.index] = npc.life_id


def mark_update(npc):
    """One-shot writes need cleanup even when the NPC gets no mechanics turn."""
    world = getattr(npc, "_world", None)
    if world is not None:
        world._changed_npcs[npc.index] = npc.life_id


def has_pending_work(npc, tick):
    # aggressive_combat is ownership history, not an outstanding retaliation.
    return (npc.dead or npc.target_index is not None or npc.escaping
            or bool(npc.retaliate_queue) or npc.route_destination is not None
            or npc.targeting is not None or npc.attack_effect is not None
            or npc.action_delay > tick or npc.frozen_until > tick
            or npc.dark_lure_until > tick or tick - npc.last_targeted_tick <= 2
            or npc.hp < npc.max_hp or bool(npc.levels))


def _mark_regions(regions, x, z, level, radius=64):
    for rx in range((x - radius) >> 6, ((x + radius) >> 6) + 1):
        for rz in range((z - radius) >> 6, ((z + radius) >> 6) + 1):
            regions.add((rx, rz, level))


def _deck_indices(world, deck):
    # Instance allocations start partway through a map square. Include both
    # boundary buckets, then exclude actors outside the actual deck.
    for x in range(deck.base_x >> 6, ((deck.base_x + deck.width_tiles - 1) >> 6) + 1):
        for z in range(deck.base_z >> 6, ((deck.base_z + deck.length_tiles - 1) >> 6) + 1):
            for level in range(4):
                for index in world._region_index.get((x, z, level), ()):
                    npc = world.npcs[index]
                    if deck.contains(npc.cur_x, npc.cur_z):
                        yield index


def active_indices(world, players):
    from engine.world import current_world
    from api.sailing.boat_manager import live_boats
    from engine.process.player_build_area_processor import root_position

    regions = set()
    private = {}
    indices = set()
    for player in players:
        # A queued disconnect retains its slot until the logout phase.
        if not player.logged_in and getattr(player, "_logout_reason", None) is None:
            continue
        distance = getattr(getattr(player, "npc_info_state", None), "render_distance", 0)
        area = getattr(player, "private_area", None)
        if area is None:
            _mark_regions(regions, *root_position(player), max(64, distance))
        else:
            _mark_regions(private.setdefault(area, set()), *root_position(player), max(64, distance))
        if getattr(player, "worldentity_ride", None) is not None:
            _mark_regions(regions, player.cur_x, player.cur_z, player.cur_level)
        target = getattr(getattr(player, "_pet", None), "target", None)
        if target is not None and (pet := target.resolve(world)) is not None:
            indices.add(pet.index)

    for key in regions:
        indices.update(world._region_index.get(key, ()))
    for area, keys in private.items():
        for key in keys:
            indices.update(world._region_index.get((*key, area), ()))
    for boat in live_boats():
        state = boat.state
        if (state.fine_x >> 13, state.fine_z >> 13, state.level) in regions:
            indices.update(_deck_indices(world, boat.region))
    for npc in current_world().encounters.active_npcs():
        if world.get(npc.index) is npc:
            indices.add(npc.index)
    return indices
