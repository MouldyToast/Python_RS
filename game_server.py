from engine.world import WorldState, world_scope
import asyncio
import os
import socket
import logging
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Optional

from net.crypto import RSAPrivateKey, load_or_generate_rsa_key, get_modulus_hex
from net.game_login import handle_game_login
from net.js5 import handle_js5
from net.huffman import load_huffman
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
from engine.game.npc_spawns import load_npc_spawns
from engine.game.npc_world import NpcWorld
from engine.game.npc_type_decoder import decode_all_npcs
from engine.game.obj_type_decoder import decode_all_objs
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from api.parsers.sym_resolve import init_resolver
from engine.game.loc_world import LocWorld
from api.music.music_defs import MusicDefs, load_music_regions

from config import CURRENT_REVISION, RSPROX_HOME, data_file_candidates, require_current_revision, resolve_dumps_path

from engine.game.varbits import VarbitStore
from api.parsers.component_names import ComponentNames
from api.config import refs

logger = logging.getLogger("rsprox.gameserver")


def _world_workers() -> tuple[int, str]:
    """Select startup concurrency once. The loader validates the worker range."""
    override = os.environ.get("PYTHON_RS_WORLD_WORKERS")
    if override is not None:
        return int(override), "explicit"

    workers = 0
    if hasattr(sys, "_is_gil_enabled") and not sys._is_gil_enabled():
        try:
            cpus = getattr(os, "process_cpu_count", os.cpu_count)()
        except (OSError, NotImplementedError):
            cpus = None
        if cpus is not None and cpus > 1:
            workers = min(4, cpus)
    return workers, "automatic"


