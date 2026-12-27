"""Construction and visibility of actor projectiles."""

from engine.game.proj_types import ProjAnim


def centre_of(actor, level):
    offset = (max(1, getattr(actor, "size", 1)) - 1) // 2
    return level, actor.cur_x + offset, actor.cur_z + offset


def tile_distance(x, z, other_x, other_z):
    return max(abs(x - other_x), abs(z - other_z))


def create_projectile(source, target, cfg, *, spotanim, end_time, source_index=0):
    """Build an actor projectile in revision-243 packet units. Players fire from a fixed tile."""
    start = centre_of(source, getattr(source, "cur_level", target.level))
    end = centre_of(target, target.level)
    if end_time <= cfg.delay + 1:
        end_time = cfg.delay + 5 + 5 * tile_distance(*start[1:], *end[1:])
    return ProjAnim.from_type(
        cfg, spotanim=spotanim, end_time=end_time, source_index=source_index,
        target_index=target.index + 1, start_coord=start, end_coord=end,
    )


def visible_to(observer, projectile, target):
    """Ordinary-scene projectile visibility follows both ends of the shot."""
    level, x, z = projectile.start_coord
    return (
        observer.cur_level == level == getattr(target, "cur_level", getattr(target, "level", projectile.end_coord[0]))
        and tile_distance(observer.cur_x, observer.cur_z, x, z) <= 15
        and tile_distance(observer.cur_x, observer.cur_z, target.cur_x, target.cur_z) <= 15
    )
