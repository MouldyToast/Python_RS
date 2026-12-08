"""Projectile timing for ordinary player ranged attacks."""

from api.combat.ranged.ranged_data import AMMUNITION, ammunition_base_id
from engine.game.projectile import create_projectile
from engine.game.proj_types import ProjAnim, proj_end_time, proj_hit_delay


def start_graphic(ammo_id, launch):
    ammunition = AMMUNITION.get(ammunition_base_id(ammo_id))
    if ammunition is not None and ammunition.double_launch_graphic is not None:
        return ammunition.double_launch_graphic
    return launch


def edge_distance(source, target):
    size = max(1, target.size)
    dx = max(0, target.cur_x - source.cur_x, source.cur_x - (target.cur_x + size - 1))
    dz = max(0, target.cur_z - source.cur_z, source.cur_z - (target.cur_z + size - 1))
    return max(dx, dz)


def ranged_launches(source, target, profiles, travel, distance, hit_distance, *,
                    legacy_projectile=None, pipe_special=False):
    """Yield flight packets and their hit delays, including NPC processing."""
    if profiles and not pipe_special:
        for profile in profiles:
            landing_ticks = profile.hit_delay(hit_distance)
            yield create_projectile(
                source, target, profile.projectile, spotanim=travel,
                end_time=profile.projectile_end(distance, landing_ticks),
            ), landing_ticks + 1
        return

    if pipe_special:
        profile = profiles[0]
        cfg = profile.projectile._replace(start_height=160, end_height=140, delay=40)
        end_time = 60
        hit_delay = profile.hit_delay(hit_distance) + 1
    else:
        cfg = legacy_projectile
        end_time = proj_end_time(cfg, distance)
        hit_delay = proj_hit_delay(end_time)
    yield ProjAnim.from_type(
        cfg, spotanim=travel, end_time=end_time, source_index=-(source.player_index + 1),
        target_index=target.index + 1,
        start_coord=(target.level, source.cur_x, source.cur_z),
        end_coord=(target.level, target.cur_x, target.cur_z),
    ), hit_delay
