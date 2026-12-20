import asyncio
import os
import socket
import logging
from pathlib import Path
from typing import Optional

from net.crypto import load_or_generate_rsa_key, get_modulus_hex
from net.game_login import handle_game_login
from net.js5 import handle_js5
from net.player_info import PlayerInfoState
from api.cache.cache_store import CacheStore
from engine.map.map_loader import GameMapLoader
from engine.game_cycle import GameCycle
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.process.player_login_process import PlayerLoginProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_input_process import PlayerInputProcess, send_message_game
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_post_tick_process import PlayerPostTickProcess
from api.music.music_system import MusicSystem
from api.config.gameframe_loader import GameframeLoader
from api.parsers.entity_defs import EntityDefs
from net import player_session
from engine.game.npc_world import NpcWorld
from engine.game.npc_type_decoder import decode_all_npcs
from engine.game.obj_type_decoder import decode_all_objs, load_spec_energy
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.events.event_bus import EventBus, PluginScan
from api.parsers.sym_resolve import init_resolver
from engine.game.loc_world import LocWorld
from api.music.music_defs import MusicDefs, load_music_regions

from config import CURRENT_REVISION, RUNELITE_HOME, require_current_revision

from engine.game.varbits import VarbitStore
from api.parsers.component_names import ComponentNames
from api.config import refs

logger = logging.getLogger("rsprox.gameserver")


