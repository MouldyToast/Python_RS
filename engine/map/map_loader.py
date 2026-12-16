# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt
# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/map/tile/MapTileDecoder.kt
# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/map/loc/MapLocListDecoder.kt
"""Load revision 243 terrain, scenery placements and server types for one world."""
import logging
import struct

from api.cache.cache_store import (
    ArchiveIndex, decompress, split_group_files,
    read_short_smart, read_incr_short_smart,
)
from engine.game.area.area_index import AreaIndex
from engine.game.loc.loc_info import LocInfo
from engine.game.map.loc_zone_storage import LocZoneStorage
from engine.map.area.map_area_definitions import MapAreaDefinitions
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.terrain_water import is_water_overlay_id
from engine.routefinder.collision_flags import (
    TILE_BLOCK_MAP_SQUARE, TILE_LINK_BELOW, TILE_REMOVE_ROOFS, TILE_COLOURED,
    BLOCK_WALK, ROOF,
    MAP_SQUARE_SIZE, LEVEL_COUNT,
)
from engine.routefinder.collision_map import CollisionFlagMap
from engine.game.map.collision.collision_flag_map_extensions import add_loc
from engine.game.step_validator import can_travel
from engine.routefinder.route_finding import find_route
from or_cache.codec.osrs.impl.object_server_codec import ObjectServerCodec
from or_cache.types.object_server_type import ObjectServerType

logger = logging.getLogger("rsprox.maploader")


# ============================================================================
# Terrain tile decoder — ported from rsmod MapTileDecoder.kt
# ============================================================================

def decode_terrain(data, *, water_tiles=None):
    """
    Decode an m{rx}_{rz} terrain file.
    Returns a bytearray of size LEVEL_COUNT * 64 * 64 with tile flags.
    Index: (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)

    Opcodes are 2-byte unsigned shorts (confirmed by raw cache data:
    0081=underlay, 0001=height, etc.). Overlay IDs are also 2-byte shorts.
    If supplied, water_tiles receives the ground-plane water bitset.
    """
    tiles = bytearray(LEVEL_COUNT * MAP_SQUARE_SIZE * MAP_SQUARE_SIZE)
    pos = 0
    for level in range(LEVEL_COUNT):
        for x in range(MAP_SQUARE_SIZE):
            for z in range(MAP_SQUARE_SIZE):
                overlay_id = 0
                while pos + 1 < len(data):
                    opcode = struct.unpack_from(">H", data, pos)[0]
                    pos += 2
                    if opcode == 0:
                        break
                    elif opcode == 1:
                        pos += 1  # height byte
                        break
                    elif opcode <= 49:
                        # overlay ID: signed short
                        overlay_id = struct.unpack_from(">h", data, pos)[0]
                        pos += 2
                        if overlay_id != 0:
                            idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                            tiles[idx] |= TILE_COLOURED
                    elif opcode <= 81:
                        rule = opcode - 49
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        if rule & TILE_BLOCK_MAP_SQUARE:
                            tiles[idx] |= TILE_BLOCK_MAP_SQUARE
                        if rule & TILE_LINK_BELOW:
                            tiles[idx] |= TILE_LINK_BELOW
                        if rule & TILE_REMOVE_ROOFS:
                            tiles[idx] |= TILE_REMOVE_ROOFS
                    else:
                        # underlay: id = opcode - 81 (always > 0)
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        tiles[idx] |= TILE_COLOURED
                if level == 0 and water_tiles is not None and is_water_overlay_id(overlay_id):
                    idx = (x << 6) | z
                    water_tiles[idx >> 3] |= 1 << (idx & 7)
    return tiles


def _tile_at(tiles, x, z, level):
    """Get tile flags from the terrain tile array."""
    idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
    return tiles[idx]


def _bridge_level(tiles, x, z, level):
    # The flag on plane one governs the entire column, including the filler below it.
    return level - int(bool(_tile_at(tiles, x, z, 1) & TILE_LINK_BELOW))


# ============================================================================
# Loc list decoder — ported from rsmod MapLocListDecoder.kt
# ============================================================================

