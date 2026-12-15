"""
cache-oldschool-live-en-b243-2026-11-25-15-23-27-openrs2#2777
"""
from net.session_output import send as send_packet
import asyncio
import struct
import random
import time
import os
import socket
import logging
import random
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

from net.crypto import (
    load_or_generate_rsa_key, rsa_decrypt_raw,
    IsaacRandom, StreamCipherPair,
    xtea_decrypt, get_modulus_hex,
)
from net.protocol import game_streams
from net.rebuild import rebuild_login
from net.player_info import PlayerInfoState
from api.cache.xtea_loader import XteaKeyStore
from api.cache.cache_store import CacheStore, container_size
from engine.map.map_loader import GameMapLoader
from engine.game.movement import process_movement, sync_run_varp_login, _sync_run_varp
from engine.game_cycle import GameCycle
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.process.player_login_process import PlayerLoginProcess, send_login_packets
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_input_process import PlayerInputProcess, send_message_game
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_post_tick_process import PlayerPostTickProcess
from content.music_plugin import MusicSystem
from api.config.gameframe_loader import GameframeLoader
from api.parsers.entity_defs import EntityDefs
from api.player.player import Player
from engine.game.npc_world import NpcWorld
from engine.game.npc_type_decoder import decode_all_npcs
from engine.game.obj_type_decoder import decode_all_objs, load_spec_energy
from api.npc.npc_info import NpcInfoState, encode_npc_info_for
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.events.event_bus import EventBus, load_plugins
from api.script.script_dsl import init_resolver, on_if_button_id_if_absent
from engine.game.loc_world import LocWorld
from api.music.music_defs import MusicDefs
from api.account.character.quest_completion_varps import QUEST_COMPLETION_VARPS

from config import CURRENT_REVISION, RUNELITE_HOME, require_current_revision

from engine.game.varbits import VarbitStore, PlayerVarps, _to_i32
from api.parsers.component_names import ComponentNames
from api.config import refs

logger = logging.getLogger("rsprox.gameserver")

# JS5 gets its own child logger so cache traffic can be turned up without
# the per-tick packet noise the parent emits at INFO. A child's own level
# is what gates its records; ancestors only contribute handlers, and
# basicConfig puts an unfiltered one on root. So setting this to DEBUG in
# setup_logging() shows JS5 detail while rsprox.gameserver stays at INFO.
js5_logger = logging.getLogger("rsprox.gameserver.js5")


# ---------------------------------------------------------------------------
# Login packet sequence + STAT_*/NUM_STATS/MUSICMULTI_VARPS moved to
# engine/process/player_login_process.py (rsmod LoginScript.kt).
# send_login_packets is re-imported above for any legacy references;
# content code takes STAT_* from api.stats.stats as before.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# JS5 response encoding
# ---------------------------------------------------------------------------

def encode_js5_response(archive: int, group: int, data: bytes, revision: int = CURRENT_REVISION) -> bytes:
    """Frame a JS5 container with block separators and a three-byte group ID."""
    require_current_revision(revision)
    if len(data) < 5:
        return b""

    # Disk groups can carry a version trailer beyond the declared container.
    # The client reads only the container and treats any extra bytes as the next frame.
    data = memoryview(data)[:container_size(data)]
    prefix = bytes((archive,)) + group.to_bytes(3, "big")
    first_block_size = 512 - len(prefix)
    response = bytearray(prefix)
    response.extend(data[:first_block_size])
    for offset in range(first_block_size, len(data), 511):
        response.append(0xFF)
        response.extend(data[offset:offset + 511])
    return bytes(response)


# ---------------------------------------------------------------------------
# JS5 connection handler
# ---------------------------------------------------------------------------

async def handle_js5(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    cache: CacheStore,
    revision: int,
):
    """Handle a JS5 cache connection."""
    require_current_revision(revision)
    # Client already sent opcode 15
    # Init packet: [15][revision:i4][key0:i4][key1:i4][key2:i4][key3:i4]
    # We already consumed opcode 15 in _on_connect, now read the rest
    rev_data = await reader.readexactly(4)
    client_rev = struct.unpack(">i", rev_data)[0]
    js5_logger.debug(f"JS5 connection: client revision {client_rev}, server revision {revision}")

    if client_rev != revision:
        # Send OUT_OF_DATE response
        writer.write(bytes([6]))
        await writer.drain()
        writer.close()
        return

    # Read encryption keys (4 x int32 = 16 bytes) — part of the init packet
    # These are XTEA encryption keys for JS5 responses (usually 0 = no encryption)
    key_data = await reader.readexactly(16)
    js5_keys = struct.unpack(">iiii", key_data)
    js5_logger.debug(f"JS5: encryption keys = {js5_keys}")

    # Send success
    writer.write(bytes([0]))
    await writer.drain()

    xor_key = 0
    request_count = 0
    try:
        while True:
            priority = (await reader.readexactly(1))[0]
            if priority in (6, 7):
                # Session controls still have a three-byte body.
                await reader.readexactly(3)
                continue

            body = await reader.readexactly(4)
            if priority >= 2:
                if priority == 4:
                    xor_key = body[0]
                js5_logger.debug(f"JS5: control message type={priority}")
                continue

            archive = body[0]
            group = int.from_bytes(body[1:], "big")

            # Master index (255, 255) is built, not read from cache
            if archive == 255 and group == 255:
                data = cache.build_master_index()
                js5_logger.info(f"JS5: serving master index ({len(data)}B)")
            else:
                data = cache.read_group(archive, group)
            if data is None:
                js5_logger.warning(f"JS5: archive={archive} group={group} NOT FOUND — client may hang!")
                continue

            response = encode_js5_response(archive, group, data, revision)
            if xor_key:
                response = bytes(byte ^ xor_key for byte in response)
            writer.write(response)
            await writer.drain()
            request_count += 1
            js5_logger.debug(f"JS5: served archive={archive} group={group} ({len(response)}B) [#{request_count}]")

    except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError) as e:
        js5_logger.debug(f"JS5: connection closed — served {request_count} requests ({type(e).__name__})")
    except Exception as e:
        js5_logger.error(f"JS5: ERROR after {request_count} requests: {e}")
        import traceback
        traceback.print_exc()
    finally:
        try:
            if not writer.is_closing():
                writer.close()
                await writer.wait_closed()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Login handler — accept logins directly (no forwarding)
# ---------------------------------------------------------------------------

