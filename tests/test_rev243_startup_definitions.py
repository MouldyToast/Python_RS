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
from api.config.refs import components
from api.grand_exchange import ge_repository as repository
from api.grand_exchange.ge_offer import COLLECTION_INVS, COLLECTION_PAYOUT_SLOTS
from api.parsers.entity_defs import EntityDefs
from api.player.player import Player
from config import DATA_DIR
from content.interfaces import equipment_tab
from content.consumables.consumable_defs import FOODS, INEDIBLE_FOODS, POTIONS
from content.consumables.consumables import ConsumablesPlugin
from content.grand_exchange import grand_exchange as ge
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS
from engine.events.event_bus import EventBus
from engine.game.inv import verify_inv_sizes
from engine.game.obj_type_decoder import decode_obj
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from web.cache_transport import validate_cache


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

    def test_equipment_speed_text_targets(self):
        self.assertEqual(components.equipment_tooltip[:2], (84, 51))
        with patch.object(equipment_tab, "_set_text") as set_text:
            equipment_tab._update_bonuses(Player(), None)
        texts = {comp[:2]: label for _, comp, label in
                 (call.args for call in set_text.call_args_list)}
        self.assertEqual(texts[(84, 52)], "Base: 2.4s")
        self.assertEqual(texts[(84, 53)], "Actual: 2.4s")
        self.assertNotIn((84, 54), texts)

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
