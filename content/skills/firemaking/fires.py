from engine.game.ground_obj import get_ground_objs


def place_fire(server, x, z, level, loc_id, shape, angle, duration, ashes_id, *, area=None):
    def drop_ashes(_viewers):
        get_ground_objs().add(
            ashes_id, 1, x, z, level=level, despawn_ticks=200, tick=server.tick, area=area,
        )

    world = area.loc_world if area else server.loc_world
    world.place_loc(x, z, level, loc_id, shape, angle, duration=duration, on_despawn=drop_ashes)