@dataclass
class PlayerSession:
    """Represents a logged-in player connection (net role).

    Entity state lives on ``self.player`` (api/player/player.py,
    Phase 6): every attribute named in ENTITY_ATTRS delegates there via
    __getattr__/__setattr__, so existing call sites (session.cur_x,
    session.stats, ...) work unchanged. username/player_index stay in
    the constructor signature but are STORED on the entity."""
    username: str
    player_index: int
    encode_cipher: IsaacRandom
    decode_cipher: IsaacRandom
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    logged_in: bool = True
    last_tick: float = 0.0
    packet_writer: object = None
    packet_reader: object = None
    player_info_state: object = None
    rebuild_sent: bool = False
    fully_ready: bool = False   # Set by the cycle after initial login packets drain.
    ticks_sent: int = 0
    ui: object = None           # InterfaceState — set in add_player
    npc_info_state: object = None  # NpcInfoState — set in add_player

    # Entity attribute names delegated to self.player (Phase 6). Must
    # match the entity_persistent + entity_transient sets in
    # tools/field_manifest.json.
    ENTITY_ATTRS = frozenset((
        # persistent
        "username", "spawn_x", "spawn_z", "spawn_level",
        "cur_x", "cur_z", "cur_level", "running", "varps", "music_mode",
        "worn", "stats", "hp", "max_hp", "debug_inv", "invs",
        "_autocast_defensive", "obj_charges", "saved_autocast",
        # transient
        "player_index", "prev_x", "prev_z", "target_x", "target_z",
        "ctrl_run", "build_center_x", "build_center_z",
        "visible_zone_keys", "last_processed_zone",
        "music_track", "music_ticks", "music_region", "combat",
        "_path", "_route", "alchemy_pending", "pending_count_input",
        "regen_clock", "interaction",
    ))

    def _ensure_player(self):
        p = self.__dict__.get("player")
        if p is None:
            p = Player()
            object.__setattr__(self, "player", p)
        return p

    def __setattr__(self, name, value):
        if name in self.ENTITY_ATTRS:
            setattr(self._ensure_player(), name, value)
        else:
            object.__setattr__(self, name, value)

    def __getattr__(self, name):
        # Only reached when normal lookup fails: entity attrs never land
        # in the instance __dict__, so all their reads arrive here.
        if name == "player":
            return self._ensure_player()
        if name in self.ENTITY_ATTRS:
            return getattr(self._ensure_player(), name)
        raise AttributeError(
            f"{type(self).__name__} object has no attribute {name!r}")

    def __hash__(self):
        return id(self)

    def __eq__(self, other):
        return self is other


