from net.session_output import send as send_packet
import logging

from net.rebuild import rebuild_login, rebuild_normal, rebuild_region
from api.instances.instance_region import in_instance_area, get_region_manager

logger = logging.getLogger("rsprox.buildarea")


def root_position(session):
    """Use the boat anchor for the root scene while player coordinates are deck-local."""
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        return ride[1], ride[2], ride[3]
    return session.cur_x, session.cur_z, session.cur_level


def reset_visible_zones(session):
    """A delivered root rebuild wipes client scenery, even in overlapping zones."""
    session.visible_zone_keys.clear()
    session.last_processed_zone = None


def scene_rebuild_for(area, was_instance, changed, *, copied=False):
    """TSPS sceneRebuildFor. Plain private membership does not request a palette."""
    if not changed:
        return None
    if copied or (area is not None and area.identity_regions):
        return "region"
    if area is None or was_instance:
        return "normal"
    return None


class PlayerBuildAreaProcessor:
    def __init__(self, map_loader):
        self.map_loader = map_loader

    async def initialize(self, session, x, z, level, registry):
        packet = rebuild_login(player_index=session.player_index, coord_x=x,
                               coord_z=z, level=level, world_area=0, registry=registry)
        send_packet(session, *packet, "REBUILD_LOGIN")
        await session.writer.drain()
        session.rebuild_sent = True
        session.spawn_x = session.cur_x = session.build_center_x = x
        session.spawn_z = session.cur_z = session.build_center_z = z
        session.cur_level = level
        session._collision_ref = self.map_loader.collision
        session._loc_types_ref = self.map_loader._ensure_loc_types()

    def process(self, session):
        # --- World entity ride: root build area is frozen ---
        # While aboard a world entity the player's coords are instance
        # coords, but the client's ROOT build area must stay anchored at
        # the entity's root-world position (the dock). The capture
        # (login.txt Tick 12) sends NO rebuild at boarding — the raft
        # renders through REBUILD_WORLDENTITY_V2 alone. Rebuilding here
        # is what produced the second boat in the void.
        if getattr(session, "worldentity_ride", None) is not None:
            return
        area = getattr(session, "private_area", None)
        x, z = session.cur_x, session.cur_z
        base = ((session.build_center_x >> 3) - 6) << 3, ((session.build_center_z >> 3) - 6) << 3
        pin = area.pinned_base if area else None
        if callable(pin):
            pin = pin(x, z)
        version = area.scene_version if area else 0
        # A house owns a fixed 13-zone scene. A reused slot still has a new
        # allocation id after a committed edit, even at the same player tile.
        house = getattr(session, "poh_active", None)
        in_house = area is None and house and house.region.contains(x, z)
        if in_house:
            pin = house.region.base_x, house.region.base_z
            version = house.region.uid
        previous, old_version, was_instance, pinned = getattr(session, "root_scene", (None, 0, False, False))
        outside = not (16 <= x - base[0] < 88 and 16 <= z - base[1] < 88)
        moved = base != pin if pin else outside
        changed = moved or previous is not area or old_version != version
        if not changed and pinned == (pin is not None):
            return

        # Houses and diagnostic slots still own their zone map.
        manager = get_region_manager() if area is None and in_instance_area(x) else None
        kind = scene_rebuild_for(area, was_instance, changed, copied=manager is not None)
        # Revision 243 derives NPC and zone offsets from the last delivered base.
        # A distant teleport into plain terrain still needs a new ordinary base.
        if kind is None and (moved or pinned != (pin is not None)):
            kind = "normal"
        if kind:
            if pin:
                offset = 52 if in_house else 48
                x, z = pin[0] + offset, pin[1] + offset
            if kind == "region":
                if manager is not None:
                    lookup = manager.zone_copy_at
                else:
                    def lookup(zx, zz, level):
                        if ((zx >> 3) << 8 | (zz >> 3)) in area.identity_regions:
                            return zx, zz, level, 0
                        return None
                rebuild = rebuild_region(x, z, lookup)
                context = "REBUILD_REGION_DYNAMIC"
            else:
                rebuild = rebuild_normal(x, z)
                context = "REBUILD_REGION"
            send_packet(session, *rebuild, context)
            session.build_center_x, session.build_center_z = x, z
            reset_visible_zones(session)
            if (state := getattr(session, "npc_info_state", None)) is not None:
                state.reset()
        session.root_scene = area, version, kind == "region", pin is not None