class GameServer:
    """
    Core game server with a 600ms tick loop.

    After login, the server must send a REBUILD_LOGIN packet telling the
    client which map region to load. Then it enters the game tick loop
    where it processes client packets and sends world state updates.
    """

    def __init__(self, cache: CacheStore, revision: int = CURRENT_REVISION):
        require_current_revision(revision)
        self.cache = cache
        from api.cache.db_repository import DbRepository
        from api.cache.catalog_tables import read_catalog_tables
        from api.cache.world_entity_repository import WorldEntityRepository
        from api.sailing.sailing_content import load_sailing_content, validate_sailing_boat_scenes
        self.world_entity_types = WorldEntityRepository(cache)
        validate_sailing_boat_scenes(self.world_entity_types)
        db = DbRepository(cache)
        self.omnishop_tables = read_catalog_tables(db, 39, 40, 41)
        self.revision = revision
        self._players: dict[int, player_session.PlayerSession] = {}
        # World-visible FX (projectiles/spotanims): output.py filters
        # broadcast recipients from the live session dict. Module
        # global set once at boot — same pattern as
        # PlayerInfoState.huffman.
        from api.player_output import output as _fx_out
        _fx_out._SESSIONS = self._players
        # Multi-player: shared registry for PLAYER_INFO encoding
        from net.player_registry import PlayerRegistry
        self.player_registry = PlayerRegistry()
        # Tick loop — engine/game_cycle.py (GameCycle.kt). Created in
        # start_tick_loop, once npc_world/loc_world exist. The mapClock
        # lives on it; see the `tick` property below.
        self.game_cycle: Optional[GameCycle] = None

        # Collision map — loads terrain + locs from cache
        self.map_loader = GameMapLoader(cache)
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
        from api.parsers.dumps_loader import DumpsLoader
        self.dumps_loader = DumpsLoader(dumps_path).load()
        init_resolver(self.dumps_loader)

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
        self.npc_world = NpcWorld(entity_defs=self.entity_defs,
                                  collision=self.map_loader.collision,
                                  npc_types=npc_types)

        # OBJ type decoder — binary cache data for all items.
        # Marry sym names from entity_defs, then load special attack
        # energy costs from enum 906.
        self.obj_types = decode_all_objs(self.cache)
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

        from api.instances.instance_manager import init_instance_manager
        self.instance_manager = init_instance_manager(self.instance_regions, self)

        # Ground item registry [OR: ObjRegistry/ObjRepository] —
        # server-side state for items on the ground + the OBJ_ADD/
        # OBJ_DEL wire. Before load_plugins so api/obj_plugin/obj_take.py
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

        from api.combat.combat import CombatSystem
        self.combat_system = CombatSystem(self)
        self.npc_world.npc_combat = self.combat_system.npc_combat
        from api.combat.combat_weapon.special_attack_registry import SpecialAttackRegistry
        self.special_attack_registry = SpecialAttackRegistry()
        self.combat_system.equipment.special_attack_registry = self.special_attack_registry

        # NPC content loader (sittings 2+4) — Layer-1 injection from
        # the generated content/npcs files: attributes -> overlay
        # params (65432/65433/65434/65392), elemental weakness ->
        # (65404, 65405), wiki stats -> NpcCombatDefs.file_stats — and
        # duty (b): behavior spec registration (spell_caster tier +
        # hand-written specs) into the api/bosses encounter registry.
        # `server=self` feeds RSCM sym resolution (sym_resolve needs
        # dumps_loader, wired above). Also registers ::npcattrs.
        from api.npc.npc_content_loader import load_npc_content
        from api.combat.death.npc_death_hooks import NpcDeathHooks
        from api.npc.drop_roll import DropTableRegistry
        self.npc_death_hooks = NpcDeathHooks()
        self.drop_table_registry = DropTableRegistry()
        plugins = PluginScan()
        plugins.bind(self)
        load_npc_content(self.entity_defs, self.combat_system.npc_combat,
                         server=self, scan=plugins)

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
        from api.account.loader.account_loader import AccountLoader
        self.build_area_processor = PlayerBuildAreaProcessor(self.map_loader)
        self.login_process = PlayerLoginProcess(
            players=self._players,
            player_registry=self.player_registry,
            bus=self.bus,
            combat_system=self.combat_system,
            gameframe=self.gameframe,
            varbit_store=self.varbit_store,
            build_area=self.build_area_processor,
            logout_process=self.logout_process,
            read_client_packets=self.input_process._read_client_packets,
            account_loader=AccountLoader(
                self.character_repository,
                persistence_registry=self.persistence_registry),
        )

        # Multiloc resolution table — resolves multiloc base locs to
        # their current variant using player varbit/varp values.
        from api.parsers.multiloc_builder import build_multiloc_table
        self.interactions._multiloc_table = build_multiloc_table(self.loc_world.loc_types)
        self.sailing_content = load_sailing_content(
            self.cache, db, self.omnishop_tables, npc_types=npc_types,
            obj_types=self.obj_types, dumps_path=dumps_path,
            loc_types=self.loc_world.loc_types, multiloc_table=self.interactions._multiloc_table,
        )
        del db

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

        region_tracks = load_music_regions((
            DATA_DIR / "music_regions.json",
            Path(__file__).parent / "music_regions.json",
            RUNELITE_HOME / "data" / "music_regions.json",
        ))
        self.music = MusicSystem(MusicDefs(dumps_path).load(), region_tracks)

        plugins.start(self.bus, self)
        self.special_attack_registry.validate()

        refs.verify(self.dumps_loader)

        # Per-player tick processors (Phase 4)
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
        self.game = GameServer(self.cache, revision)
        self._server: Optional[asyncio.AbstractServer] = None
        self._fallback = None
        self._handlers = set()
        self._stopping = False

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

    async def listen_fallback(self, port):
        self._fallback = await asyncio.start_server(self._on_connect, self.host, port)

    async def stop(self):
        if self._stopping:
            return
        self._stopping = True
        listeners = [server for server in (self._server, self._fallback) if server]
        for server in listeners:
            server.close()
        await self.game.stop_tick_loop()
        handlers = list(self._handlers)
        for task in handlers:
            task.cancel()
        await asyncio.gather(*handlers, return_exceptions=True)
        try:
            self.game.logout_process.shutdown()
            for server in listeners:
                await server.wait_closed()
        finally:
            self.cache.close()

    async def _on_connect(self, reader, writer):
        if self._stopping:
            writer.close()
            return
        task = asyncio.current_task()
        self._handlers.add(task)
        try:
            await self._dispatch(reader, writer)
        except asyncio.CancelledError:
            writer.close()
            raise
        except (asyncio.IncompleteReadError, OSError):
            writer.close()
        except Exception:
            logger.exception("Connection failed")
            writer.close()
        finally:
            self._handlers.discard(task)

    async def _dispatch(self, reader, writer):
        peer = writer.get_extra_info("peername")
        sock = writer.get_extra_info("sockname")
        raw_sock = writer.get_extra_info("socket")
        if raw_sock is not None:
            raw_sock.setsockopt(
                socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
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
                reader, writer, self.rsa_key, self.revision,
                self.game.login_process, self.game.character_repository,
            )
        else:
            logger.warning(f"Unknown connection opcode: {opcode}")
            writer.close()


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