async def handle_game_login(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    rsa_key,
    revision: int,
    game_server: "GameServer",
):
    """
    Handle a game connection: accept login, create player session.
    """
    require_current_revision(revision)
    # Client already sent opcode 14
    # Step 1: Send success (0) for the init
    writer.write(bytes([0]))
    await writer.drain()

    # Step 2: Send session ID (random i64)
    session_id = random.getrandbits(63)
    writer.write(struct.pack(">q", session_id))
    await writer.drain()

    # Step 3: Read login packet from client
    # [opcode:u1][size:u2][payload...]
    login_header = await reader.readexactly(3)
    login_opcode = login_header[0]
    login_size = struct.unpack(">H", login_header[1:3])[0]

    if login_opcode not in (16, 18):  # GAMELOGIN or GAMERECONNECT
        logger.warning(f"Expected login opcode 16/18, got {login_opcode}")
        writer.close()
        return

    login_type = "GAMELOGIN" if login_opcode == 16 else "GAMERECONNECT"
    logger.info(f"Login type: {login_type} (opcode={login_opcode})")

    # Reject GAMERECONNECT — we don't maintain session state.
    # The client expects RECONNECT_OK (status 15, VAR_SHORT) for opcode 18,
    # which requires the previous session's player info block.
    # BAD_SESSION_ID (10) forces the client back to the login screen;
    # the next login will be a clean GAMELOGIN (opcode 16).
    if login_opcode == 18:
        logger.info("Rejecting GAMERECONNECT with BAD_SESSION_ID(10)")
        await reader.readexactly(login_size)  # consume the payload
        writer.write(bytes([10]))
        await writer.drain()
        writer.close()
        return

    login_payload = await reader.readexactly(login_size)

    # Step 4: Decrypt the login packet
    pos = 0
    client_revision = struct.unpack_from(">i", login_payload, pos)[0]; pos += 4
    if client_revision != revision:
        logger.info("Rejected game login for client revision %s", client_revision)
        writer.write(bytes([6]))  # OUT_OF_DATE
        await writer.drain()
        writer.close()
        return
    sub_revision = struct.unpack_from(">i", login_payload, pos)[0]; pos += 4
    pos += 4  # extra field
    client_type = login_payload[pos]; pos += 1
    platform_type = login_payload[pos]; pos += 1
    pos += 1  # pad

    # RSA block
    rsa_size = struct.unpack_from(">H", login_payload, pos)[0]; pos += 2
    rsa_ciphertext = login_payload[pos:pos + rsa_size]; pos += rsa_size

    # XTEA block (rest of payload)
    xtea_ciphertext = login_payload[pos:]

    # Decrypt RSA
    rsa_plaintext = rsa_decrypt_raw(rsa_ciphertext, rsa_key)

    rsa_idx = 0
    magic = rsa_plaintext[rsa_idx]; rsa_idx += 1
    if magic != 1:
        logger.error(f"RSA magic byte: {magic} (expected 1)")
        writer.close()
        return

    # Extract XTEA seeds — mask to unsigned 32-bit immediately.
    # struct.unpack(">i") returns signed Python ints; negative values
    # break ISAAC (Python arbitrary-precision ints don't wrap like
    # Java's 32-bit ints). All downstream consumers need unsigned.
    encode_seed = []
    for _ in range(4):
        val = struct.unpack_from(">i", rsa_plaintext, rsa_idx)[0]
        rsa_idx += 4
        encode_seed.append(val & 0xFFFFFFFF)

    decode_seed = [(s + 50) & 0xFFFFFFFF for s in encode_seed]
    xtea_key = list(encode_seed)  # already unsigned after masking above

    # Decrypt XTEA block to get username
    xtea_plaintext = xtea_decrypt(xtea_ciphertext, xtea_key)
    username_end = xtea_plaintext.index(0)
    username = xtea_plaintext[:username_end].decode("latin-1")

    logger.info(f"Login accepted: '{username}' rev={client_revision}.{sub_revision}")

    # Reject duplicate login — response code 5 (DUPLICATE) shows
    # "Your account is already logged in." on the client.
    for existing in game_server._players.values():
        if existing.username == username and existing.logged_in:
            logger.info(f"Rejected duplicate login: '{username}'")
            writer.write(bytes([5]))
            await writer.drain()
            writer.close()
            return

    # --- Password authentication -------------------------------------
    # rsprot osrs-239 LoginBlockDecoder: after magic(1) + 4 XTEA seeds
    # the RSA plaintext continues with sessionId(g8), the OTP block
    # (g1 type + 4 bytes), the auth type (g1), then the password (gjstr,
    # null-terminated). rsa_idx is at 17 (past magic + seeds); advance
    # over the fixed fields and read the null-terminated password.
    password = ""
    try:
        pw_idx = rsa_idx + 8 + 5          # skip sessionId(8) + OTP(1+4)
        auth_type = rsa_plaintext[pw_idx]; pw_idx += 1
        if auth_type == 0:                # 0 = PASSWORD_AUTHENTICATION
            pw_end = rsa_plaintext.index(0, pw_idx)
            password = rsa_plaintext[pw_idx:pw_end].decode("latin-1")
    except (IndexError, ValueError):
        password = ""

    from api.account.character.password_hashing import (
        hash_password, verify_password)
    loop = asyncio.get_running_loop()
    stored_hash = game_server.character_repository.load_password_hash(username)
    if stored_hash:
        # Existing account: verify. Hashing is CPU-bound (~hundreds of ms)
        # and would stall the single event loop / tick, so run it off-loop.
        ok = await loop.run_in_executor(None, verify_password,
                                        stored_hash, password)
        if not ok:
            logger.info(f"Rejected login (bad password): '{username}'")
            writer.write(bytes([3]))      # 3 = INVALID_USERNAME_OR_PASSWORD
            await writer.drain()
            writer.close()
            return
        password_hash_to_store = stored_hash
    else:
        # First login for this name (or a save predating password auth):
        # register — this password becomes the account's password.
        if not password:
            logger.info(f"Rejected login (empty password, new account): "
                        f"'{username}'")
            writer.write(bytes([3]))
            await writer.drain()
            writer.close()
            return
        password_hash_to_store = await loop.run_in_executor(
            None, hash_password, password)
        logger.info(f"Registered password for new account '{username}'")

    # Step 5: Send LOGIN_OK response
    # Response code 2 = success
    player_index = game_server.allocate_player_index()

    # Build login data block first, then prepend its length
    login_data = bytearray()
    login_data.append(0)                                    # authenticator flag (0 = none)
    login_data.extend(struct.pack(">i", 0))                 # encrypted auth code
    # staff mod level. rsmod constants.mod_clientcode_jmod = 2 — the
    # client unlocks its J-Mod features at this value, which is what
    # makes the world map's ctrl+shift+click send the TELEPORT packet
    # (opcode 50) that content/worldmap.py handles. Also enables
    # ctrl+shift+scroll plane change and ctrl+shift+minimap-click.
    # Set back to 0 to disable all of them at the source.
    # 0 = normal, 1 = player mod (silver crown), 2 = jmod (gold crown).
    login_data.append(2)                                    # staff mod level (2 = jmod)
    login_data.append(0)                                    # player mod (false)
    login_data.extend(struct.pack(">H", player_index))      # local player index
    login_data.append(1)                                    # members (true) 0 = false, 1 = true
    login_data.extend(struct.pack(">q", hash(username) & 0x7FFFFFFFFFFFFFFF))       # account hash
    login_data.extend(struct.pack(">q", abs(hash(username + "uid")) & 0x7FFFFFFFFFFFFFFF))   # user ID
    login_data.extend(struct.pack(">q", abs(hash(username + "hash")) & 0x7FFFFFFFFFFFFFFF))  # user hash

    response = bytearray()
    response.append(2)                  # LOGIN_OK
    response.append(37)                 # hardcoded 37 — a vestigial constant the
                                         # client does NOT use to bound how many
                                         # payload bytes to read (confirmed via
                                         # RSProt's OkLoginResponseEncoder.kt +
                                         # its GameLoginResponseHandler.kt comment).
                                         # The real LoginResponse.Ok payload is
                                         # exactly 34 bytes — no padding follows it.
    response.extend(login_data)         # 34 bytes of actual data — this is the
                                         # entire packet; do not pad to 37.

    writer.write(bytes(response))
    await writer.drain()
    logger.info(f"Sent LOGIN_OK: player_index={player_index} data_len={len(login_data)}")
    logger.info(f"  LOGIN_OK hex ({len(response)}B): {bytes(response).hex()}")

    # Step 6: Build ISAAC cipher pair
    # The seed names are from the CLIENT's perspective:
    #   encode_seed = what the client uses to encode (client→server)
    #   decode_seed = encode_seed + 50 = what the client uses to decode (server→client)
    # The SERVER must mirror:
    #   Server encoder (server→client) = decode_seed (seeds+50) → matches client decoder
    #   Server decoder (client→server) = encode_seed (raw seeds) → matches client encoder
    encode_cipher = IsaacRandom(list(decode_seed), label=f"{username}:encode")    # seeds+50 for server→client
    decode_cipher = IsaacRandom(list(encode_seed), label=f"{username}:decode")    # raw seeds for client→server
    logger.info(f"ISAAC ciphers: encode=seeds+50, decode=raw_seeds (SWAPPED ✓)")

    # Create protocol handlers with the ISAAC ciphers
    pkt_reader, pkt_writer = game_streams(decode_cipher, encode_cipher)
    pi_state = PlayerInfoState(player_index, username=username,
                                 registry=game_server.player_registry)

    # Create player session
    session = PlayerSession(
        username=username,
        player_index=player_index,
        encode_cipher=encode_cipher,
        decode_cipher=decode_cipher,
        reader=reader,
        writer=writer,
        packet_writer=pkt_writer,
        packet_reader=pkt_reader,
        player_info_state=pi_state,
    )

    # Persist the verified/registered password hash for this account.
    # Stored on the session (net role), read back by AccountSavingService
    # at save time — kept out of Player.to_save_dict() (game state).
    session.password_hash = password_hash_to_store

    # Hand off to the game server
    await game_server.add_player(session)


# ---------------------------------------------------------------------------
# Game server — manages connected players and runs the game tick
# ---------------------------------------------------------------------------

