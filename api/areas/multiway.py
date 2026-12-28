"""Live combat checks use instance settings or static multiway polygons."""

MULTIWAY_INDICATOR_VARBIT = 4605


def in_multiway(session):
    """True when the PLAYER stands in a multiway area.

    rsmod Player.mapMultiway — consulted by the player-side
    single-combat gates and the AoE spread rule."""
    from api.instances.instance_region import in_instance_area
    if area := getattr(session, "private_area", None):
        return area.spec.multiway
    if in_instance_area(session.cur_x):
        from api.instances.instance_manager import \
            in_multiway as _inst_multiway
        return _inst_multiway(session)
    from engine.game.multiway_areas import in_multiway_area
    return in_multiway_area(session.cur_x, session.cur_z,
                            session.cur_level)


def npc_in_multiway(npc, session):
    """True when the NPC stands in a multiway area.

    rsmod Npc.mapMultiway — the NvP gate checks the NPC's own coords,
    not the player's (they can differ on a boundary tile).  Instanced
    NPCs (x >= 6400) fall back to the attacked player's instance flag:
    both actors share the instance, and the region manager has no
    npc -> session reverse lookup worth adding for this."""
    from api.instances.instance_region import in_instance_area
    if area := getattr(npc, "private_area", None):
        return area.spec.multiway
    if in_instance_area(npc.cur_x):
        from api.instances.instance_manager import \
            in_multiway as _inst_multiway
        return _inst_multiway(session)
    from engine.game.multiway_areas import in_multiway_area
    return in_multiway_area(npc.cur_x, npc.cur_z, npc.level)
