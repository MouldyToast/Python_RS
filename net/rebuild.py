"""Active rebuild packet bindings. World owners supply coordinates and zone copies."""
from api.cache.cache_store import U32
from net import rebuild_r243 as codec
from net.protocol_defs_r243 import ServerProt


def rebuild_login(player_index, coord_x, coord_z, level=0, world_area=0, registry=None):
    return ServerProt.REBUILD_NORMAL_V3, codec.encode_rebuild_login_v2(
        player_index, coord_x, coord_z, level, world_area, registry)


def rebuild_normal(coord_x, coord_z, world_area=0):
    return ServerProt.REBUILD_NORMAL_V3, codec.encode_rebuild_normal_v3(coord_x, coord_z, world_area)


def rebuild_region(coord_x, coord_z, zone_lookup, *, reload=True):
    return ServerProt.REBUILD_REGION_V2, codec.encode_rebuild_region_v2(
        coord_x, coord_z, zone_lookup, reload=reload)


# Deck payloads are prepared once per boat and reused across observers.
world_entity_payload = codec.encode_rebuild_worldentity_v2


def rebuild_world_entity(payload):
    return ServerProt.REBUILD_WORLDENTITY_V2, payload


def rebuild_world_entity_scene(payload, npc_payload):
    """Refresh an existing entity view's template and entity-local NPCs."""
    return [
        (ServerProt.SET_NPC_UPDATE_ORIGIN, b"\x00\x00", "NPC_ORIGIN_ENTITY"),
        (*rebuild_world_entity(payload), "REBUILD_WORLDENTITY"),
        (ServerProt.NPC_INFO_LARGE_V6, npc_payload, "BOAT_HP_NPC"),
    ]


npc_build_base = codec.npc_build_base


def decode_login(opcode, payload):
    if opcode != ServerProt.REBUILD_NORMAL_V3[0] or len(payload) != codec.LOGIN_GPI_SIZE + 6:
        raise ConnectionError("Expected REBUILD_NORMAL_V3 after login")
    packed = U32.unpack_from(payload)[0] >> 2
    position = (packed >> 14) & 0x3fff, packed & 0x3fff, packed >> 28
    return position, npc_build_base(payload)