def decode_locs(data):
    """
    Decode the plain loc file after group decompression and splitting.
    Returns list of (loc_id, local_x, local_z, level, shape, angle).
    """
    locs = []
    pos = 0
    curr_loc_id = -1

    while pos < len(data):
        offset, pos = read_incr_short_smart(data, pos)
        if offset == 0:
            break
        curr_loc_id += offset

        local_coords = 0
        while pos < len(data):
            diff, pos = read_short_smart(data, pos)
            if diff == 0:
                break
            local_coords += diff - 1

            attribs = data[pos]; pos += 1
            shape = attribs >> 2
            angle = attribs & 0x3
            local_x, local_z, level = MapSquareGrid(local_coords)
            locs.append((curr_loc_id, local_x, local_z, level, shape, angle))

    return locs


def load_loc_types(cache, selectors=None, *, custom=None) -> dict[int, ObjectServerType]:
    """
    Load all LocType configs from cache archive 2, group 6.
    Returns {loc_id: decoded loc fields}.
    """
    ARCHIVE_CONFIG = 2
    GROUP_LOC = 6

    index = ArchiveIndex.parse(cache, ARCHIVE_CONFIG)
    file_ids = index.group_file_ids.get(GROUP_LOC, [])
    if not file_ids:
        logger.warning("No loc type files found in archive 2 group 6")
        return {}

    raw = cache.read_group(ARCHIVE_CONFIG, GROUP_LOC)
    if raw is None:
        logger.warning("Failed to read loc type group from cache")
        return {}

    data = decompress(raw)
    if data is None:
        logger.warning("Failed to decompress loc type group")
        return {}

    files = split_group_files(data, file_ids)
    logger.info(f"Splitting loc type group: {len(files)} files from {len(file_ids)} IDs")

    codec = ObjectServerCodec(custom)
    loc_types = {}
    for file_id, file_data in files.items():
        if file_data:
            loc = codec.decode(file_id, file_data)
            loc_types[file_id] = loc
            if selectors is not None and loc.transforms is not None:
                if loc.multi_var_bit != -1:
                    selectors[0].add(loc.multi_var_bit)
                elif loc.multi_varp != -1:
                    selectors[1].add(loc.multi_varp)

    logger.info(f"Loaded {len(loc_types)} loc type configs")
    return loc_types


# ============================================================================
# GameMapLoader — orchestrator
# ============================================================================

