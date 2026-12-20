"""Regression coverage for revision 243 startup definition mismatches."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.cache.enum_type import load_enum
from api.combat.combat_weapon.special_attack_registry import SpecialAttackRegistry
from api.grand_exchange import ge_repository as repository
from api.grand_exchange.ge_offer import COLLECTION_INVS, COLLECTION_PAYOUT_SLOTS
from api.parsers.entity_defs import EntityDefs
from api.player.player import Player
from config import DATA_DIR
from content.consumables.consumable_defs import FOODS, INEDIBLE_FOODS, POTIONS
from content.consumables.consumables import ConsumablesPlugin
from content.grand_exchange import grand_exchange as ge
from content.interfaces import item_picker
from content.interfaces.tournament_supplies import tournament_supplies
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS
from engine.events.event_bus import EventBus
from engine.game.inv import verify_inv_sizes
from engine.game.obj_type_decoder import decode_all_objs, decode_obj
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from web.cache_transport import validate_cache


class StartupSourceTests(unittest.TestCase):
    def test_dump_and_spawn_precedence_and_missing_sources(self):
        import config
        from engine.game.npc_spawns import load_npc_spawns
        from engine.game.npc_world import NpcWorld

        with TemporaryDirectory() as directory:
            root = Path(directory)
            local, legacy, home = root / "data", root / "project", root / "home"
            override = root / "override"
            for path in (override, local, legacy, home):
                (path / "osrs-dumps").mkdir(parents=True)
            (home / "data").mkdir()
            paths = [override, local, legacy, home / "data"]
            for index, path in enumerate(paths):
                (path / "npc_spawns.json").write_text(json.dumps([
                    dict(npc_id=3105, x=3200 + index, z=3200, stationary=True, face_direction=512),
                    dict(npc_id=3105, x=3201, z=3200, level=2)]), encoding="utf-8")
            env = {"OSRS_DUMPS_PATH": str(override / "osrs-dumps"),
                   "NPC_SPAWNS_PATH": str(override / "npc_spawns.json")}
            with (patch.dict("os.environ", env), patch.object(config, "DATA_DIR", local),
                  patch.object(config, "RUNELITE_HOME", home), patch.object(config, "__file__", str(legacy / "config.py"))):
                for index, path in enumerate(paths):
                    with self.subTest(source=path):
                        dumps = (home if index == 3 else path) / "osrs-dumps"
                        self.assertEqual(config.resolve_dumps_path(), dumps)
                        world = NpcWorld()
                        self.assertEqual(load_npc_spawns(world), 2)
                        npc = world.get(1)
                        self.assertEqual((npc.cur_x, npc.cur_z, npc.level), (3200 + index, 3200, 0))
                        self.assertEqual((npc.wander_radius, npc.last_direction), (0, 3))
                        self.assertEqual(list(world.npcs_in_range(3200, 3200, 2)), [world.get(2)])
                        dumps.rmdir()
                        (path / "npc_spawns.json").unlink()
                self.assertEqual(config.resolve_dumps_path(), legacy / "osrs-dumps")
                with self.assertLogs("rsprox.npc_spawns", level="WARNING"):
                    self.assertEqual(load_npc_spawns(NpcWorld()), 0)

    def test_packed_spawn_reader_preserves_levels_and_local_coordinates(self):
        from engine.game.npc_spawns import decode_npc_spawn_file
        payload = bytes.fromhex("0003 051e0c21 3fff0000 10003fa3")
        self.assertEqual(decode_npc_spawn_file(payload, 50, 50),
                         [(3105, 3220, 3230, 0), (0, 3263, 3263, 3), (16291, 3200, 3200, 1)])


class StartupDefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = EntityDefs(DATA_DIR / "osrs-dumps").load()

    def test_collection_capacities_match_the_dump(self):
        self.assertEqual(verify_inv_sizes(SimpleNamespace(entity_defs=self.defs)), [])
        player = Player()
        for offer_slot, inv_id in COLLECTION_INVS.items():
            with self.subTest(inv_id=inv_id):
                inv = repository.get_collection_inv(player, offer_slot)
                self.assertEqual((inv.inv_id, inv.size, inv.stack, inv.scope),
                                 (inv_id, 3, "always", "temp"))
        self.assertEqual(COLLECTION_PAYOUT_SLOTS, 2)

    def test_character_rows_keep_slot_order_and_validate_bounds(self):
        with TemporaryDirectory() as directory:
            repo = CharacterRepository(directory)
            for inv_id in COLLECTION_INVS.values():
                with self.subTest(inv_id=inv_id):
                    rows = [{"slot": 1, "obj": 995, "count": 20},
                            {"slot": 0, "obj": 385, "count": 1}]
                    save = {"invs": [{"type": inv_id, "objs": rows}]}
                    repo.save("fixture", save)
                    player = Player()
                    CharacterApplier().apply(player, repo.load("fixture"))
                    self.assertEqual(list(player.invs[inv_id]), [(385, 1), (995, 20), None])
                    self.assertEqual(player.to_save_dict()["invs"], [])

                    rows.append({"slot": 2, "obj": 379, "count": 3})
                    repo.save("fixture", save)
                    CharacterApplier().apply(player, repo.load("fixture"))
                    self.assertEqual(list(player.invs[inv_id]), [(385, 1), (995, 20), (379, 3)])

                    for invalid in (-1, 3):
                        rows[-1]["slot"] = invalid
                        with self.assertRaisesRegex(ValueError, "outside container"):
                            CharacterApplier().apply(player, save)

    def test_exchange_storage_round_trips_all_three_slots(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "grand_exchange.json"
            path.write_text(json.dumps({"collections": {
                "fixture": {"0": [[385, 1], [995, 20]]},
            }}), encoding="utf-8")
            with patch.multiple(repository, GE_DATA_DIR=directory, GE_DATA_FILE=path,
                                offer_book={}, collection_data={}, history_data={}):
                player = Player(username="fixture")
                repository.load_ge_data()
                ge._on_player_login(player)
                inv = repository.get_collection_inv(player, 0)
                self.assertEqual(list(inv), [(385, 1), (995, 20), None])
                inv[2] = (379, 3)
                repository.save_collection_state(player)
                repository.save_ge_data()
                repository.load_ge_data()

                restored = Player(username="fixture")
                ge._on_player_login(restored)
                self.assertEqual(list(repository.get_collection_inv(restored, 0)), list(inv))

    def test_consumables_dispatch_only_food_forms(self):
        bus = EventBus()
        plugin = ConsumablesPlugin()
        with patch.object(plugin, "_eat") as eat:
            with self.assertNoLogs("rsprox.consumables", level="WARNING"):
                plugin.startup(bus, SimpleNamespace(entity_defs=self.defs))
            for obj_id in (4620, 17831, 24782, 24783, 24784, 24786, 24787):
                for op in range(1, 6):
                    self.assertFalse(bus.publish(f"held_op{op}", obj_id))
            eat.assert_not_called()
            for obj_id in (24785, 385):
                eat.reset_mock()
                self.assertTrue(bus.publish("held_op1", obj_id, obj_id=obj_id))
                eat.assert_called_once_with(obj_id=obj_id)

    def test_missing_consume_label_does_not_claim_an_unrelated_first_option(self):
        bus = EventBus()
        with patch.dict(self.defs.objs, {385: SimpleNamespace(iops={1: "Use"})}):
            with self.assertLogs("rsprox.consumables", level="WARNING") as logs:
                ConsumablesPlugin().startup(bus, SimpleNamespace(entity_defs=self.defs))
        self.assertIn("385", logs.output[0])
        self.assertFalse(bus.contains("held_op1", 385))

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_cleave_variants_match_packed_items_and_energy(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        costs = load_enum(cache, 906)
        registry = SpecialAttackRegistry()
        objects = decode_all_objs(cache)
        for symbol, obj_id, cost in (
            ("dragon_longsword", 1305, 250),
            ("bh_dragon_longsword_imbue", 27859, 150),
            ("bh_dragon_longsword_corrupted", 28033, 250),
        ):
            with self.subTest(symbol=symbol):
                definition = self.defs.objs_by_sym[symbol]
                self.assertEqual(definition.id, obj_id)
                item = objects[obj_id]
                self.assertEqual(item.name, definition.name)
                self.assertEqual(item.iop[1], "Wield")
                self.assertEqual(item.params[14], 5)
                special = registry.get_for_weapon_id(item.id)
                self.assertEqual(special.profile.name, "Cleave")
                self.assertEqual(special.energy, cost)
                self.assertEqual(costs[item.id], cost)
        for obj_id in (1306, 14744):
            with self.subTest(obj_id=obj_id):
                self.assertNotIn(obj_id, costs)
                self.assertIsNone(registry.get_for_weapon_id(obj_id))

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_picker_keeps_base_and_note_without_dump_symbols(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        files = read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 10)
        items = {i: decode_obj(i, files[i]) for i in (1305, 1306, 14744)}
        server = SimpleNamespace(entity_defs=EntityDefs(self.defs.path), obj_types=items)
        with patch.object(item_picker, "PICKER") as picker, patch.object(item_picker, "mes"):
            item_picker.open_picker(Player(), server, "dragon longsword")
        self.assertEqual(list(picker.open.call_args.args[1]), [1305, 1306])

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_packed_enums_preserve_signed_keys_and_supply_order(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        self.assertEqual(load_enum(cache, 921), {-1: "Food", 0: "Allowed", 1: "Disabled"})
        self.assertEqual(load_enum(cache, -1), {})
        server = SimpleNamespace(cache=cache)
        items = tournament_supplies._table(server)
        self.assertEqual(len(items), 648)
        self.assertEqual(items[:3], [20720, 20704, 20706])
        self.assertEqual(items[-3:], [34725, 34719, 33631])

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_cache_2796_agrees_with_dump_and_runtime(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        validate_cache(cache)

        configs = ArchiveIndex.parse(cache, 2)
        inv_types = read_group_files(cache, 2, configs, 5)
        for inv_id in COLLECTION_INVS.values():
            with self.subTest(inv_id=inv_id):
                self.assertEqual(inv_types[inv_id], bytes.fromhex("02 00 03 00"))

        # IF3 type 0 is a layer and type 4 is text. Child 54 is the next-page layer.
        widgets = read_group_files(cache, 3, ArchiveIndex.parse(cache, 3), 84)
        for child, widget_type in ((51, 0), (52, 4), (53, 4), (54, 0)):
            self.assertEqual(widgets[child][:2], bytes((255, widget_type)))

        objects = read_group_files(cache, 2, configs, 10)
        bus = EventBus()
        ConsumablesPlugin().startup(bus, SimpleNamespace(entity_defs=self.defs))
        doses = [item for potion in POTIONS for item in potion.ids]
        for obj_id in (*FOODS, *INEDIBLE_FOODS, *doses):
            with self.subTest(obj_id=obj_id):
                obj = decode_obj(obj_id, objects[obj_id])
                options = [op + 1 for op, label in sorted(obj.iop.items())
                           if label in ("Eat", "Drink", "Apply", "Crush", "Crack")]
                self.assertTrue(options)
                self.assertEqual(self.defs.objs[obj_id].iops[options[0]], obj.iop[options[0] - 1])
                self.assertTrue(bus.contains(f"held_op{options[0]}", obj_id))
        self.assertTrue(decode_obj(10476, objects[10476]).stackable)
        self.assertTrue(decode_obj(6305, objects[6305]).stackable)

        for item in ALL_BONE_DEFS.values():
            with self.subTest(obj_id=item.obj_id):
                action = "Scatter" if item.is_ash else "Bury"
                self.assertEqual(self.defs.objs[item.obj_id].raw["iop1"], action)
                self.assertEqual(decode_obj(item.obj_id, objects[item.obj_id]).iop[0], action)

        for obj_id, expected_ops in ((4620, {}), (24782, {}), (24785, {0: "Eat"})):
            with self.subTest(obj_id=obj_id):
                self.assertEqual(decode_obj(obj_id, objects[obj_id]).iop, expected_ops)