class GameServer:
    """
    Core game server with a 600ms tick loop.

    After login, the server must send a REBUILD_LOGIN packet telling the
    client which map region to load. Then it enters the game tick loop
    where it processes client packets and sends world state updates.
    """

    def __init__(self, cache: CacheStore, revision: int = CURRENT_REVISION, xtea_store=None):
        require_current_revision(revision)
        self.cache = cache
        from api.cache.db_repository import DbRepository
        from api.cache.catalog_tables import read_catalog_tables
        from api.cache.world_entity_repository import WorldEntityRepository
        from api.instances.world_entity_scene import WorldEntityScene
        from api.sailing.appearance_tables import load_sailing_appearance_tables
        from api.sailing.boat_definitions import load_sailing_boat_definitions
        from api.sailing.boat_collision import BoatHull
        from api.sailing.boat_shop import load_boat_stock
        from api.sailing.boat_part_definitions import load_sailing_boat_parts
        from api.sailing.cargo_whitelist import load_sailing_cargo_whitelist
        from api.sailing.charting_tables import load_sailing_charting_tables, load_spyglass_views
        from api.sailing.crew_tables import load_sailing_crew_tables
        from api.sailing.port_task_tables import load_sailing_port_task_tables
        from api.sailing.dock_definitions import load_sailing_dock_definitions, validate_shipwright_npcs
        from api.sailing.facility_definitions import load_sailing_facility_definitions
        from api.sailing.hull_keel_definitions import load_sailing_hull_keel_definitions
        from api.sailing.mast_definitions import load_sailing_mast_definitions
        self.world_entity_types = WorldEntityRepository(cache)
        # Fail before allocating any player scene if the configured cache
        # cannot support the server's registered boat scene descriptors.
        from content.skills.sailing.sailing_defs import BOAT_TYPES
        from content.skills.sailing.sailing_charting_defs import CHART_INTERACTIONS
        for boat_type in BOAT_TYPES.values():
            scene = WorldEntityScene.resolve(boat_type.we_type_id, boat_type.subscene_size, self.world_entity_types)
            BoatHull.from_world_entity(scene.definition)
        sailing_db = DbRepository(cache)
        self.sailing_appearance_tables = load_sailing_appearance_tables(sailing_db)
        self.omnishop_tables = read_catalog_tables(sailing_db, 39, 40, 41)
        self.sailing_charting_tables = load_sailing_charting_tables(
            sailing_db, interactions=CHART_INTERACTIONS, spyglass_views=load_spyglass_views(),
        )
        self.sailing_crew_tables = load_sailing_crew_tables(sailing_db)
        self.sailing_port_task_tables = load_sailing_port_task_tables(sailing_db)
        self.sailing_boat_definitions = load_sailing_boat_definitions(sailing_db)
        self.sailing_boat_stock = load_boat_stock(
            sailing_db, self.omnishop_tables, self.sailing_boat_definitions,
        )
        self.sailing_dock_definitions = load_sailing_dock_definitions(sailing_db)
        self.sailing_facility_definitions = load_sailing_facility_definitions(
            sailing_db, self.sailing_boat_definitions,
        )
        self.sailing_cargo_whitelist = load_sailing_cargo_whitelist(sailing_db)
        self.sailing_mast_definitions = load_sailing_mast_definitions(sailing_db, self.sailing_boat_definitions)
        self.sailing_hull_keel_definitions = load_sailing_hull_keel_definitions(
            sailing_db, self.sailing_boat_definitions,
        )
        self.sailing_boat_parts = load_sailing_boat_parts(sailing_db, self.sailing_boat_definitions)
        del sailing_db
        self.revision = revision
        self.xtea_store = xtea_store
        self._players: dict[int, PlayerSession] = {}
        # World-visible FX (projectiles/spotanims): output.py filters
        # broadcast recipients from the live session dict. Module
        # global set once at boot — same pattern as
        # PlayerInfoState.huffman.
        from api.player_output import output as _fx_out
        _fx_out._SESSIONS = self._players
        # _next_index moved to PlayerLoginProcess (Phase 3)
        # Multi-player: shared registry for PLAYER_INFO encoding
        from net.player_registry import PlayerRegistry
        self.player_registry = PlayerRegistry()
        # Tick loop — engine/game_cycle.py (GameCycle.kt). Created in
        # start_tick_loop, once npc_world/loc_world exist. The mapClock
        # lives on it; see the `tick` property below.
        self.game_cycle: Optional[GameCycle] = None

        # Collision map — loads terrain + locs from cache
        self.map_loader = GameMapLoader(cache, xtea_store)
        # Preload around default spawn (Lumbridge)
        self.map_loader.load_area(3222, 3218, radius=80)

        # Instance region manager (Wave 1) — owns the zone-copy map
        # read by REBUILD_REGION_V2; see api/instances/instance_region.py
        from api.instances.instance_region import init_region_manager
        self.instance_regions = init_region_manager(self.map_loader)

        # Gameframe — overlay table from refs + the declared
        # sub-interface tables (cache-free since move #1e)
        self.gameframe = GameframeLoader()
        self.gameframe.log_summary()

        # Varbit store — load varbit→varp mappings from cache
        self.varbit_store = VarbitStore(cache)

        # Event bus — keyed dispatch table (OpenRune EventBus.kt port)
        self.bus = EventBus()

        # Extension-point registries (three_extension_points):
        #   packet_registry — opcode → handler, filled during
        #     PluginScript.startup() (OpenRune: MessageConsumerProvider)
        #   persistence_registry — pluggable save/load segments
        #     (OpenRune: CharacterDataStage.Pipeline set bindings)
        # Created here (before process construction + load_plugins) so
        # both the processes and the plugins see the same instances.
        from engine.packet_handler_registry import PacketHandlerRegistry
        from api.account.character.persistence_registry import (
            PersistenceRegistry)
        self.packet_registry = PacketHandlerRegistry()
        self.persistence_registry = PersistenceRegistry()
        # skill_registry — gathering/production tables plus op-verb
        # routing, filled by SkillPlugin subclasses during
        # load_plugins. Must exist before load_plugins, same as the
        # two above.
        from api.skills.skill_registry import SkillRegistry
        self.skill_registry = SkillRegistry()

        # Component names — resolve button clicks to human-readable names
        sym_path = Path(__file__).parent / "component.sym"
        self.comp_names = ComponentNames(sym_path if sym_path.exists() else None)

        # Auto-generated button handlers — traces every interface the
        # gameframe opens through osrs-dumps CS2 analysis and builds
        # varp toggle/set handlers (registered on the bus after plugins
        # via if_absent, so manual plugin handlers win).
        # osrs-dumps location: first existing candidate wins. Override
        # with the OSRS_DUMPS_PATH environment variable if it moves.
        import os
        from config import DATA_DIR
        _dump_candidates = [
            os.environ.get("OSRS_DUMPS_PATH"),
            DATA_DIR / "osrs-dumps",
            Path(__file__).parent / "osrs-dumps",
            RUNELITE_HOME / "osrs-dumps",
        ]
        dumps_path = next(
            (Path(p) for p in _dump_candidates if p and Path(p).exists()),
            Path(__file__).parent / "osrs-dumps",   # fallback (warns later)
        )
        logger.info(f"osrs-dumps path: {dumps_path}")
        self.varbit_store.load_names(dumps_path)
        # UI ids come from api/config/refs.py — written down, not traced.
        # DumpsLoader is still needed for seqs, enums, npc/obj defs and
        # the script DSL resolver, so it is built here directly.
        from api.parsers.dumps_loader import DumpsLoader
        self.dumps_loader = DumpsLoader(dumps_path).load()

        # Tab content handlers (combat tab, skill guides, journal,
        # equipment, spellbook, xp orb, logout, settings, emotes) are
        # content plugins now — registered on the bus by load_plugins
        # below (Phase 4 of the event-bus migration). The shared UI
        # primitives live in api/player_output/ui_api.py; gameframe
        # switching in content/gameframe.py (batch 1).

        # Initialize the script DSL name resolver — must happen after
        # dumps_loader and entity_defs are built, before content plugins.
        # Uses the same sym files as OpenRune's RSCM resolution.
        if self.dumps_loader is not None:
            init_resolver(self.dumps_loader, None)  # entity_defs not built yet

        # Huffman codec for public chat (MESSAGE_PUBLIC decode + CHAT
        # extended-info encode). Table: osrs-dumps/binary/huffman.
        from net.huffman import load_huffman
        PlayerInfoState.huffman = load_huffman(dumps_path)

        # NPC + entity systems — definitions from osrs-dumps, spawn
        # positions from cache map file 2 (already buffered by the
        # load_area call above), world registry shared by all players.
        self.entity_defs = EntityDefs(dumps_path).load()
        # Tripwire: INV_SIZES literals vs dump.inv. Warns only.
        from engine.game.inv import verify_inv_sizes
        verify_inv_sizes(self)
        npc_types = decode_all_npcs(self.cache)
        validate_shipwright_npcs(npc_types)
        self.npc_world = NpcWorld(entity_defs=self.entity_defs,
                                  collision=self.map_loader.collision,
                                  npc_types=npc_types)

        # OBJ type decoder — binary cache data for all items.
        # Marry sym names from entity_defs, then load special attack
        # energy costs from enum 906.
        self.obj_types = decode_all_objs(self.cache)
        from api.sailing.shipyard_shop import load_shipyard_shop
        self.shipyard_supply_shop = load_shipyard_shop(self.cache, self.obj_types)
        from api.sailing.workbench_definitions import load_workbench_definitions
        self.sailing_workbench_definitions = load_workbench_definitions(
            self.cache, self.obj_types, dumps_path,
        )
        for obj_id, obj_type in self.obj_types.items():
            entity = self.entity_defs.objs.get(obj_id)
            if entity is not None and entity.sym_name:
                obj_type.sym_name = entity.sym_name
        self.spec_energy = load_spec_energy(self.cache)
        logger.info(f"Special attacks: {len(self.spec_energy)} weapons")
        # Spawns come from rsmod's content configs (extracted to JSON) —
        # the Jagex cache has no NPC spawn data. Override with the
        # NPC_SPAWNS_PATH environment variable if the file moves.
        import os as _os
        from config import DATA_DIR
        _spawn_candidates = [
            _os.environ.get("NPC_SPAWNS_PATH"),
            DATA_DIR / "npc_spawns.json",
            Path(__file__).parent / "npc_spawns.json",
            RUNELITE_HOME / "data" / "npc_spawns.json",
        ]
        _spawn_json = next((Path(p) for p in _spawn_candidates
                            if p and Path(p).exists()), None)
        if _spawn_json is not None:
            self.npc_world.load_spawn_json(_spawn_json)
        else:
            logger.warning(
                "npc_spawns.json not found — no NPCs will spawn. "
                "Generate it with extract_rsmod_spawns.py.")

        # Instance manager (Wave 3) — session state machine on top of
        # the Wave 1 region copies. NPC spawner/despawner bridge the
        # manager's injectable hooks to NpcWorld: spawns translate the
        # settings row's static coords into the region copy; deletes
        # are permanent (no respawn into freed coordinate space).
        def _instance_npc_spawner(inst_session, region, current_tick):
            spawned = []
            for type_id, sx, sz in inst_session.spec.npc_spawns:
                ix, iz = region.to_instance(sx, sz)
                idx = self.npc_world._next_index
                if self.npc_world._spawn(type_id, ix, iz, 0):
                    spawned.append(self.npc_world.npcs[idx])
                    logger.info(f"instance npc {type_id} spawned at "
                                f"({ix},{iz}) for session "
                                f"{inst_session.id}")
            return spawned

        from api.instances.instance_manager import init_instance_manager
        self.instance_manager = init_instance_manager(
            self.instance_regions, self,
            npc_spawner=_instance_npc_spawner,
            npc_despawner=self.npc_world.delete,
        )
        # Lifecycle hooks (Wave 4): boss death → handle_boss_kill via
        # the "npc_death" bus event; see api/instances/instance_hooks.py
        # for the full hook map (and what's deliberately unwired).
        from api.instances.instance_hooks import register_hooks
        register_hooks(self.instance_manager, self)

        # Single-NPC spawn primitive for wave controllers (Jad — the
        # per-wave/mid-fight spawns: wave monsters, Tz-Kek split
        # halves, Jad's healers).
        def _instance_npc_spawn_one(type_id, ix, iz):
            idx = self.npc_world._next_index
            if self.npc_world._spawn(type_id, ix, iz, 0):
                return self.npc_world.npcs[idx]
            return None

        self.instance_manager.npc_spawn_one = _instance_npc_spawn_one

        def _instance_force_aggro(player_session, npc):
            from api.combat.combat_scripts.combat_nvp import npc_force_engage
            npc_force_engage(self.combat_system.npc_combat,
                             player_session, npc, self.npc_world.tick)

        self.instance_manager.npc_force_aggro = _instance_force_aggro

        # Ground item registry [OR: ObjRegistry/ObjRepository] —
        # server-side state for items on the ground + the OBJ_ADD/
        # OBJ_DEL wire. Before load_plugins so content/obj_take.py
        # can read server.ground_objs at startup.
        from engine.game.ground_obj import init_ground_objs
        self.ground_objs = init_ground_objs()

        # World multiway (multi-combat) areas — polygon index from
        # rsmod's multiway.json (DATA_DIR/multiway.json). Missing file
        # is a warning: the world stays single-combat, instances keep
        # their own flag. ~0.2s fill, ~600 KiB of masks.
        from engine.game.multiway_areas import init_multiway_areas
        self.multiway_areas = init_multiway_areas()

        self.interactions = InteractionDispatcher(
            self.entity_defs, self.npc_world,
            send_message=send_message_game,
            players=self._players, ground_objs=self.ground_objs)

        # Melee combat (Session A) — equipment + player-vs-NPC. Installs
        # the inventory/worn-slot button handlers, the IF_SETEVENTS entry
        # for inventory:items, and the OPNPC "Attack" route.
        from api.combat.combat import CombatSystem
        self.combat_system = CombatSystem(self)

        # NPC content loader (sittings 2+4) — Layer-1 injection from
        # the generated content/npcs files: attributes -> overlay
        # params (65432/65433/65434/65392), elemental weakness ->
        # (65404, 65405), wiki stats -> NpcCombatDefs.file_stats — and
        # duty (b): behavior spec registration (spell_caster tier +
        # hand-written specs) into the api/bosses encounter registry.
        # `server=self` feeds RSCM sym resolution (sym_resolve needs
        # dumps_loader, wired above). Also registers ::npcattrs.
        from api.npc.npc_content_loader import load_npc_content
        load_npc_content(self.entity_defs, self.combat_system.npc_combat,
                         server=self)

        # Loc world — dynamic loc changes (doors, gates) on top of cache data
        self.loc_world = LocWorld(
            collision=self.map_loader.collision,
            loc_types=self.map_loader._ensure_loc_types(),
        )
        # Share the static loc index from map_loader with loc_world
        self.loc_world.static_locs = self.map_loader.static_locs
        self.loc_world.loc_angles = self.map_loader.loc_angles
        # Attach loc_world to the dispatcher so handlers can access it
        self.interactions.loc_world = self.loc_world
        # Zone processor — per-player zone delivery (transient flush,
        # visibility-tracked resets + persistent replay). Owns what
        # used to be LocWorld.flush_zone_updates /
        # send_persistent_zone_state / clear_pending_zone_updates.
        self.zone_processor = PlayerZoneUpdateProcessor(self.loc_world)
        # Login/logout processes (Phase 3). Logout drains at the top of
        # each preTick; login keeps GameServer shims below so the
        # handshake path is unchanged.
        # Persistence (api/account, arc S-B): JSON-per-player
        # repository behind the storage boundary + saving service;
        # the logout drain saves fully_ready sessions before slot
        # cleanup. Local config import matches the existing
        # `from config import RSA_KEY_FILE` use-site pattern.
        from config import SAVES_DIR
        from api.account.character.character_repository import (
            CharacterRepository)
        from api.account.saver.account_saving_service import (
            AccountSavingService)
        self.character_repository = CharacterRepository(str(SAVES_DIR))
        self.account_saving_service = AccountSavingService(
            self.character_repository,
            persistence_registry=self.persistence_registry)
        self.logout_process = PlayerLogoutProcess(
            players=self._players,
            player_registry=self.player_registry,
            saving_service=self.account_saving_service,
            bus=self.bus,
        )
        self.input_process = PlayerInputProcess(
            comp_names=self.comp_names,
            interactions=self.interactions,
            bus=self.bus,
            dumps_loader=self.dumps_loader,
            logout_process=self.logout_process,
            players_dict=self._players,
            packet_registry=self.packet_registry,
            game=self,
        )
        # Persistence (arc S-C): loader over the S-B repository —
        # add_player's two hooks restore the entity + varps.
        from api.account.loader.account_loader import AccountLoader
        self.login_process = PlayerLoginProcess(
            players=self._players,
            player_registry=self.player_registry,
            bus=self.bus,
            combat_system=self.combat_system,
            gameframe=self.gameframe,
            varbit_store=self.varbit_store,
            zone_processor=self.zone_processor,
            logout_process=self.logout_process,
            send_rebuild_login=self._send_rebuild_login,
            read_client_packets=self.input_process._read_client_packets,
            account_loader=AccountLoader(
                self.character_repository,
                persistence_registry=self.persistence_registry),
        )

        # Multiloc resolution table — resolves multiloc base locs to
        # their current variant using player varbit/varp values.
        from api.parsers.multiloc_builder import build_multiloc_table
        self.interactions._multiloc_table = build_multiloc_table(self.loc_world.loc_types)
        from api.sailing.cargo import load_cargo_hold_loc_ids
        self.sailing_cargo_hold_loc_ids = load_cargo_hold_loc_ids(
            self.sailing_facility_definitions, self.loc_world.loc_types,
            self.interactions._multiloc_table)
        from api.sailing.dock_definitions import DOCK_LIST
        from api.sailing.port_task_tables import load_ledger_loc_ids
        self.sailing_ledger_loc_ids = load_ledger_loc_ids(
            DOCK_LIST, self.loc_world.loc_types, self.interactions._multiloc_table)

        # Reinit resolver now that entity_defs exists (for npc/obj/loc syms)
        if self.dumps_loader is not None:
            init_resolver(self.dumps_loader, self.entity_defs)

        # Magic spell registry — spells loaded from cache params via the
        # spellbook enums (OpenRune MagicSpellRegistry). Must init before
        # load_plugins: content plugins iterate combat_spells() at startup.
        from api.spells.magic_spell_registry import MagicSpellRegistry
        self.magic_spell_registry = MagicSpellRegistry()
        if self.dumps_loader is not None:
            self.magic_spell_registry.init(self.dumps_loader,
                                           self.entity_defs)
        else:
            logger.warning("magic_spell_registry not initialized — "
                           "dumps_loader unavailable")

        # Rune validation system — six repositories (OpenRune
        # spells-runes) + MagicRuneManager (attemptCast / canCastSpell /
        # hasRunes / delReqs). Replaces combat_magic_ops._consume_runes.
        from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
        from api.spells_runes.magic_rune_repos import init_rune_repositories
        if self.dumps_loader is not None:
            _rune_repos = init_rune_repositories(self.dumps_loader,
                                                 self.entity_defs)
            self.magic_rune_manager = MagicRuneManager(
                entity_defs=self.entity_defs, **_rune_repos)
        else:
            self.magic_rune_manager = None
            logger.warning("magic_rune_manager not initialized — "
                           "dumps_loader unavailable")

        # Attack layer (OpenRune SpellAttackRegistry / WeaponRegistry +
        # managers). Registries are empty at boot — content plugins
        # register implementations at startup (elemental_spells,
        # powered staff item plugins).
        from api.combat.attack_registry import (
            SpellAttackRegistry, SpellAttackRepository, WeaponRegistry,
            WeaponRepository)
        self.spell_attack_registry = SpellAttackRegistry()
        self.spell_attack_repo = SpellAttackRepository(
            self.spell_attack_registry)
        self.weapon_registry = WeaponRegistry()
        self.weapon_repo = WeaponRepository(self.weapon_registry,
                                            self.entity_defs)
        if self.magic_rune_manager is not None:
            from api.combat.attack_manager import (SpellAttackManager,
                                                   WeaponAttackManager)
            # Phase 6 PvN magic formula services (attribute collectors
            # shared by accuracy and max-hit, like OpenRune's DI graph).
            import random as _random
            from api.combat.combat_formulas.combat_attributes import (
                CombatMagicAttributeCollector, CombatNpcAttributeCollector)
            from api.combat.combat_formulas.pvn_formulas import (
                PvNMagicAccuracy, PvNMagicMaxHit)
            _magic_attrs = CombatMagicAttributeCollector(
                self.combat_system.equipment)
            _npc_attrs = CombatNpcAttributeCollector()
            self.pvn_magic_accuracy = PvNMagicAccuracy(
                random=_random,
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                magic_attributes=_magic_attrs,
                npc_attributes=_npc_attrs)
            self.pvn_magic_max_hit = PvNMagicMaxHit(
                random=_random,
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                magic_attributes=_magic_attrs,
                npc_attributes=_npc_attrs)
            # --- Ranged formula services ---
            from api.combat.combat_formulas.combat_attributes import (
                CombatRangedAttributeCollector)
            from api.combat.combat_formulas.pvn_formulas import (
                PvNRangedAccuracy, PvNRangedMaxHit)
            _ranged_attrs = CombatRangedAttributeCollector(
                self.combat_system.equipment)
            self.pvn_ranged_accuracy = PvNRangedAccuracy(
                random=_random,
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                ranged_attributes=_ranged_attrs,
                npc_attributes=_npc_attrs)
            self.pvn_ranged_max_hit = PvNRangedMaxHit(
                random=_random,
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                ranged_attributes=_ranged_attrs,
                npc_attributes=_npc_attrs)
            # Attach to npc_combat so swing_ranged can discover them
            self.combat_system.npc_combat._pvn_ranged_accuracy = (
                self.pvn_ranged_accuracy)
            self.combat_system.npc_combat._pvn_ranged_max_hit = (
                self.pvn_ranged_max_hit)

            self.spell_attack_manager = SpellAttackManager(
                rune_manager=self.magic_rune_manager,
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                accuracy=self.pvn_magic_accuracy,
                max_hit=self.pvn_magic_max_hit)
            self.weapon_attack_manager = WeaponAttackManager(
                equipment=self.combat_system.equipment,
                npc_combat=self.combat_system.npc_combat,
                spell_attack_manager=self.spell_attack_manager,
                accuracy=self.pvn_magic_accuracy,
                max_hit=self.pvn_magic_max_hit)
        else:
            self.spell_attack_manager = None
            self.weapon_attack_manager = None
            self.pvn_magic_accuracy = None
            self.pvn_magic_max_hit = None
            self.pvn_ranged_accuracy = None
            self.pvn_ranged_max_hit = None
            logger.warning("attack managers not initialized — "
                           "magic_rune_manager unavailable")

        # Autocast weapon/spell compatibility service (OpenRune
        # api/spells-autocast — AutocastSpells + AutocastWeapons).
        # Used by the combat-tab picker, equipment-change revalidation,
        # and combat_attack_resolver.resolve_autocast_spell.
        from api.spells_autocast.autocast_weapons import init_autocast_weapons
        if (self.magic_spell_registry is not None
                and self.entity_defs is not None):
            self.autocast_weapons = init_autocast_weapons(
                self.magic_spell_registry,
                self.combat_system.equipment,
                self.entity_defs)
        else:
            self.autocast_weapons = None
            logger.warning("autocast_weapons not initialized — "
                           "magic services unavailable")

        # Item plugins register the charge fields and variant pairs they own.
        from api.obj_charges.obj_charges import CombatChargeManager, ObjChargeManager
        self.obj_charges = ObjChargeManager(
            equip_ctx=getattr(self.combat_system, "equip_ctx", None))
        self.combat_charges = CombatChargeManager(self.obj_charges)

        # Pass EventBus to interaction dispatcher so it can publish events
        self.interactions.bus = self.bus

        # Load content plugins — self-registering scripts under content/
        load_plugins("content", self.bus, self)

        # Verify every declared UI id against osrs-dumps before anything
        # can use one. rsmod does the equivalent in
        # ComponentReferenceResolver and fails on CacheTypeHashMismatch;
        # a stale component id shows up as a dead button, which is
        # miserable to trace, so it is worth catching at boot.
        refs.verify(self.dumps_loader)

        # Plain toggles + settings dropdowns, registered AFTER content
        # plugins so a plugin handler always wins (if_absent semantics).
        _n = refs.register_toggles(self.bus, on_if_button_id_if_absent)
        _n += refs.register_dropdowns(self.bus, on_if_button_id_if_absent)
        logger.info(
            f"refs: {_n}/{len(refs.TOGGLES) + len(refs.DROPDOWNS)} "
            f"toggles+dropdowns on bus (rest claimed by plugins)")

        # Music track definitions (dbrow id → midi id) for the jukebox.
        self.music_defs = MusicDefs(dumps_path).load()
        # Region → track index mapping for area music.
        # Source: GregHib/void music_tracks.toml (602 regions, 645 tracks).
        import json
        from config import DATA_DIR
        _region_candidates = [
            DATA_DIR / "music_regions.json",
            Path(__file__).parent / "music_regions.json",
            RUNELITE_HOME / "data" / "music_regions.json",
        ]
        self._region_tracks = {}  # {region_id: [track_index, ...]}
        for rp in _region_candidates:
            if rp.exists():
                with open(rp) as f:
                    raw = json.load(f)
                    self._region_tracks = {int(k): v for k, v in raw.items()}
                logger.info(f"Loaded {len(self._region_tracks)} music regions from {rp}")
                break
        if not self._region_tracks:
            logger.warning("music_regions.json not found — area music disabled")

        # Music system (Phase 4) — the seven _music* methods now live on
        # MusicSystem in content/music_plugin.py; the plugin's buttons
        # route through self.music, PlayerMainProcess ticks it.
        self.music = MusicSystem(self.music_defs, self._region_tracks)
        # Per-player tick processors (Phase 4)
        self.build_area_processor = PlayerBuildAreaProcessor(self.map_loader)
        self.main_process = PlayerMainProcess(
            bus=self.bus,
            combat_system=self.combat_system,
            map_loader=self.map_loader,
            music=self.music,
        )
        self.post_tick_process = PlayerPostTickProcess(
            zone_processor=self.zone_processor,
            player_registry=self.player_registry,
            logout_process=self.logout_process,
            build_area=self.build_area_processor,
            bus=self.bus,
        )

    def allocate_player_index(self) -> int:
        return self.login_process.allocate_player_index()

    async def add_player(self, session: PlayerSession):
        """Delegates to PlayerLoginProcess (Phase 3)."""
        try:
            await self.login_process.add_player(session)
        except (Exception, asyncio.CancelledError):
            self.logout_process.queue_logout(session, reason="login_setup_failed")
            raise

    async def _send_rebuild_login(self, session: PlayerSession, x: int, y: int,
                                  level: int = 0):
        """
        Send REBUILD_LOGIN via REBUILD_NORMAL_V3.
        Contains GPI init block + world area + zone coords. `level`
        defaults to 0 so existing call sites are unchanged (shim rule);
        the persistence path passes the restored plane.
        """
        prot, payload = rebuild_login(
            player_index=session.player_index,
            coord_x=x,
            coord_z=y,
            level=level,
            world_area=0,
            registry=self.player_registry,
        )
        packet = send_packet(session, prot, payload, "REBUILD_LOGIN")
        await session.writer.drain()
        session.rebuild_sent = True
        logger.info(
            f"[{session.username}] rebuild_sent=True set "
            f"(packet_count_so_far={session.packet_writer.packet_count})"
        )
        session.spawn_x = x
        session.spawn_z = y
        session.cur_x = x
        session.cur_z = y
        session.cur_level = level
        session._collision_ref = self.map_loader.collision
        session._loc_types_ref = self.map_loader._ensure_loc_types()
        session.build_center_x = x
        session.build_center_z = y
        # Load collision for the login area — server startup only
        # preloads Lumbridge; returning players at other coords need
        # their mapsquares loaded before step_validator runs or every
        # tile reads as fully blocked (DEFAULT_COLLISION_FLAG = -1).
        self.map_loader.load_area(x, y, radius=80)
        logger.info(
            f"Sent REBUILD_LOGIN to '{session.username}': "
            f"pos=({x},{y}) payload={len(payload)}B packet={len(packet)}B"
        )
        logger.info(f"  REBUILD first 16 bytes: {packet[:16].hex()}")

    # Client read loop + packet handlers moved to
    # engine/process/player_input_process.py; _send_message_game is
    # module-level send_message_game there. The seven _music* methods
    # moved to MusicSystem in content/music_plugin.py. (Phase 4)

    async def start_tick_loop(self):
        """Start the 600ms game tick loop (delegates to GameCycle)."""
        if self.game_cycle is None:
            from functools import partial
            from api.sailing.boat_manager import integrate_boats
            from content.skills.sailing.sailing_helm import tick_helm

            self.game_cycle = GameCycle(
                npc_world=self.npc_world,
                loc_world=self.loc_world,
                logout_process=self.logout_process,
                input_process=self.input_process,
                main_process=self.main_process,
                post_tick_process=self.post_tick_process,
                players=self._players,
                login_process=self.login_process,
                bus=self.bus,
                combat_system=self.combat_system,
                boat_tick=partial(integrate_boats, map_loader=self.map_loader,
                                  after_move=tick_helm),
            )
        await self.game_cycle.start()

    async def stop_tick_loop(self):
        if self.game_cycle:
            await self.game_cycle.stop()

    @property
    def tick(self) -> int:
        """Current mapClock — R3 combat vars. Owned by GameCycle."""
        return self.game_cycle.tick if self.game_cycle else 0

    # _process_tick_logic moved to engine/process/player_main_process.py
    # Build-area transitions run in PlayerPostTickProcess.

    # _process_tick_encode moved to engine/process/
    # player_post_tick_process.py as PlayerPostTickProcess.process;
    # the postTick sub-phase ordering lives there too. (Phase 5)


