from functools import partial

from api.instances.world_entity_scene import WorldEntityScene
from api.sailing import boat_scene
from api.sailing.boarding import attach_deck, despawn_moored_boat, reattach_moored_boat
from api.sailing.boat import BoatState
from api.sailing.boat_collision import BoatHull
from api.sailing.boat_manager import BoatRecord, register_live_boat
from net.npc_codecs import encode_npc_info_we_add
from net.worldentity_info import seed_tracker


def enter_owner_deck(session, boat_type, dock, facilities, *, slot, acceleration, base_speed,
                     world_entity_types, pose=None, restoring=False, starter=False):
    if not restoring and getattr(session, "sailing_moored_slot", None) == slot:
        moored = reattach_moored_boat(session, dock, pose)
        if moored is not None:
            moored.state.acceleration = acceleration
            moored.state.max_speed = base_speed
            return moored

    fine_x, fine_z, angle = pose or boat_scene.dock_pose(dock, boat_type)
    center = fine_x >> 7, fine_z >> 7
    rebuild_root = not restoring or center != (session.build_center_x, session.build_center_z)
    player_info = session.player_info_state
    with boat_scene.pending_deck(boat_type) as region:
        scene = WorldEntityScene.resolve(boat_type.we_type_id, boat_type.subscene_size, world_entity_types)
        index = boat_scene.next_we_index()
        state = BoatState(index, fine_x, fine_z, dock.level, angle, base_speed, acceleration,
                          BoatHull.from_world_entity(scene.definition))
        info = scene.local_add(index, fine_x, fine_z, dock.level, angle, *center)
        rebuild = scene.rebuild(region, boat_scene.make_zone_lookup(boat_type, region))
        x, z, _ = boat_type.hp_npc_pos
        npc = encode_npc_info_we_add(boat_type.hp_npc_index, boat_type.hp_npc_id, x, z)
        locs = boat_scene.place_deck_locs(session, region, boat_type, slot, facilities, starter=starter)
        snapshot = partial(boat_scene.build_deck_loc_packets, region, boat_type.sail, locs)
        record = BoatRecord(index, state, session, region, scene.type_id, scene.size_x, scene.size_z,
                            rebuild, npc, snapshot, scene=scene)
        pending = info, rebuild, index, npc, record.deck_snapshot()
        register_live_boat(record)

    despawn_moored_boat(session)
    attach_deck(session, record, steering=state)
    if rebuild_root:
        session.build_center_x, session.build_center_z = center
        session.pending_root_rebuild = center
    player_info._we_pending = pending
    seed_tracker(session, index, fine_x, fine_z, dock.level, angle)
    return record
