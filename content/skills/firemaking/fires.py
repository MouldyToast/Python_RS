from engine.game.ground_obj import get_ground_objs


def place_fire(server, x, z, level, loc_id, shape, angle, duration, ashes_id):
    def drop_ashes(viewers):
        get_ground_objs().spawn_and_send(
            list(viewers.values()) if viewers else None,
            ashes_id, 1, x, z, level=level, despawn_ticks=200, tick=server.tick,
        )

    server.loc_world.place_loc(x, z, level, loc_id, shape, angle, duration=duration, on_despawn=drop_ashes)