class GameServer(WorldState):
    """
    Core game server with a 600ms tick loop.

    After login, the server must send a REBUILD_LOGIN packet telling the
    client which map region to load. Then it enters the game tick loop
    where it processes client packets and sends world state updates.
    """

    def __init__(self, cache: CacheStore, revision: int = CURRENT_REVISION):
        require_current_revision(revision)
        super().__init__()
        with world_scope(self):
            self._initialize(cache, revision)

    def _initialize(self, cache, revision):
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
        # Multi-player: shared registry for PLAYER_INFO encoding
        from net.player_registry import PlayerRegistry
        self.player_registry = PlayerRegistry(huffman=load_huffman(cache))
        # Tick loop — engine/game_cycle.py (GameCycle.kt). Created in
        # start_tick_loop, once npc_world/loc_world exist. The mapClock
        # lives on it; see the `tick` property below.
        self.game_cycle: Optional[GameCycle] = None

        # Finish the static world before scripts, actors and network listeners.
        loader = GameMapLoader(cache)
        self.world_workers, self.world_worker_source = _world_workers()
        logger.info("Static world preparation workers=%d source=%s",
                    self.world_workers, self.world_worker_source)
        loader.prepare_world(workers=self.world_workers)
        self.map_loader = loader

        # Instance region manager (Wave 1) — owns the zone-copy map
        # read by REBUILD_REGION_V2; see api/instances/instance_region.py
        from api.instances.instance_region import InstanceRegionManager
        self.instance_regions = InstanceRegionManager(self.map_loader)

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
        # Created here (before process construction + script startup) so
        # both the processes and the plugins see the same instances.
        from engine.packet_handler_registry import PacketHandlerRegistry
        from api.account.character.persistence_registry import (
            PersistenceRegistry)
        self.packet_registry = PacketHandlerRegistry()
        self.persistence_registry = PersistenceRegistry()
        # skill_registry — gathering/production tables plus op-verb
        # routing, filled by SkillPlugin subclasses during
        # script startup.
        from api.skills.skill_registry import SkillRegistry
        self.skill_registry = SkillRegistry()

        # Component names — resolve button clicks to human-readable names
        sym_path = Path(__file__).parent / "component.sym"
        self.comp_names = ComponentNames(sym_path if sym_path.exists() else None)

        dumps_path = resolve_dumps_path()
        logger.info(f"osrs-dumps path: {dumps_path}")
        from api.parsers.dumps_loader import DumpsLoader
        from api.cache.inv_type import load_inv_capacities
        from engine.game.inv import verify_inv_sizes

        inv_capacities = load_inv_capacities(self.cache)
        verify_inv_sizes(inv_capacities)
        self.dumps_loader = DumpsLoader(dumps_path).load(
            self.varbit_store, inv_capacities=inv_capacities, cache=self.cache)
        music_defs = MusicDefs(dumps_path).load(db, symbols=self.dumps_loader)
        init_resolver(self.dumps_loader)

        # NPC definitions and spawns share the prepared collision map.
        self.entity_defs = EntityDefs(dumps_path).load()
        npc_types = decode_all_npcs(self.cache)
        self.npc_world = NpcWorld(entity_defs=self.entity_defs,
                                  collision=self.map_loader.collision,
                                  npc_types=npc_types)

        self.obj_types = decode_all_objs(self.cache)
        load_npc_spawns(self.npc_world)

        from api.instances.instance_manager import InstanceManager
        self.instance_manager = InstanceManager(self)

        # Ground item registry [OR: ObjRegistry/ObjRepository] —
        # server-side state for items on the ground + the OBJ_ADD/
        # OBJ_DEL wire. Before script startup so api/obj_plugin/obj_take.py
        # can read server.ground_objs at startup.
        from engine.game.ground_obj import GroundObjRegistry
        self.ground_objs = GroundObjRegistry(self.obj_types)
        self.instance_regions.ground_objs = self.ground_objs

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
        self.instance_regions.loc_world = self.loc_world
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
            varbit_names=self.dumps_loader.varbit_names, inv_capacities=inv_capacities,
            dbrow_names=self.dumps_loader.dbrow_names,
            loc_types=self.loc_world.loc_types, multiloc_table=self.interactions._multiloc_table,
        )
        del db

        # Magic spell registry — spells loaded from cache params via the
        # spellbook enums (OpenRune MagicSpellRegistry). Must init before
        # script startup: content plugins iterate combat_spells() at startup.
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

        region_tracks = load_music_regions(data_file_candidates("music_regions.json"))
        self.music = MusicSystem(music_defs, region_tracks)

        plugins.start(self.bus, self)
        self.special_attack_registry.validate()

        refs.verify(self.dumps_loader)

        # Per-player tick processors (Phase 4)
        self.main_process = PlayerMainProcess(
            players=self._players,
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
                world=self,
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
        *,
        rsa_key: Optional[RSAPrivateKey] = None,
    ):
        require_current_revision(revision)
        if rsa_key is not None and rsa_key_path is not None:
            raise ValueError("Supply either rsa_key or rsa_key_path")
        if rsa_key is None:
            if rsa_key_path is None:
                from config import RSA_KEY_FILE
                rsa_key_path = RSA_KEY_FILE
            rsa_key = load_or_generate_rsa_key(rsa_key_path)
        self.rsa_key = rsa_key
        self.host = host
        self.port = port
        self.revision = revision
        self.cache = CacheStore(cache_dir)
        try:
            with self.cache.startup_config():
                self.game = GameServer(self.cache, revision)
        except BaseException:
            self.cache.close()
            raise
        self._server: Optional[asyncio.AbstractServer] = None
        self._fallback = None
        self._handlers = set()
        self._stopping = False

        logger.info(f"Server RSA modulus: {get_modulus_hex(self.rsa_key)[:32]}...")

    async def start(self):
        """Start the server."""
        try:
            self._server = await asyncio.start_server(
                self._on_connect, self.host, self.port,
            )
            await self.game.start_tick_loop()
        except BaseException:
            # Launchers do not receive the server until start succeeds.
            await self.stop()
            raise
        logger.info(f"OSRS Server listening on {self.host}:{self.port}")
        logger.info(f"  Revision: {self.revision}")
        logger.info(f"  Cache: {self.cache.cache_dir}")

    async def listen_fallback(self, port):
        self._fallback = await asyncio.start_server(self._on_connect, self.host, port)

    async def stop(self):
        if self._stopping:
            return
        self._stopping = True
        # Unwind in reverse order even if an earlier shutdown step fails.
        async with AsyncExitStack() as cleanup:
            cleanup.callback(self.cache.close)
            listeners = [s for s in (self._server, self._fallback) if s]
            for listener in listeners:
                cleanup.push_async_callback(listener.wait_closed)
            cleanup.callback(self._shutdown_world)
            cleanup.push_async_callback(self._cancel_handlers)
            cleanup.push_async_callback(self.game.stop_tick_loop)
            for listener in listeners:
                cleanup.callback(listener.close)

    async def _cancel_handlers(self):
        handlers = list(self._handlers)
        for task in handlers:
            task.cancel()
        await asyncio.gather(*handlers, return_exceptions=True)

    def _shutdown_world(self):
        from api.cheat.bot import clear_bots

        with world_scope(self.game):
            try:
                self.game.logout_process.shutdown()
            finally:
                clear_bots(self.game)

    async def _on_connect(self, reader, writer):
        if self._stopping:
            writer.close()
            return
        task = asyncio.current_task()
        self._handlers.add(task)
        try:
            with world_scope(self.game):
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
    try:
        (RSPROX_HOME / "modulus.txt").write_text(get_modulus_hex(server.rsa_key))
        await server.start()
        await asyncio.Event().wait()  # run forever
    except KeyboardInterrupt:
        pass
    finally:
        await server.stop()


if __name__ == "__main__":
    import argparse
    from api.cache.cache_installer import prepare_cache
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="OSRS Game Server")
    parser.add_argument("--cache",
                        help="Path to OSRS cache directory (default: project cache/)")
    parser.add_argument("--port", type=int, default=43594, help="Server port (default 43594)")
    parser.add_argument("--revision", type=int, choices=(CURRENT_REVISION,), default=CURRENT_REVISION, help="Game revision")
    args = parser.parse_args()

    try:
        cache_path = prepare_cache(args.cache)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    asyncio.run(run_server(str(cache_path), args.port, args.revision))