# ---------------------------------------------------------------------------
# Main server — listens and dispatches JS5 vs game connections
# ---------------------------------------------------------------------------

class OsrsServer:
    """
    Combined JS5 cache server + game server.
    Single port, connection type determined by first byte from client.
    """

    def __init__(
        self,
        cache_dir: Path,
        host: str = "0.0.0.0",
        port: int = 43594,
        revision: int = CURRENT_REVISION,
        rsa_key_path: Optional[Path] = None,
    ):
        require_current_revision(revision)
        self.host = host
        self.port = port
        self.revision = revision
        self.cache = CacheStore(cache_dir)
        # Load XTEA keys for map region decryption
        # Look in cache dir first, then RuneLite's cache directory
        from config import DATA_DIR
        xtea_candidates = [
            cache_dir / "xtea.json",
            DATA_DIR / "xtea.json",
            RUNELITE_HOME / "cache" / "xtea.json",
        ]
        self.xtea_store = None
        for xtea_path in xtea_candidates:
            if xtea_path.exists():
                self.xtea_store = XteaKeyStore.from_file(xtea_path)
                logger.info(f"Loaded {self.xtea_store.key_count} XTEA keys from {xtea_path}")
                break
        if self.xtea_store is None:
            logger.warning(f"No xtea.json found in {[str(p) for p in xtea_candidates]}")
        self.game = GameServer(self.cache, revision, xtea_store=self.xtea_store)
        self._server: Optional[asyncio.AbstractServer] = None

        # Load RSA key
        if rsa_key_path is None:
            from config import RSA_KEY_FILE
            rsa_key_path = RSA_KEY_FILE
        self.rsa_key = load_or_generate_rsa_key(rsa_key_path)
        logger.info(f"Server RSA modulus: {get_modulus_hex(self.rsa_key)[:32]}...")

    async def start(self):
        """Start the server."""
        self._server = await asyncio.start_server(
            self._on_connect, self.host, self.port,
        )
        await self.game.start_tick_loop()
        logger.info(f"OSRS Server listening on {self.host}:{self.port}")
        logger.info(f"  Revision: {self.revision}")
        logger.info(f"  Cache: {self.cache.cache_dir}")

    async def stop(self):
        await self.game.stop_tick_loop()
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        self.cache.close()

    async def _on_connect(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ):
        """Dispatch based on first byte: 14=game, 15=JS5."""
        peer = writer.get_extra_info("peername")
        sock = writer.get_extra_info("sockname")
        # Disable Nagle's algorithm — every write() sends immediately.
        # Required for inter-tick packets (e.g. call_later DELs) to
        # reach the client before the next tick's bulk data.
        raw_sock = writer.get_extra_info("socket")
        if raw_sock is not None:
            raw_sock.setsockopt(
                socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            first_byte = await asyncio.wait_for(reader.readexactly(1), timeout=30)
            opcode = first_byte[0]
            opcode_name = {14: "GAME_LOGIN", 15: "JS5"}.get(opcode, f"UNKNOWN({opcode})")
            log_fn = logger.debug if opcode == 15 else logger.info
            log_fn(
                f"Connection: {peer[0]}:{peer[1]} → :{sock[1]}  opcode={opcode} ({opcode_name})"
            )

            if opcode == 15:
                await handle_js5(reader, writer, self.cache, self.revision)
            elif opcode == 14:
                await handle_game_login(
                    reader, writer, self.rsa_key, self.revision, self.game,
                )
            else:
                logger.warning(f"Unknown connection opcode: {opcode}")
                writer.close()

        except asyncio.TimeoutError:
            logger.debug(f"Connection from {peer} timed out (no opcode in 30s)")
            writer.close()
        except Exception as e:
            logger.error(f"Connection error from {peer}: {e}")
            import traceback
            traceback.print_exc()
            try:
                writer.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Standalone entry point
# ---------------------------------------------------------------------------

async def run_server(cache_dir: str, port: int = 43594, revision: int = CURRENT_REVISION):
    """Run the server standalone."""
    server = OsrsServer(
        cache_dir=Path(cache_dir),
        port=port,
        revision=revision,
    )
    await server.start()

    try:
        await asyncio.Event().wait()  # run forever
    except KeyboardInterrupt:
        pass
    finally:
        await server.stop()


if __name__ == "__main__":
    import argparse
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="OSRS Game Server")
    parser.add_argument("--cache", required=True, help="Path to cache directory (contains main_file_cache.*)")
    parser.add_argument("--port", type=int, default=43594, help="Server port (default 43594)")
    parser.add_argument("--revision", type=int, choices=(CURRENT_REVISION,), default=CURRENT_REVISION, help="Game revision")
    args = parser.parse_args()

    asyncio.run(run_server(args.cache, args.port, args.revision))
