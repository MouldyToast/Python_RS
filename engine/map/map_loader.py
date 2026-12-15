"""
Game map loader — terrain decoders, loc decoders, LocType config, and the
GameMapLoader orchestrator.

Ported from rsmod GameMapDecoder.kt, MapTileDecoder.kt, MapLocListDecoder.kt,
LocTypeDecoder.kt.
"""
import struct
import logging

from api.cache.cache_store import (
    ArchiveIndex, decompress, split_group_files,
    read_short_smart, read_incr_short_smart, decompress_xtea,
)
from engine.map.terrain_water import is_water_overlay_id
from engine.routefinder.collision_flags import (
    TILE_BLOCK_MAP_SQUARE, TILE_LINK_BELOW, TILE_REMOVE_ROOFS, TILE_COLOURED,
    BLOCK_WALK, ROOF,
    MAP_SQUARE_SIZE, LEVEL_COUNT,
)
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.loc_collision import toggle_loc
from engine.game.step_validator import can_travel
from engine.routefinder.route_finding import find_route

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


# ============================================================================
# Loc list decoder — ported from rsmod MapLocListDecoder.kt
# ============================================================================

def decode_locs(data):
    """
    Decode an l{rx}_{rz} loc file (after XTEA decryption + decompression).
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
            local_z = local_coords & 0x3F
            local_x = (local_coords >> 6) & 0x3F
            level = (local_coords >> 12) & 0x3
            locs.append((curr_loc_id, local_x, local_z, level, shape, angle))

    return locs


# ============================================================================
# LocType config loader — ported from rsmod LocTypeDecoder.kt
# ============================================================================

def _decode_loc_type(data, selectors=None):
    """
    Decode collision fields, standard operations and multiloc transforms
    from the configured revision-243 loc definition.
    """
    # Defaults from rsmod LocTypeBuilder.kt
    width = 1
    length = 1
    block_walk = 2       # DEFAULT_BLOCK_WALK
    block_range = True   # DEFAULT_BLOCK_RANGE
    break_route_finding = False
    force_approach_flags = 0
    name = None
    models = None
    ops = {}
    multiloc = None

    pos = 0
    while pos < len(data):
        code = data[pos]; pos += 1
        if code == 0:
            break
        elif code in (1, 5, 6, 7):
            count = data[pos]; pos += 1
            wide = code in (6, 7)
            model_id_size = 4 if wide else 2
            typed = code in (1, 6)
            stride = model_id_size + typed
            end = pos + count * stride
            # TSPS LocType keeps the first short model list. Wide opcodes
            # replace it. Preserve the model grouping for catalog matching.
            if count and (wide or models is None):
                ids = tuple(int.from_bytes(data[i:i + model_id_size], "big", signed=wide)
                            for i in range(pos, end, stride))
                models = tuple((model_id,) for model_id in ids) if typed else (ids,)
            pos = end
        elif code == 2:
            end = data.index(0, pos)
            name = data[pos:end].decode("cp1252", errors="replace")
            pos = end + 1
        elif code == 3:
            # desc: null-terminated string
            while pos < len(data) and data[pos] != 0:
                pos += 1
            pos += 1
        elif code == 14:
            width = data[pos]; pos += 1
        elif code == 15:
            length = data[pos]; pos += 1
        elif code == 17:
            block_walk = 0
            block_range = False
        elif code == 18:
            block_range = False
        elif code == 19:
            pos += 1  # active
        elif code in (21, 22, 23):
            pass  # hillSkew, shareLight, occlude — no data
        elif code == 24:
            pos += 2  # anim (unsigned short or null)
        elif code == 27:
            block_walk = 1
        elif code == 28:
            pos += 1  # wallWidth
        elif code == 29:
            pos += 1  # ambient (signed byte)
        elif 30 <= code < 35:
            end = data.index(0, pos)
            op = data[pos:end].decode("cp1252", errors="replace")
            if op and op.casefold() != "hidden":
                ops[code - 29] = op
            pos = end + 1
        elif code == 39:
            pos += 1  # contrast
        elif code in (40, 41):
            count = data[pos]; pos += 1
            pos += count * 4  # src (u2) + dest (u2) each
        elif code == 61:
            pos += 2  # category
        elif code == 62:
            pass  # mirror
        elif code == 64:
            pass  # shadow
        elif code in (65, 66, 67):
            pos += 2  # resizeX/Y/Z
        elif code == 68:
            pos += 2  # mapscene
        elif code == 69:
            # Mask to 4 bits: the rev-239 cache byte carries a fifth
            # bit (observed 0x1E/0x1B/0x1D — always 0x10 | blocked-
            # sides mask, exactly one open side). The reach rotation
            # formula (client transcription, rsmod Rotations.rotate)
            # is a 4-bit rotate: an unmasked 0x10 leaks through the
            # `flags >> (4 - angle)` wrap term and corrupts the low
            # nibble (0x1E @ angle 1 -> 0xF = ALL sides blocked; the
            # Lumbridge climb-down bug). rsmod stores the raw byte
            # and would corrupt identically — verified against its
            # LocTypeDecoder/Rotations; the mask here is deliberate
            # divergence justified by live-game behaviour.
            force_approach_flags = data[pos] & 0xF; pos += 1
        elif code in (70, 71, 72):
            pos += 2  # offsetX/Y/Z (signed short)
        elif code == 73:
            pass  # forceDecor
        elif code == 74:
            break_route_finding = True
        elif code == 75:
            pos += 1  # raiseObject
        elif code in (77, 92, 97, 98):
            # TSPS LocType (62775a1694d0): 97/98 use signed 24-bit
            # loc IDs; 92/98 have an explicit out-of-range fallback.
            varbit, varp = struct.unpack_from(">HH", data, pos)
            pos += 4
            varbit = None if varbit == 65535 else varbit
            varp = None if varp == 65535 else varp
            if selectors is not None:
                if varbit is not None:
                    selectors[0].add(varbit)
                elif varp is not None:
                    selectors[1].add(varp)
            loc_id_size = 3 if code in (97, 98) else 2

            def transform_id():
                nonlocal pos
                value = int.from_bytes(data[pos:pos + loc_id_size], "big",
                                       signed=loc_id_size == 3)
                pos += loc_id_size
                return None if value == (-1 if loc_id_size == 3 else 65535) else value

            fallback = transform_id() if code in (92, 98) else None
            count = data[pos]; pos += 1
            variants = tuple(transform_id() for _ in range(count + 1))
            multiloc = {"varbit": varbit, "varp": varp,
                        "variants": variants, "fallback": fallback}
        elif code == 78:
            pos += 2 + 1 + 1  # bgsoundSound + range + size
        elif code == 79:
            pos += 2 + 2 + 1 + 1  # delays + range + size
            count = data[pos]; pos += 1
            pos += count * 2  # randomSounds
        elif code == 81:
            pos += 1  # treeSkew
        elif code == 82:
            pos += 2  # mapIcon
        elif code in (89, 90):
            pass  # randomAnimFrame, fixLocAnimAfterLocChange
        elif code == 93:
            pos += 6  # sound fade-in and fade-out curve and duration
        elif code in (95, 96):
            pos += 1  # cross-world sound or thickness
        elif code in (100, 101, 102):
            pos += {100: 2, 101: 13, 102: 14}[code]
            pos = data.index(0, pos) + 1  # entity operation name
        elif code == 200:
            pos += 2  # contentGroup
        elif code == 249:
            # paramMap
            count = data[pos]; pos += 1
            for _ in range(count):
                is_string = data[pos]; pos += 1
                _key = ((data[pos] & 0xFF) << 16) | ((data[pos + 1] & 0xFF) << 8) | (data[pos + 2] & 0xFF)
                pos += 3
                if is_string:
                    while pos < len(data) and data[pos] != 0:
                        pos += 1
                    pos += 1
                else:
                    pos += 4
        else:
            # Unknown opcode — can't safely skip, bail out with defaults
            logger.debug(f"Unknown loc type opcode {code} at pos {pos-1}")
            break

    return {
        "width": width,
        "length": length,
        "block_walk": block_walk,
        "block_range": block_range,
        "break_route_finding": break_route_finding,
        "force_approach_flags": force_approach_flags,
        "name": name, "models": models, "ops": ops, "multiloc": multiloc,
    }


def load_loc_types(cache, selectors=None):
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

    loc_types = {}
    for file_id, file_data in files.items():
        if file_data:
            loc_types[file_id] = _decode_loc_type(file_data, selectors)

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

    def __init__(self, cache, xtea_store=None):
        self._cache = cache
        self._xtea_store = xtea_store
        self._maps_index = ArchiveIndex.parse(cache, 5)  # archive 5 = MAPS
        self._loc_types = None  # lazy load
        self._scenery_selectors = set(), set()
        self._loaded_squares = set()
        self._water_tiles = {}
        self.collision = CollisionFlagMap()
        # Static loc index: (abs_x, abs_z, level) → {id, shape, angle}
        # Used by LocWorld to look up door shape/angle on first click.
        # Only stores wall shapes (0-3, 9) to keep the dict small.
        self.static_locs = {}
        # Placed loc angles: (abs_x, abs_z, level, loc_id) → angle int.
        # Broader than static_locs (all shapes, not just walls).  Used by
        # transition handlers (staircases) that need the placed rotation.
        self.loc_angles = {}
        self._loc_keys_by_square = {}
        # NPC spawns decoded from mapsquare FILE 2, consumed by
        # NpcWorld.sync_spawns(): [(square_key, npc_id, x, z, level)]
        self.npc_spawns = []
        logger.info(
            f"Maps index: {len(self._maps_index.group_file_ids)} groups, "
            f"has_names={'yes' if self._maps_index.name_to_group else 'no'}"
        )

    def _ensure_loc_types(self):
        if self._loc_types is None:
            self._loc_types = load_loc_types(self._cache, self._scenery_selectors)
        return self._loc_types

    @property
    def scenery_selectors(self):
        self._ensure_loc_types()
        varbits, varps = self._scenery_selectors
        return sorted(varbits), sorted(varps)

    def _get_loc_type(self, loc_id):
        types = self._ensure_loc_types()
        return types.get(loc_id)

    def load_square(self, mx, mz):
        """
        Load a single mapsquare (mx, mz) — terrain + locs.
        mx/mz are mapsquare coordinates (region_x, region_z).

        Archive 5 layout (rev 239, has_names=False):
          Group ID = (mx << 8) | mz
          File 0 = terrain, File 1 = locs
          (File 2 exists but is NOT NPC spawns — the Jagex cache carries
           no spawn data; rsmod packs its own from npcs.toml configs.)
        """
        key = (mx, mz)
        if key in self._loaded_squares:
            return
        self._loaded_squares.add(key)

        ms_id = (mx << 8) | mz
        base_x = mx * MAP_SQUARE_SIZE
        base_z = mz * MAP_SQUARE_SIZE

        # Read the entire mapsquare group
        raw = self._cache.read_group(5, ms_id)
        if raw is None:
            return

        data = decompress(raw)
        if data is None and self._xtea_store is not None:
            xtea_key = self._xtea_store.get(mx, mz)
            if xtea_key != (0, 0, 0, 0):
                data = decompress_xtea(raw, xtea_key)
                if data is not None:
                    logger.info(f"XTEA decrypt OK for mapsquare ({mx},{mz}) group={ms_id}")
        if data is None:
            logger.info(f"Failed to load mapsquare ({mx},{mz}) group={ms_id} raw={'NONE' if raw is None else f'{len(raw)}B'}")
            return

        # Split multi-file group into individual files
        file_ids = self._maps_index.group_file_ids.get(ms_id, [0])
        files = split_group_files(data, file_ids)

        # --- File 0: Terrain ---
        tiles = None
        terrain_data = files.get(0)
        if terrain_data and len(terrain_data) > 0:
            water_tiles = bytearray(MAP_SQUARE_SIZE * MAP_SQUARE_SIZE // 8)
            tiles = decode_terrain(terrain_data, water_tiles=water_tiles)
            if any(water_tiles):
                self._water_tiles[key] = water_tiles
            n = self._apply_terrain(base_x, base_z, tiles)
            logger.debug(f"Terrain ({mx},{mz}): {len(terrain_data)}B, {n} tiles applied")

        # --- File 1: Locs ---
        loc_data = files.get(1)
        if loc_data and len(loc_data) > 1 and tiles is not None:
            locs = decode_locs(loc_data)
            n = self._apply_locs(base_x, base_z, tiles, locs)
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
                    resolved_level = level
                    if flags & TILE_LINK_BELOW:
                        resolved_level = level - 1
                    if resolved_level >= 0:
                        self.collision.set(abs_x, abs_z, resolved_level, mask)
                        count += 1
        logger.info(
            f"_apply_terrain base=({base_x},{base_z}): "
            f"{count} tiles processed, zones={self.collision.zone_count}"
        )
        return count

    def _apply_locs(self, base_x, base_z, tiles, locs):
        """Apply loc collision flags. Matches rsmod putLocs()."""
        keys = self._loc_keys_by_square.setdefault((base_x >> 6, base_z >> 6), [])
        count = 0
        for loc_id, local_x, local_z, level, shape, angle in locs:
            loc_type = self._get_loc_type(loc_id)
            if loc_type is None:
                continue

            # Resolve visual level (LINK_BELOW handling)
            tile_flags = _tile_at(tiles, local_x, local_z, level)
            if level < LEVEL_COUNT - 1:
                tile_above = _tile_at(tiles, local_x, local_z, level + 1)
            else:
                tile_above = tile_flags

            if tile_above & TILE_LINK_BELOW:
                resolved_flags = tile_above
            else:
                resolved_flags = tile_flags

            visual_level = level
            if resolved_flags & TILE_LINK_BELOW:
                visual_level = level - 1
            if visual_level < 0:
                continue

            abs_x = base_x + local_x
            abs_z = base_z + local_z

            toggle_loc(
                self.collision, abs_x, abs_z, visual_level,
                width=loc_type["width"],
                length=loc_type["length"],
                shape=shape,
                angle=angle,
                block_walk=loc_type["block_walk"],
                block_range=loc_type["block_range"],
                break_route_finding=loc_type["break_route_finding"],
                add=True,
            )
            # Index wall-shaped locs for door/gate lookups (shapes 0-3, 9)
            # Key includes loc_id so multiple wall locs on the same tile don't
            # overwrite each other (e.g. a door + decorative wall corner).
            if shape in (0, 1, 2, 3, 9):
                self.static_locs[(abs_x, abs_z, visual_level, loc_id)] = {
                    "id": loc_id, "shape": shape, "angle": angle,
                }
            # Broad placement index for non-wall lookups (transitions,
            # trapdoor shape resolution, etc.).  Stores (shape, angle).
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
                if (mx, mz) not in self._loaded_squares:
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
                for key in self._loc_keys_by_square.get((mx, mz), ()):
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