class GameMapLoader:
    """
    Loads terrain and loc data from cache to build the collision map.
    Follows rsmod GameMapDecoder.decodeAll() pattern.
    """

    def __init__(self, cache, *, collision=None, loc_zones=None, custom_locs=None):
        self._cache = cache
        self._maps_index = ArchiveIndex.parse(cache, 5)  # archive 5 = MAPS
        self._custom_locs = custom_locs
        self._loc_types = None  # lazy load
        self._scenery_selectors = set(), set()
        self._loaded_squares = set()
        self._water_tiles = {}
        self.collision = collision if collision is not None else CollisionFlagMap()
        self.loc_zones = loc_zones if loc_zones is not None else LocZoneStorage()
        # Exact-id placement index for legacy content and region copies.
        self.loc_angles = {}
        self._loc_keys_by_square = {}
        # NPC spawns decoded from mapsquare FILE 2, consumed by
        # NpcWorld.sync_spawns(): [(square_key, npc_id, x, z, level)]
        self.npc_spawns = []
        logger.info(
            f"Maps index: {len(self._maps_index.group_file_ids)} groups, "
            f"has_names={'yes' if self._maps_index.name_to_group else 'no'}"
        )

    @staticmethod
    def put_areas(index: AreaIndex, definitions) -> None:
        for square, areas in definitions:
            MapAreaDefinitions.put_areas(index, square, areas)

    def _ensure_loc_types(self):
        if self._loc_types is None:
            self._loc_types = load_loc_types(
                self._cache, self._scenery_selectors, custom=self._custom_locs,
            )
        return self._loc_types

    @property
    def scenery_selectors(self):
        self._ensure_loc_types()
        varbits, varps = self._scenery_selectors
        return sorted(varbits), sorted(varps)

    def get_loc_type(self, loc_id: int) -> ObjectServerType | None:
        types = self._ensure_loc_types()
        return types.get(loc_id)

    def load_square(self, mx, mz):
        """
        Load a single mapsquare (mx, mz) — terrain + locs.
        mx/mz are mapsquare coordinates (region_x, region_z).

        Archive 5 layout (revision 243, cache 2796, unnamed groups):
          Group ID = (mx << 8) | mz
          File 0 = terrain, File 1 = locs
          (File 2 exists but is NOT NPC spawns — the Jagex cache carries
           no spawn data; rsmod packs its own from npcs.toml configs.)
        """
        if not (0 <= mx <= MapSquareKey.X_BIT_MASK and 0 <= mz <= MapSquareKey.Z_BIT_MASK):
            return
        key = MapSquareKey.from_coords(mx, mz)
        if key in self._loaded_squares:
            return
        self._loaded_squares.add(key)

        ms_id = key.id
        base = key.to_coords(0)

        # Read the entire mapsquare group
        raw = self._cache.read_group(5, ms_id)
        if raw is None:
            return

        data = decompress(raw)
        if data is None:
            logger.info(f"Failed to load mapsquare ({mx},{mz}) group={ms_id} raw={'NONE' if raw is None else f'{len(raw)}B'}")
            return

        # Split multi-file group into individual files
        file_ids = self._maps_index.group_file_ids.get(ms_id, [0])
        files = split_group_files(data, file_ids)

        # --- File 0: Terrain ---
        tiles = None
        terrain_data = files.get(0)
        if terrain_data is not None and len(terrain_data) < LEVEL_COUNT * MAP_SQUARE_SIZE ** 2 * 2:
            logger.debug("Ignoring non-terrain archive 5 group %s", ms_id)
            return
        if terrain_data:
            water_tiles = bytearray(MAP_SQUARE_SIZE * MAP_SQUARE_SIZE // 8)
            tiles = decode_terrain(terrain_data, water_tiles=water_tiles)
            if any(water_tiles):
                self._water_tiles[mx, mz] = water_tiles
            n = self._apply_terrain(base.x, base.z, tiles)
            logger.debug(f"Terrain ({mx},{mz}): {len(terrain_data)}B, {n} tiles applied")

        # --- File 1: Locs ---
        loc_data = files.get(1)
        if loc_data and len(loc_data) > 1 and tiles is not None:
            locs = decode_locs(loc_data)
            n = self._apply_locs(key, tiles, locs)
            logger.debug(f"Locs ({mx},{mz}): {len(loc_data)}B, {len(locs)} locs, {n} applied")

        # (File 2 intentionally ignored — it is not NPC spawn data.
        #  Spawns load from npc_spawns.json; see extract_rsmod_spawns.py.)

    def is_water(self, x, z, level):
        if level != 0:
            return False
        water_tiles = self._water_tiles.get((x >> 6, z >> 6))
        if water_tiles is None:
            return False
        idx = ((x & 63) << 6) | (z & 63)
        return bool(water_tiles[idx >> 3] & (1 << (idx & 7)))

    def _apply_terrain(self, base_x, base_z, tiles):
        """Apply terrain flags to collision map. Matches rsmod putMaps()."""
        count = 0
        for level in range(LEVEL_COUNT):
            for x in range(MAP_SQUARE_SIZE):
                for z in range(MAP_SQUARE_SIZE):
                    flags = _tile_at(tiles, x, z, level)
                    if flags == 0:
                        continue

                    mask = 0
                    if flags & TILE_BLOCK_MAP_SQUARE:
                        mask |= BLOCK_WALK
                    if flags & TILE_REMOVE_ROOFS:
                        mask |= ROOF

                    abs_x = base_x + x
                    abs_z = base_z + z
                    resolved_level = _bridge_level(tiles, x, z, level)
                    if resolved_level >= 0:
                        self.collision.set(abs_x, abs_z, resolved_level, mask)
                        count += 1
        logger.info(
            f"_apply_terrain base=({base_x},{base_z}): "
            f"{count} tiles processed, zones={self.collision.zone_count}"
        )
        return count

    def _apply_locs(self, square: MapSquareKey, tiles, locs):
        """Apply loc collision flags. Matches rsmod putLocs()."""
        keys = self._loc_keys_by_square.setdefault(square, [])
        bases = [square.to_coords(level) for level in range(LEVEL_COUNT)]
        count = 0
        for loc_id, local_x, local_z, level, shape, angle in locs:
            loc_type = self.get_loc_type(loc_id)
            if loc_type is None:
                continue

            visual_level = _bridge_level(tiles, local_x, local_z, level)
            if visual_level < 0:
                continue

            coords = bases[visual_level].translate(local_x, local_z)
            loc = LocInfo.from_parts(coords, loc_id, shape, angle)
            self.loc_zones.map_locs.put(loc)
            abs_x, abs_z = coords.x, coords.z
            add_loc(self.collision, loc, loc_type)
            key = (abs_x, abs_z, visual_level, loc_id)
            if key not in self.loc_angles:
                keys.append(key)
            self.loc_angles[key] = (shape, angle)
            count += 1
        return count

    def load_area(self, center_x, center_z, radius=80):
        """Load all mapsquares overlapping a square around the center."""
        loaded = 0
        for mx in range((center_x - radius) >> 6, ((center_x + radius) >> 6) + 1):
            for mz in range((center_z - radius) >> 6, ((center_z + radius) >> 6) + 1):
                if not (0 <= mx <= MapSquareKey.X_BIT_MASK and 0 <= mz <= MapSquareKey.Z_BIT_MASK):
                    continue
                if MapSquareKey.from_coords(mx, mz) not in self._loaded_squares:
                    self.load_square(mx, mz)
                    loaded += 1
        if loaded:
            logger.info(
                f"Loaded {loaded} mapsquares around ({center_x},{center_z}), "
                f"{self.collision.zone_count} zones allocated"
            )

    def nearby_loc_keys(self, x, z, level, radius):
        """Static placement keys from the overlapping world squares."""
        min_x, max_x, min_z, max_z = x - radius, x + radius, z - radius, z + radius
        for mx in range(min_x >> 6, (max_x >> 6) + 1):
            for mz in range(min_z >> 6, (max_z >> 6) + 1):
                if not (0 <= mx <= MapSquareKey.X_BIT_MASK and 0 <= mz <= MapSquareKey.Z_BIT_MASK):
                    continue
                for key in self._loc_keys_by_square.get(MapSquareKey.from_coords(mx, mz), ()):
                    px, pz, plane, _ = key
                    if plane == level and min_x <= px <= max_x and min_z <= pz <= max_z:
                        yield key

    def can_travel(self, level, x, z, dx, dz, extra_flag=0):
        """Check if a size-1 entity can step from (x,z) by (dx,dz)."""
        return can_travel(self.collision, level, x, z, dx, dz, extra_flag)

    def find_path(self, level, src_x, src_z, dest_x, dest_z,
                  dest_width=1, dest_length=1,
                  loc_shape=-1, loc_angle=0, block_access_flags=0):
        """
        Find a path from src to dest.
        Returns list of (x, z) waypoints (excluding start).

        For loc interactions, pass the loc's placed shape/angle and
        type's width/length/forceApproachFlags so the BFS uses
        ReachStrategy instead of a simple coordinate match.

        For NPC interactions, pass dest_width=dest_length=npc.size
        and loc_shape=-2 (exclusive rectangle strategy).

        For plain map clicks, defaults give the original behavior.
        """
        logger.info(
            f"find_path({src_x},{src_z})→({dest_x},{dest_z}) level={level} "
            f"dest={dest_width}x{dest_length} shape={loc_shape} "
            f"angle={loc_angle} access={block_access_flags}"
        )

        waypoints, alternative, success = find_route(
            self.collision, level, src_x, src_z, dest_x, dest_z,
            dest_width=dest_width, dest_length=dest_length,
            loc_shape=loc_shape, loc_angle=loc_angle,
            block_access_flags=block_access_flags,
        )

        logger.info(
            f"find_path result: {len(waypoints)} waypoints, "
            f"alt={alternative}, success={success}, "
            f"first3={waypoints[:3]}"
        )

        return waypoints
