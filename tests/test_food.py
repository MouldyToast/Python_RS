from engine.world import current_world
from collections import deque
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.account.character.character_repository import CharacterRepository
from api.account.loader.account_loader import AccountLoader
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.saver.account_saving_service import AccountSavingService
from api.bosses.runtime.effect_interpreter import EffectInterpreter
from api.bosses.spec.effect import Poison
from api.combat.combat import CombatSystem
from api.inv_plugin.inventory_api import inv_add_or_drop, inv_grant
from api.obj_charges.obj_charges import ObjChargeManager
from api.inv_plugin.combat_equipment_ops import EquipCtx
from api.combat.combat_commons.dragonfire_protection import CHROMATIC, METAL, WYVERN_ICE, resolve_max_hit
from api.combat.combat_commons.types import CombatState, IncomingHit
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.combat.combat_weapon.special_attack_energy import adjusted_cost
from api.combat.hit.player_hit_processor import apply_incoming_hits, apply_typeless_hit
from api.config.refs import varbits
from api.mechanics.toxins.player_poison import cure_poison, process_poison, try_poison, try_venom
from api.instances.instance_manager import InstanceManager
from engine.routefinder.collision_map import CollisionFlagMap
from api.npc.npc_info import NpcInfoState
from api.player_output.dialogs import register_dialog_packets
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import MAINMODAL, SIDEMODAL, if_close_sub, if_open_main_modal, translate_target
from api.stats.stats import (
    STAT_ATTACK, STAT_DEFENCE, STAT_HITPOINTS, STAT_PRAYER, STAT_SAILING,
    STAT_CRAFTING, STAT_MAGIC, STAT_RANGED, STAT_STRENGTH, init_stats, xp_for_level,
)
from content.skills.construction.rooms.superior_garden import _pool_drink
from content.bosses.toa import toa_mechanics, toa_party, toa_scaling
from content.bosses.toa.instance import ToaInstanceScript
from content.bosses.vorkath.mechanics import dragon_breath
from content.combat.spec_attacks import try_spec_attack
from content.grand_exchange.item_sets import ItemSetsPlugin
from content.items.skillcapes import SkillcapePlugin
from content.npcs import poison_scorpion
from content.items.tumekens_shadow import TumekensShadowChargingPlugin
from content.skills.thieving.thieving import ThievingPickpocketPlugin
from content.skills.cooking.cooking_combo import CookingComboPlugin, _Combo
from content.skills.crafting.crafting import CraftingPlugin
from content.skills.fletching.fletching import FletchingPlugin
from content.skills.fletching.fletching_defs import ARROWS
from content.skills.herblore.herblore import HerblorePlugin
from content.skills.herblore.herblore_defs import HerbTar
from content.skills.prayer.ectofuntus import EctofuntusScript, OBJ_ECTOTOKEN, OBJ_BUCKET_EMPTY, OBJ_POT_EMPTY
from content.skills.runecrafting.runecrafting import RunecraftingPlugin
from content.skills.smithing.smithing import SmithingPlugin
from content.skills.hunter.hunter import HunterPlugin, _Trap
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game import teleport
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import INV_INVENTORY, INV_WORN, _get_inv, get_inv, inv_add, inv_has_space
from engine.game.item import item_meta, item_stack
from engine.game.npc_type_decoder import NpcTypeData
from engine.game.npc_world import Npc, NpcWorld
from engine.game.movement import process_movement
from engine.game.player_queue import delay, has_action, is_delayed, process_queues, tick_action_deadline, weak_queue
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.game.zone_updates import zone_key
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_session import PlayerSession
from api.npc.npc_info import NpcInfoState
from net import client_encoders, effect_codecs, interface_output, player_codecs, player_masks, script_codecs, social_codecs
from net.browser_server import _UI_PACKET_TYPES, browser_player_position, relay_input, visible_ground_items
from net.browser_widget_actions import BrowserWidgetActions
from net.player_registry import PlayerRegistry
from net.player_info import PlayerInfoState
from net.protocol_defs_r243 import ClientProt, ServerProt
from net.messages import MoveGameClick
from net.protocol import encode_game_click, encode_if_open_sub, encode_inv_full, encode_inv_partial, encode_varp
from api.cache.cache_store import CacheStore
from engine.game.loc_world import LocWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.interact.interaction_state import InteractionState
from engine.map.map_loader import GameMapLoader
from tests.fixtures import entity_definitions, item_definitions, loaded_dumps, packed_scenery
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class FoodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = item_definitions()
        cls.stackable = {item for item, obj in cls.defs.objs.items() if obj.raw.get("stackable") == "yes"}

    def setUp(self):
        self.enterContext(patch("engine.game.inv._STACKABLE", self.stackable))
        self.store = VarbitStore()
        self.store.defs.update({
            24: (277, 21, 28), 25: (1575, 22, 22), 2450: (439, 6, 6), 3981: (277, 0, 5),
            4103: (375, 0, 0), 4111: (83, 7, 7),
            14344: (3587, 2, 11), 14361: (3590, 1, 1),
            6101: (277, 15, 20), 4116: (83, 12, 12), 4118: (83, 14, 14),
        })
        bus = EventBus()
        combat = Mock(inv_comp=(149, 0), worn_slot_comps={12: (387, 24)})
        self.server = SimpleNamespace(tick=100, bus=bus, combat_system=combat, entity_defs=self.defs,
                                      persistence_registry=PersistenceRegistry())
        combat.equip_ctx = SimpleNamespace(server=self.server)
        PluginScan(("api.inv_plugin", "api.stats", "content.consumables")).start(bus, self.server)
        SkillcapePlugin().startup(bus, self.server)
        self.player = self.new_player("tester", 1)
        self.inv = _get_inv(self.player)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda op: False), bus, None, Mock())

    def open_sets(self):
        self.server.obj_types = {
            12961: SimpleNamespace(certtemplate=799, certlink=12960, name="Bronze set (lg)"),
            12960: SimpleNamespace(certtemplate=-1, certlink=12961, name="Bronze set (lg)"),
        }
        ItemSetsPlugin().startup(self.server.bus, self.server)
        self.server.bus.publish("npc_op5", 2148, session=self.player)
        self.assertEqual(self.player.open_modal_ifaces, [451, 430])

    def test_set_unpack_stacked_note_refuses_then_retries_without_losing_shield(self):
        self.inv[:25] = [(12961, 2)] + [(385, 1)] * 24
        self.open_sets()
        unpack = client_encoders.if_buttonx(430 << 16, 1, 0, 12961)
        before = self.inv[:]
        packets = self.send_inputs(self.player, unpack)
        self.assertEqual(self.inv[:], before)
        self.assertEqual(packets, [social_codecs.game_message("Not enough space in your inventory.")])
        self.inv[24] = None
        packets = self.send_inputs(self.player, unpack, unpack)
        self.assertEqual(self.inv[0], (12961, 1))
        self.assertEqual(self.inv[24:], [(1155, 1), (1117, 1), (1075, 1), (1189, 1)])
        self.assertEqual(packets.count(self.update(0, 24, 25, 26, 27)), 1)

    def test_set_unpack_only_consumes_clicked_note_and_rejects_stale_input(self):
        self.inv[:25] = [(12961, 1)] * 2 + [(385, 1)] * 23
        self.open_sets()
        click = client_encoders.if_buttonx(430 << 16, 1, 1, 12961)
        before = self.inv[:]
        self.send_inputs(self.player, client_encoders.if_buttonx(430 << 16, 1, 1, 12960),
                         client_encoders.if_buttonx(430 << 16, 2, 1, 12961))
        self.assertEqual(self.inv[:], before)
        self.send_inputs(self.player, click, click)
        self.assertEqual(self.inv[:2], [(12961, 1), (1155, 1)])
        self.assertEqual(self.inv[25:], [(1117, 1), (1075, 1), (1189, 1)])
        self.player.open_modal_ifaces = []
        before = self.inv[:]
        self.send_inputs(self.player, client_encoders.if_buttonx(451 << 16 | 2, 1, 13, 12960))
        self.assertEqual(self.inv[:], before)

    def test_sets_require_both_panels_live_grants_and_no_delay(self):
        self.open_sets()
        self.inv[:5] = [(1155, 1), (1117, 1), (1075, 1), (1189, 1), (12961, 1)]
        before = self.inv[:]
        pack = client_encoders.if_buttonx(451 << 16 | 2, 1, 13, 12960)
        unpack = client_encoders.if_buttonx(430 << 16, 1, 4, 12961)
        if_close_sub(self.player, SIDEMODAL)
        self.send_inputs(self.player, pack, unpack)
        self.assertEqual(self.inv[:], before)
        self.server.bus.publish("npc_op5", 2148, session=self.player)
        delay(self.player, 2)
        self.send_inputs(self.player, pack, unpack)
        self.assertEqual(self.inv[:], before)
        delay(self.player, 0)
        self.player.ui.clear_events(451)
        self.player.ui.clear_events(430)
        self.send_inputs(self.player, pack, unpack)
        self.assertEqual(self.inv[:], before)
        self.server.bus.publish("npc_op5", 2148, session=self.player)
        self.send_inputs(self.player, pack)
        self.assertEqual(self.inv[0], (12960, 1))

    def test_set_pack_examine_contents_and_stale_selection(self):
        self.open_sets()
        uid = 451 << 16 | 2
        pack = client_encoders.if_buttonx(uid, 1, 13, 12960)
        self.assertIn(b"item 1155", self.send_inputs(self.player, pack)[0][1])
        examine = client_encoders.if_buttonx(uid, 10, 13, 12960)
        self.assertIn(b"Bronze set", self.send_inputs(self.player, examine)[0][1])
        self.inv[:4] = [(1155, 1), (1117, 1), (1075, 1), (1189, 1)]
        self.assertFalse(self.send_inputs(self.player, client_encoders.if_buttonx(uid, 1, 13, 12962)))
        self.assertEqual(self.send_inputs(self.player, pack), [self.update(0, 1, 2, 3)])
        self.assertEqual(self.inv[:4], [(12960, 1), None, None, None])

    def test_production_output_limit_keeps_all_materials_and_xp_until_retry(self):
        fletching = FletchingPlugin()
        ammo = next(row for row in ARROWS if row.product == 53)
        smithing = SmithingPlugin()
        smithing._hammer_ids = {2347}
        smithing._steel_bar_id = 2353
        smithing._cannonball_id = 2
        smithing._ammo_mould_id = 4
        bar = SimpleNamespace(obj_id=2349, metal="bronze", xp=12)
        nails = SimpleNamespace(level=1, obj_id=4819, bars=1, qty=15, name="Bronze nails")
        balls = SimpleNamespace(level=1, obj_id=2, xp=25)
        herblore = HerblorePlugin()
        tar = HerbTar(herb=249, level=1, product=10142, xp=30)
        runes = RunecraftingPlugin()
        pet = self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        air = SimpleNamespace(essence_ids=(1436, 7936), product_id=556,
                              node=SimpleNamespace(name="air", altar="air_altar", mult_div=None, level=1, xp=5))

        def craft():
            interaction = self.player.interaction = InteractionState("loc", 1, "loc_op1_text", hash("craft-rune"))
            runes.dispatch(self.player, node=air, interaction=interaction)
            self.assertEqual(self.player.action_delay, self.server.tick + 3)
            self.server.tick += 3
            runes.dispatch(self.player, node=air, interaction=interaction)

        cases = (
            (fletching, [(52, 2), (314, 2)], 53, 2, lambda: fletching._on_ammo((ammo,), self.player)),
            (fletching, [(52, 20), (314, 20)], 53, 15,
             lambda: fletching._ammo_timed_step(self.player, ammo)),
            (smithing, [(2349, 1), (2347, 1)], 4819, 15,
             lambda: smithing._smith_step(self.player, bar, nails)),
            (smithing, [(2353, 1), (4, 1)], 2, 4,
             lambda: smithing._smelt_step(self.player, balls)),
            (herblore, [(249, 1), (1939, 15), (233, 1)], 10142, 15,
             lambda: herblore._tar_step(self.player, tar)),
            (runes, [(1436, 1), (7936, 1)], 556, 2, craft),
        )
        for plugin, materials, product, amount, step in cases:
            with self.subTest(product=product, amount=amount):
                plugin.server = self.server
                self.inv.clear()
                self.inv[:len(materials)] = materials
                self.inv[27] = (product, 2147483648 - amount)
                self.inv.clear_modified()
                before, stats = self.inv[:], tuple(self.player.stats[plugin.STAT])
                step()
                self.assertEqual(self.inv[:], before)
                self.assertFalse(self.inv.modified)
                self.assertEqual(tuple(self.player.stats[plugin.STAT]), stats)
                pet.assert_not_called()
                self.inv[27] = (product, 2147483647 - amount)
                step()
                self.assertEqual(self.inv[27], (product, 2147483647))
                self.assertNotEqual(tuple(self.player.stats[plugin.STAT]), stats)
        pet.assert_called_once_with(self.player, self.server, runes.STAT, 556, rolls=2)

    def test_ecto_worship_returns_containers_and_awards_tokens_once_per_tick(self):
        plugin = EctofuntusScript()
        plugin.server = self.server
        self.inv[:] = [(OBJ_BUCKET_EMPTY, 1), (OBJ_POT_EMPTY, 1)] + [(385, 1)] * 26
        self.player.ecto_bone_id = 526
        self.player.ecto_bone_status = 2
        plugin._fill_slime(self.player)
        plugin._bin_empty(self.player)
        plugin._worship(self.player)
        plugin._worship(self.player)
        self.assertEqual(self.player.ecto_tokens, 5)
        self.assertEqual(self.inv[:2], [(OBJ_POT_EMPTY, 1), (OBJ_BUCKET_EMPTY, 1)])

    def test_ecto_token_claim_remains_pending_when_stack_would_overflow(self):
        plugin = EctofuntusScript()
        plugin.server = self.server
        self.player.ecto_tokens = 5
        self.inv[0] = (OBJ_ECTOTOKEN, 2147483646)
        plugin._ghost_disciple(self.player)
        self.assertEqual(self.player.ecto_tokens, 5)
        self.assertEqual(self.inv[0], (OBJ_ECTOTOKEN, 2147483646))
        self.inv[0] = None
        plugin._ghost_disciple(self.player)
        plugin._ghost_disciple(self.player)
        self.assertEqual(self.inv[0], (OBJ_ECTOTOKEN, 5))
        self.assertEqual(self.player.ecto_tokens, 0)

    def test_combo_duplicate_inputs_and_byproducts_commit_together(self):
        plugin = CookingComboPlugin()
        plugin.server = self.server
        recipe = _Combo(inputs=(((995, 1935),), ((995, None),)), product_id=385,
                        tool_ids=(), name="Shark", combo=SimpleNamespace(qty_out=1, xp=3, msg="Made", level=1))
        self.inv[0] = item_stack(995, 1, {"preset": True})
        with patch("api.player_output.ui_api._message") as message:
            self.assertFalse(plugin._make_step(self.player, recipe))
            message.assert_not_called()
        self.assertEqual(item_meta(self.inv[0]), {"preset": True})
        self.inv[0] = item_stack(995, 3, {"preset": True})
        self.inv[1:27] = [(385, 1)] * 26
        before = self.inv[:]
        with patch("api.player_output.ui_api._message") as message:
            self.assertFalse(plugin._make_step(self.player, recipe))
            message.assert_called_once_with(self.player, plugin.FULL_MSG)
        self.assertEqual(self.inv[:], before)
        self.inv[26] = None
        self.assertTrue(plugin._make_step(self.player, recipe))
        self.assertEqual(self.inv[0], (995, 1))
        self.assertEqual(item_meta(self.inv[0]), {"preset": True})
        self.assertEqual(self.inv[26:], [(1935, 1), (385, 1)])

    def test_crafting_stack_overflow_keeps_gem_and_jewellery_materials(self):
        plugin = CraftingPlugin()
        plugin.server = self.server
        self.inv[3] = (1755, 1)  # Chisel for the gem cut.
        gem = SimpleNamespace(uncut_id=21347, gem=SimpleNamespace(level=1, crushable=False, xp=3),
                              product_ids=[(21350, 15)], product_names=["arrowtips"])
        jewellery = SimpleNamespace(materials=[(2357, 1)], mould_id=1592, level=1,
                                    product=825, product_qty=3, xp=3)
        for material, product, step in (
            (21347, 21350, lambda: plugin._gem_step(self.player, gem, 0)),
            (2357, 825, lambda: plugin._jewellery_step(self.player, jewellery)),
        ):
            with self.subTest(product=product):
                self.inv[:3] = [(material, 1), (product, 2147483647), (1592, 1)]
                xp = self.player.stats[STAT_CRAFTING][1]
                self.assertFalse(step())
                self.assertEqual(self.player.stats[STAT_CRAFTING][1], xp)
                self.assertEqual(self.inv[1], (product, 2147483647))
                self.assertEqual(self.inv[0], (material, 1))
                self.inv[1] = None
                self.assertTrue(step())
                self.assertEqual(self.inv[0][0], product)

    def test_metadata_stack_cannot_accept_plain_rewards(self):
        self.inv[:] = [(385, 1)] * 28
        self.inv[0] = item_stack(995, 1, {"preset": True})
        self.assertEqual(inv_add(self.inv, self.server, 995, 5), 0)
        self.assertFalse(inv_has_space(self.inv, self.server, 995, 5))

    def test_hunter_counts_only_mergeable_stacks_and_reserves_repeated_loot_once(self):
        hunter = HunterPlugin()
        hunter.server = self.server
        trap = SimpleNamespace(style="deadfall", prey=SimpleNamespace(loot=[(314, 1, 5)]))
        self.inv[:] = [(385, 1)] * 28
        self.inv[0] = item_stack(314, 1, {"preset": True})
        self.assertEqual(hunter._slots_missing(self.player, trap), 1)
        self.inv[0] = None
        trap.prey.loot.append((314, 2, 3))
        self.assertEqual(hunter._slots_missing(self.player, trap), 0)

    def test_reward_batch_rejects_partial_changes_and_sends_exact_fit_once(self):
        self.inv[:] = [(385, 1)] * 27 + [None]
        self.inv.clear_modified()
        self.player.packet_writer.reset_mock()
        items = [(995, 3), (995, 4), (385, 1)]
        self.assertFalse(inv_grant(self.player, self.server, items))
        self.assertFalse(self.inv.modified)
        self.assertIsNone(self.inv[27])
        self.player.packet_writer.send_raw.assert_not_called()
        self.inv[26] = None
        self.assertTrue(inv_grant(self.player, self.server, items))
        self.assertEqual(self.inv[26:], [(995, 7), (385, 1)])
        self.assertEqual([c.args for c in self.player.packet_writer.send_raw.call_args_list],
                         [self.update(26, 27)])

    def test_partial_rewards_drop_only_excess_and_expire_on_tick(self):
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.server.ground_objs = ground = GroundObjRegistry()
        self.inv[:] = [(385, 1)] * 27 + [None]
        self.inv[0] = (995, 2147483646)
        self.inv.clear_modified()
        self.assertFalse(inv_grant(self.player, self.server, [(995, 1), (995, 1)]))
        self.assertFalse(self.inv.modified)
        drops = inv_add_or_drop(self.player, self.server, [(385, 3), (995, 4)])
        self.assertEqual(self.inv[27], (385, 1))
        self.assertEqual(self.inv[0], (995, 2147483647))
        self.assertEqual([(d.obj_id, d.count, d.receiver) for d in drops],
                         [(385, 2, "tester"), (995, 3, "tester")])
        self.assertFalse(ground.tick(299))
        self.assertEqual(ground.tick(300), drops)
        self.assertFalse(ground.tick(301))

    def test_hunter_delay_rechecks_trap_and_never_pays_twice(self):
        hunter = HunterPlugin()
        hunter.server = self.server
        self.server.loc_world = Mock()
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.server.ground_objs = ground = GroundObjRegistry()
        kind = SimpleNamespace(item_id=10008, d=SimpleNamespace(player_anim=5212, take_synth=1))
        x, z = self.player.cur_x, self.player.cur_z
        for interrupted in (True, False):
            with self.subTest(interrupted=interrupted):
                trap = _Trap("tester", "portable", kind, x, z, self.player.cur_level,
                             10, 0, [], [(x, z)])
                trap.state = "collapsed"
                hunter._index_trap(trap)
                info = dict(x=x, z=z)
                interaction = self.player.interaction = InteractionState("loc", 1, "loc_op1", 1)
                hunter._op_check(self.player, info, self.server.tick, interaction)
                due = self.player.action_delay
                self.assertGreater(due, self.server.tick)
                if interrupted:
                    hunter._remove_trap(trap)
                else:
                    self.inv[:] = [(385, 1)] * 28
                self.server.tick = due
                hunter._op_check(self.player, info, due, interaction)
                hunter._op_check(self.player, info, due, interaction)
                self.assertNotIn((10008, 1), self.inv)
                self.assertEqual([d.obj_id for d in ground.find_at(x, z, self.player.cur_level)],
                                 [] if interrupted else [10008])
                self.server.tick += 1

    def test_shadow_refund_preserves_metadata_and_charges_until_both_runes_fit(self):
        self.server.obj_charges = ObjChargeManager()
        TumekensShadowChargingPlugin().startup(self.server.bus, self.server)
        self.player.obj_charges = {"tumeken_charges": 2}
        self.inv[:] = [(385, 1)] * 27 + [None]
        self.inv[0] = (27275, 1)
        self.inv[1] = item_stack(566, 1, {"preset": True})
        click = client_encoders.if_buttonx(149 << 16, 7, 0, 27275)
        self.send_inputs(self.player, click)
        self.assertEqual(self.player.obj_charges["tumeken_charges"], 2)
        self.assertIsNone(self.inv[27])
        self.inv[26] = None
        self.send_inputs(self.player, click, click)
        self.assertEqual(self.inv[0], (27277, 1))
        self.assertEqual(self.player.obj_charges["tumeken_charges"], 0)
        self.assertEqual(item_meta(self.inv[1]), {"preset": True})
        self.assertEqual(self.inv[26:], [(566, 4), (562, 10)])

    def test_pouch_open_rejects_partial_coin_stack_then_uses_freed_slot(self):
        plugin = ThievingPickpocketPlugin()
        plugin.server = self.server
        plugin._pouches = {22521: (3, 3)}
        plugin._coins_id = 995
        self.inv[:] = [(385, 1)] * 28
        self.inv[0] = (22521, 2)
        self.inv[1] = (995, 2147483646)
        self.inv.clear_modified()
        with patch("content.skills.thieving.thieving.mes") as message:
            plugin._held_open_one(session=self.player, obj_id=22521, slot=2)
            message.assert_not_called()
        plugin._held_open_all(session=self.player, obj_id=22521)
        self.assertFalse(self.inv.modified)
        self.assertEqual(self.inv[:2], [(22521, 2), (995, 2147483646)])
        self.inv[1] = item_stack(995, 1, {"preset": True})
        plugin._held_open_one(session=self.player, obj_id=22521)
        self.assertEqual(self.inv[0], (22521, 2))
        plugin._held_open_all(session=self.player, obj_id=22521)
        self.assertEqual(self.inv[0], (995, 6))
        self.assertEqual(item_meta(self.inv[1]), {"preset": True})

    def test_doubled_pouch_and_coins_must_fit_before_pickpocket_xp(self):
        plugin = ThievingPickpocketPlugin()
        plugin.server = self.server
        plugin._pouches = {22521: (3, 3)}
        plugin._coins_id = 995
        plugin._rogue_worn = set()
        plugin.rng = Mock(randint=lambda low, high: high)
        pet = self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        node = SimpleNamespace(pocket=SimpleNamespace(key="man", level=1, success_level=1, xp=8, randomize=False),
                               loot=[(22521, 1, 1, 1)], pre_rolls=[], total_weight=1, pouch_id=22521)
        npc = SimpleNamespace(dead=False, name="Man")
        self.inv[:] = [(385, 1)] * 27 + [None]
        before = tuple(self.player.stats[plugin.STAT])
        with patch.object(plugin, "_success", return_value=True), patch.object(plugin, "_double_loot", return_value=True):
            interaction = self.player.interaction = InteractionState("npc", 3, "npc_op3_text", hash("pickpocket"))
            plugin.dispatch(self.player, node, npc, interaction)
            self.server.tick += 1
            plugin.dispatch(self.player, node, npc, interaction)
            self.assertIsNone(self.inv[27])
            self.assertEqual(tuple(self.player.stats[plugin.STAT]), before)
            pet.assert_not_called()
            self.inv[26] = None
            self.server.tick += 1
            interaction = self.player.interaction = InteractionState("npc", 3, "npc_op3_text", hash("pickpocket"))
            plugin.dispatch(self.player, node, npc, interaction)
            self.server.tick += 1
            plugin.dispatch(self.player, node, npc, interaction)
        self.assertEqual(self.inv[26:], [(22521, 1), (995, 3)])
        pet.assert_called_once_with(self.player, self.server, plugin.STAT, "man")
        self.assertNotEqual(tuple(self.player.stats[plugin.STAT]), before)

    def new_player(self, name, index, loader=None):
        player = PlayerSession(
            name, index, None, None, None, Mock(), fully_ready=True,
            packet_writer=Mock(), player_info_state=PlayerInfoState(index),
        )
        player.varps = PlayerVarps(self.store)
        player.npc_info_state = NpcInfoState()
        player.combat = CombatState()
        player.ui = InterfaceState()
        get_inv(player, INV_WORN)
        player.hp, player.max_hp = 20, 60
        player.stats = init_stats()
        player.run_energy = 50
        player.incoming_packets = deque()
        player.inv_transmitted = {INV_INVENTORY}
        self.server.bus.publish_unbound("player_login", session=player)
        if loader:
            loader.apply_varps(player, loader.load(name))
            player.varps.flush_changed()
        self.server.bus.publish_unbound("session_engine_login", session=player)
        return player

    def send_inputs(self, player, *packets):
        _get_inv(player).clear_modified()
        player.packet_writer.reset_mock()
        for packet, payload in packets:
            player.incoming_packets.append((packet[0], payload))
        self.inputs.process(player)
        self.inputs.logout_process.queue_logout.assert_not_called()
        return [call.args for call in player.packet_writer.send_raw.call_args_list]

    def click(self, *clicks):
        packets = [client_encoders.if_buttonx(149 << 16, 2, slot, item) for slot, item in clicks]
        return self.send_inputs(self.player, *packets)

    def snapshot(self):
        return encode_inv_full(INV_INVENTORY, self.inv)[:2]

    def update(self, *slots):
        return encode_inv_partial(INV_INVENTORY, self.inv, slots)[:2]

    def test_prayer_doses_restore_from_earned_level_and_cap_at_base(self):
        xp = xp_for_level(52) * 100 - 1
        self.player.stats[STAT_PRAYER] = [10, xp]
        self.inv[0] = self.inv[3] = (139, 1)
        for item, result, prayer in ((139, 141, 29), (141, 143, 48), (143, 229, 51)):
            packets = self.click((3, item))
            self.assertEqual(self.inv[0], (139, 1))
            self.assertEqual(self.inv[3], (result, 1))
            self.assertEqual(self.player.stats[STAT_PRAYER], [prayer, xp])
            self.assertEqual(packets[-2:], [
                self.update(3),
                player_codecs.update_stat(STAT_PRAYER, prayer, xp // 100),
            ])
            self.assertEqual(len(packets), 5)
            self.server.tick = self.player.potion_delay_until

    def test_prayer_bonus_depends_on_container_and_does_not_stack(self):
        xp = xp_for_level(52) * 100 - 1
        capes = (9759, 9760, 13280, 13342)
        rings = (13202, 25252, 26764)
        for carried, back, ring, expected in (
            *((item, None, None, 30) for item in (6714, *capes)),
            *((None, cape, None, 30) for cape in capes),
            *((None, None, ring, 30) for ring in rings),
            *((ring, None, None, 29) for ring in rings),
            (None, 13329, 12601, 29),
            (6714, 9760, 26764, 30),
        ):
            with self.subTest(carried=carried, back=back, ring=ring):
                player = self.new_player("tester", 1)
                inv = _get_inv(player)
                if carried:
                    inv[0] = (carried, 1)
                if back:
                    player.worn[1] = (back, 1)
                if ring:
                    player.worn[12] = (ring, 1)
                inv[3] = (139, 1)
                player.stats[STAT_PRAYER] = [10, xp]
                packets = self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, 139))
                self.assertEqual(inv[3], (141, 1))
                self.assertEqual(player.stats[STAT_PRAYER], [expected, xp])
                self.assertEqual(packets[-1], player_codecs.update_stat(STAT_PRAYER, expected, xp // 100))

    def test_prayer_bonus_rechecks_equipment_after_cooldown_and_caps_at_base(self):
        xp = xp_for_level(51) * 100
        self.player.stats[STAT_PRAYER] = [12, xp]
        self.inv[3] = (20394, 1)
        self.click((3, 20394))
        self.player.worn[1] = (9759, 1)
        self.click((3, 20395))
        self.assertEqual(self.inv[3], (20395, 1))
        self.assertEqual(self.player.stats[STAT_PRAYER], [31, xp])
        self.server.tick = self.player.potion_delay_until
        self.click((3, 20395))
        self.assertEqual(self.player.stats[STAT_PRAYER], [51, xp])
        self.server.tick = self.player.potion_delay_until
        self.player.stats[STAT_PRAYER][0] = 53
        self.click((3, 20396))
        self.assertEqual(self.player.stats[STAT_PRAYER], [53, xp])

    def test_multi_stat_potions_apply_the_bonus_only_to_prayer(self):
        xp = xp_for_level(51) * 100
        for item, leftover, prayer, other in (
            (3024, 3026, 31, 30), (24598, 24601, 31, 30), (10925, 10927, 30, 29),
        ):
            with self.subTest(item=item):
                player = self.new_player("tester", 1)
                player.cur_x, player.cur_z = 3100, 3700
                player.worn[12] = (25252, 1)
                inv = _get_inv(player)
                inv[3] = (item, 1)
                for stat in (STAT_ATTACK, STAT_PRAYER, STAT_SAILING):
                    player.stats[stat] = [10, xp]
                self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, item))
                self.assertEqual(inv[3], (leftover, 1))
                self.assertEqual(player.stats[STAT_PRAYER], [prayer, xp])
                self.assertEqual(player.stats[STAT_ATTACK], [other, xp])
                self.assertEqual(player.stats[STAT_SAILING], [other, xp])
                self.assertEqual(player.hp, 20)

    def test_food_and_special_brews_do_not_receive_the_prayer_potion_bonus(self):
        xp = xp_for_level(51) * 100
        for item, current, expected in (
            (247, 10, 11), (2450, 10, 15), (26340, 10, 17), (27629, 10, 17),
            (26340, 50, 53), (27629, 55, 55),
        ):
            with self.subTest(item=item, current=current):
                player = self.new_player("tester", 1)
                player.stats[STAT_PRAYER] = [current, xp]
                _get_inv(player)[0:2] = [(6714, 1), (item, 1)]
                self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 1, item))
                self.assertNotEqual(_get_inv(player)[1], (item, 1))
                self.assertEqual(player.stats[STAT_PRAYER], [expected, xp])

    def test_drink_then_passive_recovery_updates_each_changed_stat_once(self):
        player = self.player
        player.stats = dict(reversed(player.stats.items()))
        xp = xp_for_level(50) * 100 + 99
        player.stats[STAT_ATTACK] = [50, xp]
        player.stats[STAT_DEFENCE] = [45, xp]
        player.stats[STAT_PRAYER] = [3, xp]
        player.hp = 62
        self.inv[3] = (121, 1)
        for tick in range(1, 99):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.server.tick = 99
        packets = self.click((3, 121))
        self.assertEqual(self.inv[3], (123, 1))
        self.assertEqual(packets[-1], player_codecs.update_stat(STAT_ATTACK, 58, xp // 100))
        player.packet_writer.reset_mock()
        for tick in (99, 100, 101):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(player.stats[STAT_ATTACK], [58 if tick == 99 else 57, xp])
            self.assertEqual(player.stats[STAT_DEFENCE], [45 if tick == 99 else 46, xp])
            self.assertEqual(player.stats[STAT_PRAYER], [3, xp])
            self.assertEqual(player.hp, 62 if tick == 99 else 61)
            if tick == 99:
                player.packet_writer.send_raw.assert_not_called()
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_ATTACK, 57, xp // 100),
            player_codecs.update_stat(STAT_DEFENCE, 46, xp // 100),
            player_codecs.update_stat(STAT_HITPOINTS, 61, 1154),
        ])

    def test_salt_reapplies_after_25_ticks_without_restarting_passive_recovery(self):
        player = self.player
        player.stats[STAT_ATTACK] = [50, xp_for_level(50) * 100]
        player.stats[STAT_DEFENCE] = [72, xp_for_level(50) * 100]
        self.inv[3] = (27343, 1)
        self.enter_toa()
        self.click((3, 27343))
        self.assertEqual(self.inv[3], (27345, 1))
        self.assertEqual(player.stats[STAT_ATTACK][0], 69)
        player.stats[STAT_ATTACK][0] = 60
        for tick in range(100, 125):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.assertEqual(player.stats[STAT_ATTACK][0], 60)
        self.server.bus.publish_unbound("player_tick", session=player, tick=125)
        self.assertEqual(player.stats[STAT_ATTACK][0], 69)
        self.assertEqual(player.stats[STAT_DEFENCE][0], 72)
        self.assertEqual(player.boost_restore_clock, 74)

    def test_salts_stop_on_exit_and_repeated_cleanup_preserves_later_levels(self):
        self.enter_toa()
        player = self.player
        player.stats[STAT_ATTACK] = [50, xp_for_level(50) * 100]
        self.inv[3] = (27343, 1)
        self.click((3, 27343))
        self.toa.default_leave_flow(player)
        self.assertEqual(player.stats[STAT_ATTACK][0], 50)
        self.assertEqual(player.salt_until, 0)
        player.stats[STAT_ATTACK][0] = 20
        player.stats[STAT_DEFENCE][0] = 15
        for tick in range(101, 126):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.server.bus.publish_unbound("session_logout", session=player)
        self.assertEqual(player.stats[STAT_ATTACK][0], 20)
        self.assertEqual(player.stats[STAT_DEFENCE][0], 15)
        self.assertEqual(player.run_energy, 75)

    def test_salts_renew_refresh_in_next_room_warn_once_and_expire(self):
        self.enter_toa()
        player = self.player
        self.inv[3] = (27343, 1)
        packets = self.click((3, 27343))
        self.assertIn(encode_varp(3587, 32 << 2, "")[:2], packets)
        self.assertEqual(packets[-1], script_codecs.run_client_script(5931, 4376, 900))
        self.assertEqual(player.run_energy, 75)
        self.raid_door(46164, 2)
        self.server.bus.publish_unbound("player_tick", session=player, tick=125)
        self.assertEqual(player.varps.get_varbit(14344), 31)
        self.assertEqual(player.run_energy, 100)
        self.server.tick = 130
        packets = self.click((3, 27345))
        self.assertIsNone(self.inv[3])
        self.assertEqual(packets[-1], script_codecs.run_client_script(5931, 4376, 930))
        player.run_energy = 0
        for tick in range(130, 932):
            if tick in (905, 913, 930):
                player.run_energy = 0
                player.stats[STAT_ATTACK][0] = 0
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(player.varps.get_varbit(14344), max(0, (954 - tick) // 25), tick)
            if tick in (150, 155, 905, 913, 930):
                self.assertEqual(player.run_energy, 0 if tick in (150, 930) else 25, tick)
            if tick in (905, 913, 930):
                self.assertEqual(player.stats[STAT_ATTACK][0], 1 if tick == 930 else 11)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(social_codecs.game_message(
            "The effects of the smelling salts will wear off in 10 seconds.")), 1)
        self.assertEqual(packets.count(script_codecs.run_client_script(5931, 4376, 0)), 1)
        self.assertEqual(packets[-1], social_codecs.game_message("The effects of the smelling salts have worn off."))

    def test_antipoison_downgrades_venom_then_cures_before_the_due_hit(self):
        player = self.player
        self.assertTrue(try_venom(player, 70))
        self.assertEqual(player.varps.flush_changed(), [encode_varp(102, 1_000_000, "")])
        self.inv[3] = (2446, 1)
        packets = self.click((3, 2446), (3, 175))
        self.assertEqual(self.inv[3], (175, 1))
        self.assertEqual(packets[-2:], [self.update(3), encode_varp(102, 26, "")[:2]])
        process_poison(player, player.combat, 100)
        self.assertEqual(player.hp, 20)
        self.server.tick = 130
        packets = self.click((3, 175))
        self.assertEqual(packets[-1], encode_varp(102, 0, "")[:2])
        self.assertEqual(self.inv[3], (177, 1))
        process_poison(player, player.combat, 130)
        self.assertEqual(player.hp, 20)
        self.assertFalse(try_poison(player, initial_damage=3, tick=279))
        self.assertTrue(try_poison(player, initial_damage=3, tick=280))

    def test_shorter_doses_preserve_both_immunities_and_longer_doses_extend_them(self):
        player = self.player
        self.inv[3:6] = [(12905, 1), (12913, 1), (2446, 1)]
        for tick, slot, item in ((100, 3, 12905), (103, 4, 12913), (106, 3, 12907), (109, 5, 2446)):
            self.server.tick = tick
            self.click((slot, item))
        self.assertFalse(try_venom(player, 402))
        self.assertTrue(try_venom(player, 403))
        cure_poison(player)
        self.assertFalse(try_poison(player, initial_damage=2, tick=1602))
        self.assertTrue(try_poison(player, initial_damage=2, tick=1603))

    def test_poison_immunity_blocks_only_the_toxin_on_npc_hits_until_landing_tick(self):
        player = self.player
        self.inv[3] = (2448, 1)
        self.click((3, 2448))
        npc = SimpleNamespace(index=1, type_id=poison_scorpion.npc_ids[0], hp=10, dead=False)
        self.server.npc_world = {1: npc}
        self.server.combat_system.npc_combat.file_cards = {npc.type_id: {"poisonous": poison_scorpion.poisonous}}
        player.combat.incoming_hits = [IncomingHit(npc, 1, 699), IncomingHit(npc, 1, 700)]
        apply_incoming_hits(self.server, player, player.combat, 699)
        self.assertEqual((player.hp, player.varps.get_varp(102)), (19, 0))
        apply_incoming_hits(self.server, player, player.combat, 700)
        self.assertEqual((player.hp, player.varps.get_varp(102)), (15, 10))

    def test_boss_poison_checks_the_effect_tick_and_protection_is_per_player(self):
        other = self.new_player("other", 2)
        self.inv[3] = (5943, 1)
        self.click((3, 5943))
        for player, tick, hp in ((self.player, 999, 20), (other, 999, 16), (self.player, 1000, 16)):
            effect = EffectInterpreter(None, player, player.combat, None, None, None, None, tick)
            effect.run(Poison(4))
            self.assertEqual(player.hp, hp)

    def test_full_cures_remove_venom_and_keep_distinct_immunity_intervals(self):
        for item, poison, venom in (
            (5952, 1200, 0), (10925, 600, 0), (12905, 1200, 100),
            (12913, 1500, 300), (29824, 1770, 630), (27347, 1200, 0),
        ):
            with self.subTest(item=item):
                player = self.new_player("tester", 1)
                if item == 27347:
                    self.player = player
                    self.enter_toa()
                self.assertTrue(try_venom(player, 90))
                _get_inv(player)[3] = (item, 1)
                self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, item))
                self.assertEqual(player.varps.get_varp(102), 0)
                self.assertEqual(player.combat.poison_next_tick, 0)
                if venom:
                    self.assertFalse(try_venom(player, 99 + venom))
                self.assertTrue(try_venom(player, 100 + venom))
                cure_poison(player)
                self.assertFalse(try_poison(player, initial_damage=3, tick=99 + poison))
                self.assertTrue(try_poison(player, initial_damage=3, tick=100 + poison))

    def test_ambrosia_restores_to_boosted_targets_without_stacking_or_lowering(self):
        self.enter_toa()
        player = self.player
        xp = xp_for_level(59) * 100
        player.stats[STAT_PRAYER] = [1, xp]
        self.inv[3] = (27347, 1)
        self.click((3, 27347))
        self.assertEqual(self.inv[3], (27349, 1))
        self.assertEqual((player.hp, player.stats[STAT_PRAYER], player.run_energy), (77, [75, xp], 100))
        player.hp = 80
        player.stats[STAT_PRAYER][0] = 78
        self.server.tick += 3
        self.click((3, 27349))
        self.assertIsNone(self.inv[3])
        self.assertEqual((player.hp, player.stats[STAT_PRAYER]), (80, [78, xp]))

    def test_refused_ambrosia_and_stale_antivenom_do_not_cure_or_protect(self):
        player = self.player
        self.assertTrue(try_venom(player, 90))
        player.varps.flush_changed()
        self.inv[3] = (27347, 1)
        self.assertEqual(self.click((3, 12905)), [self.snapshot()])
        self.assertEqual(self.click((3, 27347)), [
            social_codecs.game_message("You can only consume this within the Tombs of Amascut."),
        ])
        self.assertEqual(self.inv[3], (27347, 1))
        process_poison(player, player.combat, 120)
        self.assertEqual(player.hp, 14)
        cure_poison(player)
        self.assertTrue(try_poison(player, initial_damage=3, tick=121))
        self.assertTrue(try_venom(player, 121))

    def test_guthix_rest_reduces_poison_without_postponing_the_next_hit(self):
        player = self.player
        self.inv[3] = (4417, 1)
        self.assertTrue(try_venom(player, 90))
        self.click((3, 4417))
        self.assertEqual(player.varps.get_varp(102), 26)
        self.server.tick = 103
        self.click((3, 4419))
        self.assertEqual(player.varps.get_varp(102), 25)
        hp = player.hp
        process_poison(player, player.combat, 130)
        self.assertEqual(player.hp, hp - 5)
        self.assertTrue(try_poison(player, initial_damage=8, tick=131))

    def test_death_clears_immunity_even_when_no_toxin_is_active(self):
        player = self.player
        self.inv[3] = (12913, 1)
        self.click((3, 12913))
        apply_typeless_hit(player, player.hp)
        for tick in range(101, 107):
            CombatSystem.process_tick(self.server.combat_system, player, tick)
        self.assertEqual(player.hp, player.max_hp)
        self.assertTrue(try_poison(player, initial_damage=3, tick=110))
        self.assertTrue(try_venom(player, 110))

    def test_venom_escalates_after_immunity_ends_and_resists_poison(self):
        player = self.player
        self.inv[3] = (12905, 1)
        self.click((3, 12905))
        self.assertFalse(try_venom(player, 199))
        self.assertTrue(try_venom(player, 200))
        for strike, damage in enumerate((6, 8, 10, 12, 14, 16, 18, 20, 20), start=1):
            player.hp = player.max_hp
            tick = 200 + 30 * strike
            process_poison(player, player.combat, tick - 1)
            self.assertEqual(player.hp, player.max_hp)
            process_poison(player, player.combat, tick)
            self.assertEqual(player.hp, player.max_hp - damage)
        self.assertFalse(try_poison(player, initial_damage=8, tick=1300))

    def test_lethal_toxin_hit_cannot_leave_another_hit_in_the_save(self):
        for severity in (25, 1_000_000):
            with self.subTest(severity=severity):
                player = self.new_player("tester", 1)
                player.hp = 1
                player.varps.set_varp(102, severity)
                player.combat.poison_next_tick = 130
                process_poison(player, player.combat, 130)
                self.assertEqual(player.hp, 0)
                self.assertEqual(player.to_save_dict()["varps"].get(102, 0), 0)
                self.assertEqual(player.combat.poison_next_tick, 0)

    def test_json_reload_rearms_active_poison_without_restoring_immunity(self):
        player = self.player
        self.inv[3] = (2446, 1)
        self.assertTrue(try_venom(player, 90))
        self.click((3, 2446))
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess({1: player}, Mock(), AccountSavingService(repo), self.server.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.new_player("tester", 1, AccountLoader(repo))
        for tick in (150, 179):
            process_poison(restored, restored.combat, tick)
            self.assertEqual(restored.hp, 20)
        process_poison(restored, restored.combat, 180)
        self.assertEqual(restored.hp, 14)
        self.assertTrue(try_poison(restored, initial_damage=8, tick=181))

    def test_antifire_countdowns_overlap_and_super_expires_first(self):
        player = self.player
        self.inv[3:5] = [(2452, 1), (21978, 1)]
        self.assertEqual(self.click((3, 2452))[-1], encode_varp(277, 20, "")[:2])
        self.server.tick = 103
        self.assertEqual(self.click((4, 21978))[-1], encode_varp(277, 20 | 15 << 15, "")[:2])
        self.assertEqual(self.inv[3:5], [(2454, 1), (21981, 1)])
        player.packet_writer.reset_mock()
        previous = player.varps.get_varp(277)
        for tick, ordinary, super_units, cap in (
            (122, 20, 15, 0), (123, 20, 14, 0), (129, 20, 14, 0), (130, 19, 14, 0),
            (402, 10, 1, 0), (403, 10, 0, 50), (699, 1, 0, 50), (700, 0, 0, 65),
            (701, 0, 0, 65),
        ):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            value = ordinary | super_units << 15
            expected = [] if previous == value else [encode_varp(277, value, "")]
            self.assertEqual(player.varps.flush_changed(), expected, tick)
            self.assertEqual(resolve_max_hit(player, CHROMATIC, 65), cap, tick)
            previous = value
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            social_codecs.game_message("Your super antifire potion has expired."),
            social_codecs.game_message("Your antifire potion has expired."),
        ])

    def test_antifire_refresh_on_expiry_replaces_deadlines_and_preserves_message_order(self):
        player = self.player
        self.inv[3:7] = [(22209, 1), (11951, 1), (2452, 1), (21978, 1)]
        self.click((3, 22209))
        self.server.tick = 103
        self.click((4, 11951))
        self.assertEqual(player.varps.get_varp(277), 40 | 30 << 15)
        self.server.tick = 400
        self.click((5, 2452))
        self.server.tick = 700
        self.click((6, 21978))
        player.packet_writer.reset_mock()
        for tick, value in ((700, 10 | 15 << 15), (999, 1 | 1 << 15), (1000, 0), (1303, 0)):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(player.varps.get_varp(277), value, tick)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            social_codecs.game_message("Your antifire potion has expired."),
            social_codecs.game_message("Your super antifire potion has expired."),
        ])

    def test_antifire_caps_with_shields_prayer_and_vorkath_breath(self):
        player = self.player
        effect = SimpleNamespace(session=player, run=Mock(), equipment=None, npc=None, defs=None)

        def check_caps(chromatic, metal, ice, accurate, resisted):
            for kind, cap in ((CHROMATIC, chromatic), (METAL, metal), (WYVERN_ICE, ice)):
                self.assertEqual(resolve_max_hit(player, kind, 65), cap, kind)
            with patch("random.randint", side_effect=lambda low, high: high), patch(
                    "content.bosses.vorkath.mechanics.npc_style_rolls", return_value=(1, 1, 1)):
                for roll, cap in ((0, accurate), (0.99, resisted)):
                    with patch("random.random", return_value=roll):
                        dragon_breath(effect, 393, 1466, 156)
                    self.assertEqual(effect.run.call_args.args[0].hit.damage.value, cap)

        check_caps(65, 65, 65, 75, 45)
        player.varps.set_varbit(4116, 1)
        check_caps(10, 65, 20, 25, 25)
        self.inv[3:5] = [(2452, 1), (21978, 1)]
        self.click((3, 2452))
        check_caps(0, 50, 20, 15, 15)
        player.varps.set_varbit(4116, 0)
        player.worn[5] = (1540, 1)
        check_caps(0, 0, 65, 5, 5)
        self.server.tick = 103
        self.click((4, 21978))
        check_caps(0, 0, 65, 0, 0)
        player.worn[5] = (2890, 1)
        check_caps(0, 0, 10, 55, 25)
        self.server.bus.publish_unbound("player_tick", session=player, tick=700)
        player.worn[5] = (8282, 1)
        check_caps(65, 65, 65, 15, 15)

    def test_salt_expiry_follows_passive_decay_and_preempts_reapplication(self):
        player = self.player
        player.stats[STAT_ATTACK] = [69, xp_for_level(50) * 100]
        for tick in range(1, 100):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
        player.salt_until = 100
        for tick in (100, 101):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.assertEqual(player.salt_until, 0)
        self.assertEqual(player.stats[STAT_ATTACK][0], 50)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_ATTACK, 68, xp_for_level(50)),
            player_codecs.update_stat(STAT_ATTACK, 50, xp_for_level(50)),
            script_codecs.run_client_script(5931, 4376, 0),
            social_codecs.game_message("The effects of the smelling salts have worn off."),
        ])

    def test_pool_respects_current_levels_and_separate_hp(self):
        xp = xp_for_level(50) * 100 + 99
        stats = self.player.stats
        stats[STAT_ATTACK] = [56, xp]
        stats[STAT_DEFENCE] = [46, xp]
        stats[STAT_PRAYER] = [3, xp]
        _pool_drink(self.player, info={"id": 29239})
        self.assertEqual(stats[STAT_PRAYER], [50, xp])
        self.assertEqual(stats[STAT_DEFENCE], [46, xp])
        _pool_drink(self.player, info={"id": 29240})
        self.assertEqual(stats[STAT_ATTACK], [56, xp])
        self.assertEqual(stats[STAT_DEFENCE], [50, xp])
        self.assertEqual(self.player.hp, 20)
        _pool_drink(self.player, info={"id": 29241})
        self.assertEqual(self.player.hp, 60)

    def test_shark_consumes_only_clicked_item_and_extends_pending_swing_once(self):
        self.inv[0] = self.inv[3] = (385, 1)
        weak_queue(self.player, "catch", 5, Mock())
        self.player.interaction = SimpleNamespace()
        self.player.action_delay = 105
        packets = self.click((3, 385), (0, 385))
        self.assertEqual(self.inv[0], (385, 1))
        self.assertIsNone(self.inv[3])
        self.assertIsNone(self.player.interaction)
        self.assertFalse(has_action(self.player, "catch"))
        self.assertEqual(self.player.food_delay_until, 103)
        self.assertEqual(self.player.action_delay, 108)
        self.assertEqual(self.player.player_info_state.pending_seq, (829, 0))
        self.assertEqual(self.player.hp, 40)
        self.assertEqual(packets, [
            effect_codecs.synth_sound(2393),
            social_codecs.game_message("You eat the shark."),
            social_codecs.game_message("It heals some health."),
            self.update(3),
            player_codecs.update_stat(STAT_HITPOINTS, 40, self.player.stats[STAT_HITPOINTS][1] // 100),
        ])

    def test_full_health_still_consumes_without_heal_or_idle_combat_delay(self):
        self.player.hp = self.player.max_hp
        self.inv[3] = (385, 1)
        packets = self.click((3, 385))
        self.assertIsNone(self.inv[3])
        self.assertEqual(self.player.action_delay, -1)
        self.assertEqual(packets, [
            effect_codecs.synth_sound(2393),
            social_codecs.game_message("You eat the shark."),
            self.update(3),
        ])

    def test_sweets_preserve_metadata_and_restore_energy_once(self):
        self.inv[0] = (10476, 3)
        self.inv[3] = item_stack(10476, 2, {"source": 7})
        with patch("content.consumables.consumables.random.randint", return_value=2) as roll:
            packets = self.click((3, 10476), (3, 10476))
        roll.assert_called_once_with(1, 3)
        self.assertEqual(self.inv[0], (10476, 3))
        self.assertEqual(self.inv[3], (10476, 1))
        self.assertEqual(item_meta(self.inv[3]), {"source": 7})
        self.assertEqual((self.player.hp, self.player.run_energy), (22, 60))
        self.assertEqual(packets.count(self.update(3)), 1)
        self.assertEqual(packets[4], player_codecs.run_energy(6000))

    def test_cake_progresses_in_place_only_at_cooldown_boundaries(self):
        self.inv[0] = self.inv[3] = (1891, 1)
        for item, remaining, hp in ((1891, (1893, 1), 24), (1893, (1895, 1), 28), (1895, None, 32)):
            packets = self.click((3, item), (3, item))
            self.assertEqual(self.inv[3], remaining)
            self.assertEqual(self.inv[0], (1891, 1))
            self.assertEqual(self.player.hp, hp)
            self.assertEqual(packets.count(self.update(3)), 1)
            self.server.tick += 2
            self.assertEqual(self.click((0, 1891)), [])
            self.server.tick += 1

    def test_stale_empty_and_invalid_stacks_give_no_feedback_or_rewards(self):
        for entry in (None, (385, 1), (1891, 0), (1891, 2), (10476, 0)):
            with self.subTest(entry=entry):
                self.inv[3] = entry
                item = 10476 if entry == (10476, 0) else 1891
                expected = [self.snapshot()] if entry is None or entry[0] != item else []
                self.assertEqual(self.click((3, item), (28, item)), expected)
                self.assertEqual(self.inv[3], entry)
                self.assertIsNone(self.player.player_info_state.pending_seq)
                self.assertEqual(self.player.hp, 20)
                self.assertEqual(getattr(self.player, "food_delay_until", 0), 0)

    def test_blighted_restore_rechecks_location_after_cooldown(self):
        player = self.player
        xp = xp_for_level(51) * 100
        player.stats[STAT_PRAYER] = [10, xp]
        self.inv[3] = (24598, 1)
        player.cur_x, player.cur_z = 3135, 3630
        self.click((3, 24598))
        self.assertEqual(self.inv[3], (24601, 1))
        self.assertEqual(player.stats[STAT_PRAYER], [30, xp])
        player.cur_z = 3400
        self.assertEqual(self.click((3, 24601)), [])
        self.server.tick = player.potion_delay_until
        self.assertEqual(self.click((3, 24601)), [
            social_codecs.game_message("The blighted potion can be used only in the Wilderness."),
        ])
        self.assertEqual(self.inv[3], (24601, 1))
        self.assertEqual(player.stats[STAT_PRAYER], [30, xp])
        player.cur_z = 3700
        for dose, leftover in ((24601, 24603), (24603, 24605), (24605, 229)):
            self.click((3, dose))
            self.assertEqual(self.inv[3], (leftover, 1))
            self.server.tick = player.potion_delay_until

    def test_blighted_food_excludes_ferox_and_preserves_stronger_overheals(self):
        for item, hp, expected in ((24589, 20, 42), (24592, 20, 32), (24595, 20, 38), (24592, 73, 73)):
            with self.subTest(item=item, hp=hp):
                player = self.new_player("tester", 1)
                player.hp = hp
                inv = _get_inv(player)
                inv[3] = (item, 1)
                click = client_encoders.if_buttonx(149 << 16, 2, 3, item)
                for x, z in ((3135, 3630), (3123, 3622), (3100, 3524)):
                    player.cur_x, player.cur_z = x, z
                    self.assertEqual(self.send_inputs(player, click), [
                        social_codecs.game_message("This blighted item can be used only in the Wilderness."),
                    ])
                    self.assertEqual(inv[3], (item, 1))
                    self.assertEqual(player.hp, hp)
                    self.assertIsNone(player.player_info_state.pending_seq)
                    self.assertEqual(getattr(player, "food_delay_until", 0), 0)
                    self.assertEqual(getattr(player, "karambwan_delay_until", 0), 0)
                player.cur_x, player.cur_z = 3122, 3622
                self.send_inputs(player, click)
                self.assertIsNone(inv[3])
                self.assertEqual(player.hp, expected)

    def test_overhealing_food_caps_at_its_heal_amount_without_lowering_hitpoints(self):
        for item, base, current, expected in (
            (24592, 92, 105, 109), (13441, 93, 100, 115), (27351, 60, 65, 80), (27351, 60, 81, 81),
        ):
            with self.subTest(item=item, current=current):
                player = self.new_player("tester", 1)
                player.cur_x, player.cur_z = 3100, 3700
                player.hp, player.max_hp = current, base
                _get_inv(player)[3] = (item, 1)
                self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, item))
                self.assertIsNone(_get_inv(player)[3])
                self.assertEqual(player.hp, expected)

    def test_blighted_food_checks_polygon_edges_dungeons_and_planes(self):
        for x, z, level, allowed in (
            (3134, 3616, 0, False), (3131, 3640, 0, True), (3470, 10849, 0, True),
            (3100, 3525, 0, True), (3007, 3544, 0, False), (3007, 3545, 0, True),
            (3135, 3630, 1, True), (3100, 3700, 3, True),
            (3100, 9920, 0, True), (3100, 9920, 1, False), (3040, 9950, 0, False),
            (1600, 11524, 0, True), (1910, 11584, 0, True), (1911, 11584, 0, False),
            (1600, 11524, 2, False),
        ):
            with self.subTest(x=x, z=z, level=level):
                player = self.new_player("tester", 1)
                player.cur_x, player.cur_z, player.cur_level = x, z, level
                _get_inv(player)[3] = (24589, 1)
                self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, 24589))
                self.assertEqual(player.hp, 42 if allowed else 20)

    def test_blighted_food_uses_rotated_source_tile_and_rejects_unmapped_zone(self):
        self.inv[3] = (24589, 1)
        self.player.cur_x, self.player.cur_z, self.player.cur_level = 6438, 36, 2
        with patch("api.areas.get_region_manager") as manager:
            zone = manager.return_value.zone_copy_at
            zone.return_value = None
            self.click((3, 24589))
            self.assertEqual(self.inv[3], (24589, 1))
            zone.return_value = (3120 >> 3, 3624 >> 3, 0, 1)
            self.click((3, 24589))
            self.assertEqual(self.inv[3], (24589, 1))
            self.player.cur_z = 37
            self.click((3, 24589))
            self.assertIsNone(self.inv[3])

    def test_gate_cannot_overwrite_replaced_food_or_doses_or_grant_effects(self):
        def swap(*args, **kwargs):
            self.inv[3] = (385, 1)

        with patch("content.consumables.consumables._consumable_refusal", swap):
            for item in (24589, 24598, 27339, 27341):
                self.inv[3] = (item, 1)
                self.assertEqual(self.click((3, item)), [])
                self.assertEqual(self.inv[3], (385, 1))
                self.assertIsNone(self.player.player_info_state.pending_seq)
                self.assertEqual(self.player.hp, 20)
                self.assertEqual(getattr(self.player, "adrenaline_until", 0), 0)
                self.assertEqual(getattr(self.player, "food_delay_until", 0), 0)
                self.assertEqual(getattr(self.player, "potion_delay_until", 0), 0)

    def test_dead_dying_and_delayed_players_cannot_eat_or_drink(self):
        self.inv[2], self.inv[3] = (385, 1), (3012, 1)
        for hp, dying, ticks in ((0, -1, 0), (20, 0, 0), (20, -1, 1)):
            self.player.hp = hp
            self.player.combat.dying_ticks = dying
            delay(self.player, ticks)
            self.assertEqual(self.click((2, 385), (3, 3012)), [self.snapshot()] * 2)
            self.assertEqual(self.inv[2:4], [(385, 1), (3012, 1)])
        delay(self.player, 0)
        self.click((3, 3012))
        self.assertEqual(self.inv[3], (3014, 1))

    def test_combo_uses_separate_clocks_and_recent_combat_delay(self):
        self.player.combat.last_combat = 99
        self.inv[:4] = [(385, 1), (3012, 1), (3144, 1), (3144, 1)]
        self.click((0, 385), (1, 3012), (2, 3144), (3, 3144))
        self.assertEqual(self.inv[:4], [None, (3014, 1), None, (3144, 1)])
        self.assertEqual((self.player.hp, self.player.run_energy), (58, 65))
        self.assertEqual(self.player.action_delay, 106)
        self.assertEqual(self.player.karambwan_delay_until, 102)
        self.assertEqual(self.player.potion_delay_until, 103)
        self.server.tick = 102
        self.click((3, 3144))
        self.assertIsNone(self.inv[3])
        self.assertEqual(self.player.hp, 60)

    def test_drink_first_blocks_food_and_pizza_keeps_its_one_tick_delay(self):
        self.inv[1], self.inv[3] = (3014, 1), (2289, 1)
        self.click((1, 3014), (3, 2289))
        self.assertEqual(self.inv[1], (229, 1))
        self.assertEqual(self.inv[3], (2289, 1))
        self.server.tick = 103
        self.click((3, 2289))
        self.assertEqual(self.inv[3], (2291, 1))
        self.server.tick = 104
        self.click((3, 2291))
        self.assertIsNone(self.inv[3])
        self.assertEqual(self.player.hp, 34)

    def test_skewer_can_use_the_freed_slot_in_a_full_pack(self):
        self.inv[:] = [(385, 1)] * len(self.inv)
        self.inv[3] = (6297, 1)
        packets = self.click((3, 6297))
        self.assertEqual(self.inv[3], (6305, 1))
        self.assertEqual(packets[3:-1], [self.update(3)])

    def test_skewer_merges_in_the_same_inventory_update(self):
        self.inv[0], self.inv[3] = (6305, 2), (6297, 1)
        packets = self.click((3, 6297))
        self.assertEqual(self.inv[0], (6305, 3))
        self.assertIsNone(self.inv[3])
        self.assertEqual(packets[3:-1], [self.update(0, 3)])

    def test_energy_command_and_drink_share_state_and_suppress_full_restores(self):
        self.player.incoming_packets.append((ClientProt.CLIENT_CHEAT[0], b"energy 96\0\0"))
        self.inputs.process(self.player)
        self.assertEqual(self.player.run_energy, 96)
        self.assertEqual(self.player.packet_writer.send_raw.call_args_list[0].args,
                         player_codecs.run_energy(9600))
        self.inv[3] = (3012, 1)
        packets = self.click((3, 3012))
        self.assertEqual(self.player.run_energy, 100)
        self.assertEqual(packets[-2:], [self.update(3), player_codecs.run_energy(10000)])
        self.server.tick += 3
        packets = self.click((3, 3014))
        self.assertEqual(self.inv[3], (229, 1))
        self.assertNotIn(player_codecs.run_energy(10000), packets)
        self.assertEqual(self.player.to_save_dict()["run_energy"], 100)

    def test_agility_cape_and_pool_keep_their_own_effects_at_full_energy(self):
        self.inv[2] = (9771, 1)
        self.send_inputs(self.player, client_encoders.if_buttonx(149 << 16, 4, 2, 9771))
        self.assertEqual(self.player.run_energy, 100)
        self.assertEqual(tick_action_deadline(self.player, varbits.stamina_active), 200)
        _pool_drink(self.player, info={"id": 29238})
        self.assertEqual(self.player.varps.get_varp(300), 1000)
        packets = [c.args for c in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(player_codecs.run_energy(10000)), 1)

    def test_ring_charge_drink_swap_and_unequip_use_the_actual_items(self):
        from api.stats.run_energy import drain_units
        from engine.game.item import item_meta, item_stack

        p = self.player
        self.inv[0] = item_stack(24736, 1, {"ring-of-endurance": 498, "tag": 12})
        self.inv[3] = (12625, 1)
        use = client_encoders.if_buttont(149 << 16, 3, 0, 12625, 24736)
        self.send_inputs(p, use, use)
        self.assertIsNone(self.inv[3])
        self.assertEqual(item_meta(self.inv[0]), {"ring-of-endurance": 502, "tag": 12})
        p.worn[12], self.inv[0] = self.inv[0], None
        p.ui.open_overlay(387, 161, 80)
        packets = self.send_inputs(p, client_encoders.if_buttonx(387 << 16 | 24, 2))
        self.assertIn(social_codecs.game_message("Your Ring of endurance is charged with 502 charges."), packets)
        self.assertEqual(drain_units(p), 50)
        self.inv[3] = (12625, 1)
        self.click((3, 12625))
        self.assertEqual((p.run_energy, drain_units(p)), (90, 17))
        self.assertEqual(item_meta(p.worn[12])["ring-of-endurance"], 501)
        self.assertEqual(tick_action_deadline(p, 25), 500)
        self.server.tick = 120
        self.inv[0], p.worn[12] = p.worn[12], item_stack(24736, 1, {"ring-of-endurance": 499})
        for _ in range(2):
            self.server.bus.publish_unbound("wearpos_change", session=p, wearpos=None)
        self.assertEqual(tick_action_deadline(p, 25), 310)
        self.server.bus.publish_unbound("player_tick", session=p, tick=310)
        self.assertEqual(drain_units(p), 59)
        self.send_inputs(p, client_encoders.if_buttonx(149 << 16, 6, 0, 24736))
        self.assertEqual(self.inv[0], (24735, 1))
        self.assertEqual(item_meta(self.inv[0]), {"tag": 12})

    def test_extended_dose_last_charge_and_shared_daily_cape_survive_logout(self):
        from engine.game.item import item_stack

        p = self.player
        p.worn[12] = item_stack(24736, 1, {"ring-of-endurance": 2})
        p.run_energy = 0.29
        self.inv[3] = (31638, 1)
        self.click((3, 31638))
        self.assertEqual((p.run_energy, p.worn[12], self.inv[3]), (80.29, (24735, 1), (31641, 1)))
        self.assertEqual(tick_action_deadline(p, 25), 900)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        registry = self.server.persistence_registry
        saver = AccountSavingService(repo, registry)
        loader = AccountLoader(repo, persistence_registry=registry)

        def reconnect(player, tick):
            self.assertTrue(saver.save(player))
            self.server.tick = tick
            restored = self.new_player("tester", 1)
            save = loader.load("tester")
            loader.apply_entity(restored, save)
            loader.apply_varps(restored, save)
            self.server.bus.publish_unbound("session_engine_login", session=restored)
            return restored

        self.server.tick = 120
        p = reconnect(p, 4000)
        self.assertEqual((p.run_energy, tick_action_deadline(p, 25)), (80.29, 4780))
        self.assertEqual(p.varps.get_varbit(24), 78)
        p.worn[12] = None
        self.server.bus.publish_unbound("wearpos_change", session=p, wearpos=12)
        self.assertEqual(tick_action_deadline(p, 25), 4390)
        p.worn[12] = item_stack(24736, 1, {"ring-of-endurance": 500})
        _get_inv(p)[2] = (9771, 1)
        self.send_inputs(p, client_encoders.if_buttonx(149 << 16, 4, 2, 9771))
        self.assertEqual((p.run_energy, tick_action_deadline(p, 25)), (100, 4100))
        self.assertEqual(p.worn[12].meta["ring-of-endurance"], 500)
        p = reconnect(p, 5000)
        p.run_energy = 23
        _get_inv(p)[3] = (13280, 1)
        self.send_inputs(p, client_encoders.if_subop(149 << 16, 6, 3, 13280, 4))
        self.assertEqual((p.run_energy, tick_action_deadline(p, 25)), (23, 5100))

    def test_stamina_refresh_at_full_energy_replaces_the_deadline_and_expires_once(self):
        player = self.player
        self.inv[3] = (12625, 1)
        packets = self.click((3, 12625))
        self.assertEqual(self.inv[3], (12627, 1))
        self.assertEqual(player.player_info_state.pending_seq, (829, 0))
        self.assertEqual(packets[-4:], [
            self.update(3), player_codecs.run_energy(7000), encode_varp(1575, 1 << 22, "")[:2],
            encode_varp(277, 20 << 21, "")[:2],
        ])
        self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 300)
        self.server.tick = 299
        self.inv[2] = (9772, 1)
        self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 4, 2, 9772))
        self.assertEqual(player.run_energy, 100)
        self.assertEqual(player.player_info_state.pending_seq, (1376, 0))
        self.assertEqual(self.inv[2], (9772, 1))
        self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 399)
        self.server.bus.publish_unbound("player_tick", session=player, tick=300)
        self.assertEqual(player.varps.get_varbit(25), 1)
        self.server.tick = 398
        packets = self.click((3, 12627))
        self.assertEqual(self.inv[3], (12629, 1))
        self.assertEqual(packets[3:], [self.update(3), encode_varp(277, 20 << 21, "")[:2]])
        self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 598)
        player.packet_writer.reset_mock()
        for tick in (399, 578, 597, 598, 599):
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(player.varps.get_varbit(25), int(tick < 598))
        self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 0)
        self.assertCountEqual(player.varps.flush_changed(), [encode_varp(1575, 0, ""), encode_varp(277, 0, "")])
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            social_codecs.game_message("<col=8f4808>Your stamina enhancement is about to expire.</col>"),
            effect_codecs.synth_sound(3120, 3),
            social_codecs.game_message("<col=8f4808>Your stamina enhancement has expired.</col>"),
            effect_codecs.synth_sound(3424),
        ])

    def test_max_cape_stamina_requires_the_current_inventory_option(self):
        player = self.player
        self.inv[3] = (13280, 1)
        self.inv[4] = (13329, 1)
        weak_queue(player, "catch", 5, Mock())
        player.interaction = SimpleNamespace()
        for interface, slot, item in ((149, 0, 13280), (149, 4, 13329), (150, 3, 13280)):
            with self.subTest(interface=interface, slot=slot):
                action = client_encoders.if_subop(interface << 16, 6, slot, item, 4)
                self.assertEqual(self.send_inputs(player, action), [self.snapshot()] if slot == 0 else [])
                self.assertIsNotNone(player.interaction)
                self.assertTrue(has_action(player, "catch"))
                self.assertEqual(player.run_energy, 50)
                self.assertEqual(player.varps.get_varbit(25), 0)
        packets = self.send_inputs(player, client_encoders.if_subop(149 << 16, 6, 3, 13280, 4))
        self.assertEqual(packets, [
            player_codecs.run_energy(10000),
            social_codecs.game_message("You feel reinvigorated."),
            encode_varp(1575, 1 << 22, "")[:2], encode_varp(277, 10 << 21, "")[:2],
        ])
        self.assertEqual(player.varps.flush_changed(), [])
        self.assertIsNone(player.interaction)
        self.assertFalse(has_action(player, "catch"))
        self.assertEqual(player.run_energy, 100)
        self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 200)
        self.assertEqual(player.player_info_state.pending_seq, (1376, 0))
        self.assertEqual(self.inv[3], (13280, 1))
        self.assertEqual(player.varps.get_varbit(25), 1)

    def test_delayed_or_dying_players_cannot_activate_cape_stamina(self):
        self.inv[2:4] = [(9771, 1), (13280, 1)]
        agility = client_encoders.if_buttonx(149 << 16, 4, 2, 9771)
        max_cape = client_encoders.if_subop(149 << 16, 6, 3, 13280, 4)
        for hp, dying, ticks in ((0, -1, 0), (20, 0, 0), (20, -1, 1)):
            self.player.hp = hp
            self.player.combat.dying_ticks = dying
            delay(self.player, ticks)
            self.assertEqual(self.send_inputs(self.player, agility, max_cape), [self.snapshot()] * 2)
            self.assertEqual(tick_action_deadline(self.player, varbits.stamina_active), 0)
            self.assertEqual(self.player.run_energy, 50)
            self.assertIsNone(self.player.player_info_state.pending_seq)

    def test_logout_during_stamina_and_antifire_preserves_other_bits_and_other_players(self):
        player = self.player
        other = self.new_player("second", 2)
        player.varps.set_varp(1575, 17)
        player.varps.set_varp(277, 256)
        for item in (12625, 11951, 22209):
            self.inv[3] = (item, 1)
            self.click((3, item))
            self.server.tick += 3
        self.assertEqual(player.varps.get_varp(277), 256 | 40 | 30 << 15 | 20 << 21)
        self.assertEqual(resolve_max_hit(player, CHROMATIC, 65), 0)
        self.server.tick = 150
        for item in (12625, 2452):
            _get_inv(other)[3] = (item, 1)
            self.send_inputs(other, client_encoders.if_buttonx(149 << 16, 2, 3, item))
            self.server.tick += 3
        players = {1: player, 2: other}
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(players, Mock(), AccountSavingService(repo), self.server.bus)
        logout.queue_logout(player)
        logout.process()
        self.assertEqual(players, {2: other})
        self.assertNotIn("stamina_until", repo.load("tester"))
        self.assertNotIn("_action_queue", repo.load("tester"))
        restored = self.new_player("tester", 1, AccountLoader(repo))
        self.server.bus.publish_unbound("player_tick", session=restored, tick=300)
        self.server.bus.publish_unbound("player_tick", session=other, tick=300)
        self.assertEqual(restored.varps.get_varp(1575), 17)
        self.assertEqual(restored.varps.get_varp(277), 256)
        self.assertEqual(resolve_max_hit(restored, CHROMATIC, 65), 65)
        self.assertCountEqual(restored.varps.flush_changed(), [
            encode_varp(1575, 17, ""), encode_varp(277, 256, ""),
        ])
        restored.packet_writer.send_raw.assert_not_called()
        self.assertEqual(tick_action_deadline(other, varbits.stamina_active), 350)
        self.assertEqual(other.varps.get_varbit(25), 1)
        self.assertEqual(other.varps.get_varbit(3981), 16)
        self.assertEqual(resolve_max_hit(other, CHROMATIC, 65), 50)

    def test_energy_potion_changes_only_the_clicked_dose_before_feedback(self):
        self.inv[0], self.inv[3] = (3012, 1), (3008, 1)
        self.player.action_delay = 105
        weak_queue(self.player, "catch", 5, Mock())
        self.player.interaction = SimpleNamespace()
        observed = []
        self.player.packet_writer.send_raw.side_effect = lambda *_, **kwargs: observed.append(self.inv[3])
        for tick, item, result, energy, message in (
            (100, 3008, 3010, 65, "You have 3 doses of potion left."),
            (103, 3010, 3012, 80, "You have 2 doses of potion left."),
            (106, 3012, 3014, 95, "You have 1 dose of potion left."),
            (109, 3014, 229, 100, "You have finished your potion."),
        ):
            self.server.tick = tick
            observed.clear()
            packets = self.click((3, item), (3, item), (0, 3012))
            self.assertEqual(self.inv[0], (3012, 1))
            self.assertEqual(self.inv[3], (result, 1))
            self.assertIsNone(self.player.interaction)
            self.assertFalse(has_action(self.player, "catch"))
            self.assertEqual(self.player.run_energy, energy)
            self.assertEqual(self.player.potion_delay_until, tick + 3)
            self.assertEqual(self.player.action_delay, 105)
            self.assertEqual(self.player.player_info_state.pending_seq, (829, 0))
            self.assertEqual(packets, [
                effect_codecs.synth_sound(2401),
                social_codecs.game_message("You drink some of your energy potion."),
                social_codecs.game_message(message),
                self.update(3),
                player_codecs.run_energy(energy * 100),
                self.snapshot(),
            ])
            self.assertEqual(observed[0], (result, 1))
            self.server.tick += 2
            self.assertEqual(self.click((0, 3012)), [])

    def test_invalid_or_stale_doses_cannot_overwrite_the_slot(self):
        for entry in (None, (385, 1), (3012, 0), (3012, 2)):
            with self.subTest(entry=entry):
                self.inv[3] = entry
                expected = [self.snapshot()] if entry is None or entry[0] != 3012 else []
                self.assertEqual(self.click((3, 3012), (28, 3012)), expected)
                self.assertEqual(self.inv[3], entry)
                self.assertEqual(self.player.run_energy, 50)
                self.assertIsNone(self.player.player_info_state.pending_seq)
                self.assertEqual(getattr(self.player, "potion_delay_until", 0), 0)

    def test_final_dose_with_no_container_rejects_invalid_stacks(self):
        self.inv[3] = (27341, 2)
        self.enter_toa()
        self.assertEqual(self.click((3, 27341)), [])
        self.assertEqual(self.inv[3], (27341, 2))
        self.assertEqual(getattr(self.player, "adrenaline_until", 0), 0)

    def enter_toa(self, *invocations, member=None, cached=False):
        self.store.defs.update({
            4112: (83, 8, 8), 1777: (499, 3, 5), 10670: (1021, 28, 28),
            275: (108, 0, 0), 276: (108, 1, 31), 2668: (439, 8, 8),
            14345: (3588, 0, 1), 14354: (3589, 10, 13), 14380: (3592, 12, 22),
        })
        for slot in range(8):
            start = 2 + 5 * slot if slot < 6 else 5 * (slot - 6)
            self.store.defs[14346 + slot] = (3588 if slot < 6 else 3589, start, start + 4)
            self.store.defs[14362 + slot] = (3590, slot + 2, slot + 2)
        self.addCleanup(current_world().zone_updates.clear_pending)
        if cached:
            cache = CacheStore(TEST_CACHE)
            self.addCleanup(cache.close)
            loader = GameMapLoader(cache)
            loader._loc_types, selectors = packed_scenery(cache.cache_dir)
            loader._scenery_selectors = tuple(map(set, selectors))
            self.server.loc_world = LocWorld(loader.collision, loader._loc_types)
        else:
            loader = Mock(static_locs={}, loc_angles={}, collision=CollisionFlagMap())
            loader.find_path.return_value = []
            for x, z, level, *_ in toa_scaling.ENTRY_SPAWNS.values():
                for dx in range(0, 64, 8):
                    for dz in range(0, 64, 8):
                        loader.collision.set((x & ~63) + dx, (z & ~63) + dz, level, 0)
            self.server.loc_world = LocWorld(loader.collision, {})
        self.server.loc_world.loc_angles = loader.loc_angles
        self.server.loc_world.static_locs = loader.static_locs
        self.raid_loader = self.server.map_loader = loader
        if cached:
            for square in (14160, 14672, 15698, 15444, 15700, 14162, 14164, 15186, 15188, 14674, 14676, 15184, 15696):
                loader.load_square(square >> 8, square & 255)
        ghost = NpcTypeData(11695, ready_anim=5538, walk_anim=5539)
        self.server.ground_objs = GroundObjRegistry()
        self.server.npc_world = NpcWorld(npc_types={ghost.id: ghost})
        self.server._players = {1: self.player}
        self.manager = InstanceManager(self.server)
        self.enterContext(patch.object(current_world(), "instance_manager", self.manager))
        self.enterContext(patch.object(current_world(), "teleport_validators", []))
        self.server.persistence_registry = PersistenceRegistry()
        self.server.obj_types = {
            obj: SimpleNamespace(cost=self.defs.objs[obj].get_int("cost", 1),
                                 tradeable=True, name=self.defs.objs[obj].name)
            for obj in (385, 379, 995, 4151, 13190)
        }
        self.toa = ToaInstanceScript()
        self.toa.startup(self.server.bus, self.server)
        if invocations or member:
            party = self.toa.parties.create_party(self.player)
            if member:
                self.server._players[2] = member
                self.assertTrue(self.toa.parties.join_party(member, party))
            for index, (_, _, _, name) in enumerate(toa_party.INVOCATIONS):
                if name in invocations:
                    toa_party._inv_toggle(party, index)
        for entrant in (self.player, member):
            if entrant is not None:
                self.server.bus.publish("loc_op1", 46089, session=entrant, info={})
                self.finish_travel(entrant)
        return self.manager.session_for_player(self.player)

    @staticmethod
    def finish_travel(player):
        if player.ui.contains_overlay(174):
            for _ in range(6):
                process_queues(player)

    def move_party(self, instance, key):
        for player in tuple(instance.players.values()):
            if not self.toa._go_to_room(instance, key, player):
                return False
            self.finish_travel(player)
        return True

    def assert_refused(self, item, message="You can only consume this within the Tombs of Amascut."):
        self.inv[3] = (item, 1)
        self.assertEqual(self.click((3, item)), [social_codecs.game_message(message)])
        self.assertEqual(self.inv[3], (item, 1))
        self.assertEqual(self.player.hp, 20)
        self.assertIsNone(self.player.player_info_state.pending_seq)
        for field in ("food_delay_until", "potion_delay_until", "adrenaline_until", "salt_until"):
            self.assertEqual(getattr(self.player, field, 0), 0, field)
        self.assertFalse(self.player.toa_restores)

    def test_silk_requires_membership_but_allows_both_invocations(self):
        for item in (27323, 27325):
            with self.subTest(item=item):
                self.assert_refused(item)
        self.enter_toa("On a Diet", "Dehydration")
        self.inv[3] = (27323, 1)
        self.player.food_delay_until = 102
        self.player.action_delay = 101
        packets = self.click((3, 27323))
        self.assertEqual(self.inv[3], (27325, 1))
        self.assertEqual(self.player.food_delay_until, 102)
        self.assertEqual(self.player.action_delay, 101)
        self.assertEqual(self.player.potion_delay_until, 103)
        self.assertIn(social_codecs.game_message("You consume the silk dressing."), packets)
        self.assertEqual(packets[-4:], [
            self.update(3), player_codecs.update_stat(STAT_HITPOINTS, 25, 1154),
            encode_varp(3079, 100, "")[:2], script_codecs.run_client_script(5931, 4373, 195),
        ])
        self.assertEqual(self.click((3, 27325)), [])
        self.server.tick = 103
        self.assertEqual(self.click((3, 27323)), [self.snapshot()])
        packets = self.click((3, 27325))
        self.assertIsNone(self.inv[3])
        self.assertEqual(packets[-1], script_codecs.run_client_script(5931, 4373, 198))
        for tick in range(103, 199):
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            self.assertEqual(self.player.hp, min(60, 30 + (tick - 103) // 5 * 5), tick)
            self.assertEqual(bool(self.player.toa_restores), tick < 198, tick)

    def test_silk_restores_five_immediately_and_nineteen_more_times(self):
        self.enter_toa()
        self.inv[3] = (27323, 1)
        self.click((3, 27323))
        self.assertEqual(self.player.hp, 25)
        self.player.packet_writer.reset_mock()
        damage = 0
        for tick in range(100, 201):
            self.server.tick = tick
            if tick in (129, 159, 189):
                damage += 30
                self.player.hp -= 30
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            restored = self.player.hp + damage - 20
            self.assertEqual(restored, min(100, 5 + (tick - 100) // 5 * 5), tick)
        packets = [call.args for call in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(len(packets), 21)
        self.assertEqual(packets[-3:], [
            player_codecs.update_stat(STAT_HITPOINTS, 30, 1154),
            script_codecs.run_client_script(5931, 4373, 0),
            social_codecs.game_message("The effects of the silk dressing have worn off."),
        ])

    def test_silk_preserves_overboost_and_caps_after_damage(self):
        self.enter_toa()
        self.player.hp = 65
        self.inv[3] = (27325, 1)
        self.click((3, 27325))
        self.assertEqual(self.player.hp, 65)
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=105)
        self.assertEqual(self.player.hp, 65)
        self.player.hp = 58
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=110)
        self.assertEqual(self.player.hp, 60)

    def test_scarab_restores_only_the_user_on_crack_then_eight_times(self):
        member = self.new_player("other", 2)
        self.enter_toa("On a Diet", "Dehydration", member=member)
        xp = xp_for_level(99) * 100
        member.stats[STAT_PRAYER] = [1, xp]
        self.player.stats[STAT_PRAYER] = [1, xp]
        self.inv[0] = (6714, 1)
        self.inv[3] = (27335, 1)
        packets = self.click((3, 27335))
        self.assertEqual(self.inv[3], (27337, 1))
        self.assertEqual(self.player.stats[STAT_PRAYER], [9, xp])
        self.assertEqual(packets[-4:], [
            self.update(3), player_codecs.update_stat(STAT_PRAYER, 9, xp // 100),
            encode_varp(3079, 100, "")[:2], script_codecs.run_client_script(5931, 4374, 132),
        ])
        self.assertEqual(self.click((3, 27337)), [])
        self.assertEqual(self.click((3, 27335)), [self.snapshot()])
        self.raid_door(46164, 2)
        self.assertEqual(self.manager.session_for_player(self.player).toa_raid.current_room, "het")
        self.player.packet_writer.reset_mock()
        for tick in range(100, 138):
            self.server.tick = tick
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            expected = 9 + 8 * min(8, (tick - 100) // 4)
            self.assertEqual(self.player.stats[STAT_PRAYER], [expected, xp], tick)
        self.assertEqual(member.stats[STAT_PRAYER], [1, xp])
        self.assertEqual([call.args for call in self.player.packet_writer.send_raw.call_args_list], [
            *(player_codecs.update_stat(STAT_PRAYER, level, xp // 100) for level in range(17, 74, 8)),
            script_codecs.run_client_script(5931, 4374, 0),
            social_codecs.game_message("The effects of the blessed crystal scarab have worn off."),
        ])

    def test_scarab_refresh_replaces_pending_pulses_and_leaves_no_vial(self):
        self.enter_toa()
        self.player.stats[STAT_PRAYER] = [0, xp_for_level(99) * 100]
        self.inv[3] = (27335, 1)
        self.click((3, 27335))
        self.server.tick = 103
        packets = self.click((3, 27337))
        self.assertIsNone(self.inv[3])
        self.assertEqual(packets[-1], script_codecs.run_client_script(5931, 4374, 135))
        for tick in range(103, 140):
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            self.assertEqual(self.player.stats[STAT_PRAYER][0], 16 + 8 * min(8, (tick - 103) // 4), tick)

    def test_scarab_preserves_overboost_then_caps_at_earned_prayer(self):
        xp = xp_for_level(53) * 100 - 1
        self.player.stats[STAT_PRAYER] = [60, xp]
        for item in (27335, 27337):
            with self.subTest(item=item):
                self.assert_refused(item)
        self.enter_toa()
        self.click((3, 27337))
        self.assertEqual(self.player.stats[STAT_PRAYER], [60, xp])
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=104)
        self.assertEqual(self.player.stats[STAT_PRAYER], [60, xp])
        self.player.stats[STAT_PRAYER][0] = 50
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=108)
        self.assertEqual(self.player.stats[STAT_PRAYER], [52, xp])

    def test_adrenaline_refusal_then_two_doses_without_a_vial(self):
        self.assert_refused(27339)
        instance = self.enter_toa()
        for item, result in ((27339, (27341, 1)), (27341, None)):
            packets = self.click((3, item), (3, item))
            self.assertEqual(self.inv[3], result)
            expected = [self.update(3)]
            if item == 27339:
                expected.append(encode_varp(3590, 6, "")[:2])
            expected.extend([
                encode_varp(3079, self.server.tick, "")[:2],
                script_codecs.run_client_script(5931, 4375, self.server.tick + 250),
                self.snapshot(),
            ])
            self.assertEqual(packets[3:], expected)
            self.assertEqual(self.player.varps.get_varbit(14361), 1)
            self.assertEqual(self.player.adrenaline_until, self.server.tick + 250)
            self.assertEqual(self.player.potion_delay_until, self.server.tick + 3)
            if result:
                self.raid_door(46164, 2)
                self.assertEqual(instance.toa_raid.current_room, "het")
                self.assertEqual(self.click((3, 27341)), [])
                self.assertEqual(self.inv[3], result)
            self.server.tick += 3

    def drink_adrenaline(self):
        instance = self.enter_toa()
        self.inv[3] = (27339, 1)
        self.click((3, 27339))
        self.assertEqual(self.inv[3], (27341, 1))
        return instance

    def test_adrenaline_discounts_the_actual_special_before_payment_and_expires(self):
        self.drink_adrenaline()
        player = self.player
        player.worn[WEARPOS_RIGHTHAND] = (1305, 1)
        equipment = EquipmentDefs(self.defs)
        with patch("content.combat.spec_attacks._generic_melee_spec", return_value=True) as strike:
            for tick, energy, fired in ((100, 125, True), (350, 125, False), (351, 250, True)):
                with self.subTest(tick=tick):
                    self.server.tick = tick
                    self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
                    player.varps.set_varp(300, energy)
                    player.varps.set_varp(301, 1)
                    result = try_spec_attack(self.server, equipment, None, player, player.combat,
                                             None, "melee", tick)
                    self.assertIs(result, fired)
                    self.assertEqual(player.varps.get_varp(300), 0 if fired else energy)
                    self.assertEqual(player.varps.get_varp(301), 0)
            self.assertEqual(strike.call_count, 2)

    def test_adrenaline_respects_special_requirements_and_rounds_after_cost_changes(self):
        self.drink_adrenaline()
        for cost, expected in ((0, 0), (9, 9), (10, 5), (11, 6), (251, 126)):
            with self.subTest(cost=cost):
                self.assertEqual(adjusted_cost(self.server, self.player, cost), expected)
        self.assertEqual(adjusted_cost(self.server, self.new_player("other", 2), 250), 250)
        self.server.bus.subscribe_unbound("special_attack_adjust_cost", lambda event: setattr(event, "cost", 101))
        self.assertEqual(adjusted_cost(self.server, self.player, 250), 51)

    def test_discounted_powershot_still_requires_energy_before_spending_arrows(self):
        self.drink_adrenaline()
        player = self.player
        player.worn[WEARPOS_RIGHTHAND] = (859, 1)
        player.worn[WEARPOS_QUIVER] = (892, 3)
        npc = Npc(7, 2790, None, player.cur_x + 1, player.cur_z, 0, hp=80, max_hp=80)
        equipment = EquipmentDefs(self.defs)
        with (patch("content.combat.specials.magic_longbow._broadcast_proj_anim"),
              patch("content.combat.specials.magic_longbow.roll_ranged_hits", return_value=[0]),
              patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0)):
            for energy, fired in ((174, False), (175, True)):
                with self.subTest(energy=energy):
                    player.varps.set_varp(300, energy)
                    player.varps.set_varp(301, 1)
                    result = try_spec_attack(self.server, equipment, {}, player, player.combat,
                                             npc, "ranged", 100)
                    self.assertIs(result, fired)
                    self.assertEqual(player.worn[WEARPOS_QUIVER], (892, 2 if fired else 3))
                    self.assertEqual(player.varps.get_varp(300), 0 if fired else 174)
                    self.assertEqual(player.varps.get_varp(301), 0)

    def test_adrenaline_refresh_replaces_warning_and_expiry_and_preserves_party_bits(self):
        self.drink_adrenaline()
        player = self.player
        self.server.tick = 330
        self.click((3, 27341))
        player.packet_writer.reset_mock()
        for tick in (333, 350, 562, 563, 564, 579, 580, 581):
            self.server.tick = tick
            self.server.bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(player.varps.get_varbit(14361), int(tick < 580))
            self.assertEqual(adjusted_cost(self.server, player, 250), 125 if tick < 580 else 250)
        self.assertEqual(player.varps.get_varp(3590), 4)
        self.assertEqual(player.adrenaline_until, 0)
        self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
            social_codecs.game_message("The effects of the liquid adrenaline will wear off in 10 seconds."),
            script_codecs.run_client_script(5931, 4375, 0),
            social_codecs.game_message("The effects of the liquid adrenaline have worn off."),
        ])

    def activate_raid_effects(self):
        instance = self.drink_adrenaline()
        self.server.tick = 103
        self.inv[3] = (27335, 1)
        self.click((3, 27335))
        self.server.tick = 106
        self.inv[3] = (27323, 1)
        self.click((3, 27323))
        self.assertEqual(sorted(self.player.toa_restores.values()), [135, 201])
        self.player.stats[STAT_PRAYER] = [1, xp_for_level(99) * 100]
        self.server.tick = 107
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=107)
        self.server.tick = 109
        self.inv[3] = (27343, 1)
        self.click((3, 27343))
        self.assertEqual(self.player.salt_until, 909)
        return instance

    def test_tears_restore_only_combat_and_share_prayer_diagonally(self):
        member = self.new_player("Member", 2)
        self.enter_toa(member=member)
        player = self.player
        member.cur_x, member.cur_z = player.cur_x + 1, player.cur_z - 1
        xp = xp_for_level(59) * 100
        stats = (STAT_ATTACK, STAT_STRENGTH, STAT_DEFENCE, STAT_RANGED, STAT_MAGIC)
        for stat in (*stats, STAT_SAILING, STAT_PRAYER):
            player.stats[stat] = [1, xp]
            member.stats[stat] = [1, xp]
        self.inv[0] = (6714, 1)
        self.inv[3] = (27327, 1)
        member.packet_writer.reset_mock()
        self.click((3, 27327))
        self.assertEqual(self.inv[3], (27329, 1))
        self.assertEqual(player.stats[STAT_PRAYER], [25, xp])
        self.assertEqual(player.stats[STAT_SAILING], [1, xp])
        self.assertEqual(player.hp, 20)
        for stat in stats:
            self.assertEqual(player.stats[stat], [18, xp])
            self.assertEqual(member.stats[stat], [1, xp])
        self.assertEqual(member.stats[STAT_PRAYER], [16, xp])
        self.assertEqual([c.args for c in member.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_PRAYER, 16, xp // 100),
            social_codecs.game_message("tester has restored some of your prayer points."),
        ])
        player.stats[STAT_PRAYER][0] = 70
        member.stats[STAT_PRAYER][0] = 58
        self.server.tick += 3
        self.click((3, 27329))
        self.assertEqual(player.stats[STAT_PRAYER][0], 70)
        self.assertEqual(member.stats[STAT_PRAYER][0], 59)

    def test_tears_exclude_ineligible_allies(self):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        state = instance.toa_raid.get_player("member")
        for reason in ("distant", "plane", "ghost", "full", "boosted", "left"):
            with self.subTest(reason=reason):
                if reason == "left":
                    self.toa.default_leave_flow(member)
                member.cur_x = self.player.cur_x + (2 if reason == "distant" else 0)
                member.cur_z = self.player.cur_z
                member.cur_level = self.player.cur_level + int(reason == "plane")
                state.is_ghost = reason == "ghost"
                prayer = {"full": 50, "boosted": 60}.get(reason, 1)
                member.stats[STAT_PRAYER] = [prayer, xp_for_level(50) * 100]
                member.packet_writer.reset_mock()
                self.inv[3] = (27333, 1)
                self.click((3, 27333))
                self.assertIsNone(self.inv[3])
                self.assertEqual(member.stats[STAT_PRAYER][0], prayer)
                member.packet_writer.send_raw.assert_not_called()
                self.server.tick += 3

    def test_scarab_is_independent_for_party_members_after_leader_exit(self):
        member = self.new_player("other", 2)
        self.enter_toa(member=member)
        for player in (member, self.player):
            player.stats[STAT_PRAYER] = [0, xp_for_level(60) * 100]
            _get_inv(player)[3] = (27335, 1)
            self.send_inputs(player, client_encoders.if_buttonx(149 << 16, 2, 3, 27335))
        self.toa.default_leave_flow(self.player)
        for player in (member, self.player):
            self.server.bus.publish_unbound("player_tick", session=player, tick=104)
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 8)
        self.assertEqual(member.stats[STAT_PRAYER][0], 16)

    def assert_raid_effects_cleared(self):
        self.assertFalse(self.player.toa_restores)
        self.assertEqual(self.player.adrenaline_until, 0)
        self.assertEqual(self.player.varps.get_varbit(14361), 0)
        self.assertEqual(adjusted_cost(self.server, self.player, 250), 250)
        packets = [call.args for call in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(self.player.salt_until, 0)
        self.assertEqual(self.player.varps.get_varbit(14344), 0)
        for buff in (4373, 4374, 4375, 4376):
            self.assertEqual(packets.count(script_codecs.run_client_script(5931, buff, 0)), 1)
        for effect in ("silk dressing", "liquid adrenaline", "blessed crystal scarab", "smelling salts"):
            self.assertNotIn(social_codecs.game_message(f"The effects of the {effect} have worn off."), packets)

    def test_scarab_expiry_leaves_silk_and_adrenaline_active(self):
        self.activate_raid_effects()
        for tick in range(110, 137):
            self.server.tick = tick
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=tick)
            if tick == 111:
                self.assertEqual(self.player.hp, 30)
                self.assertEqual(self.player.stats[STAT_PRAYER][0], 17)
        self.assertEqual(list(self.player.toa_restores.values()), [201])
        self.assertEqual(self.player.hp, 55)
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 65)
        self.assertEqual(adjusted_cost(self.server, self.player, 250), 125)
        self.assertEqual(self.player.varps.get_varbit(14361), 1)
        self.assertEqual(self.player.varps.get_varbit(14344), 31)

    def test_login_cancels_stale_restores_before_the_next_pulse(self):
        self.activate_raid_effects()
        self.player.stats[STAT_PRAYER] = [1, xp_for_level(60) * 100]
        self.server.bus.publish_unbound("session_engine_login", session=self.player)
        self.server.bus.publish_unbound("player_tick", session=self.player, tick=111)
        self.assert_raid_effects_cleared()
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 1)

    def test_raid_effects_clear_on_death(self):
        self.activate_raid_effects()
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(2)
        self.assertEqual(self.player.hp, 0)
        self.advance_death(5)
        self.assert_raid_effects_cleared()

    def test_raid_exit_clears_supplies_and_bag_but_preserves_notes_and_ordinary_items(self):
        self.enter_toa()
        supplies = [27295, 27296, 27297, 27314, 27351, *range(27315, 27350, 2)]
        for slot, item in enumerate(supplies):
            self.inv[slot] = (item, 1)
        self.inv[26] = (27316, 5)
        self.inv[27] = (385, 1)
        bag = get_inv(self.player, 810)
        bag[0] = (27343, 1)
        self.inv.clear_modified()
        self.player.packet_writer.reset_mock()
        self.toa.default_leave_flow(self.player)
        self.assertFalse(any(bag))
        self.assertEqual(list(self.inv), [None] * 26 + [(27316, 5), (385, 1)])
        packets = [c.args for c in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(self.update(*range(len(supplies)))), 1)

    def test_raid_effects_clear_when_the_player_leaves(self):
        self.activate_raid_effects()
        self.toa.default_leave_flow(self.player)
        self.assert_raid_effects_cleared()

    def test_raid_effects_clear_on_forced_raid_teardown(self):
        instance = self.activate_raid_effects()
        self.manager.destroy(instance)
        self.assert_raid_effects_cleared()

    def test_logout_clears_raid_effects_once_and_login_resets_stale_varbit(self):
        self.activate_raid_effects()
        logout = PlayerLogoutProcess(self.server._players, Mock(), bus=self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.assert_raid_effects_cleared()
        self.player.varps.set_varbit(14361, 1)
        self.player.varps.set_varbit(14344, 32)
        self.server.bus.publish_unbound("session_engine_login", session=self.player)
        self.assert_raid_effects_cleared()

    def test_all_supply_chains_require_membership_in_the_current_room(self):
        supplies = ((27315, 27317), (27323, 27325), (27327, 27329), (27347, 27349),
                    (27343, 27345), (27335, 27337), (27339, 27341))
        instance = self.enter_toa()
        other = self.new_player("other", 2)
        self.server._players[2] = other
        self.toa.on_enter_object(other)
        self.finish_travel(other)
        self.player.cur_x, self.player.cur_z = 3359, 9113
        for item, _ in supplies:
            with self.subTest(outside=item):
                self.assert_refused(item)
        self.player.cur_x, self.player.cur_z = (3552, 5152)
        for item, result in supplies:
            with self.subTest(inside=item):
                self.inv[3] = (item, 1)
                self.click((3, item))
                self.assertEqual(self.inv[3], (result, 1))
                self.server.tick += 3

    def test_occupying_another_partys_instance_does_not_grant_membership(self):
        self.enter_toa()
        other = self.new_player("other", 2)
        self.server._players[2] = other
        self.toa.on_enter_object(other)
        self.finish_travel(other)
        instance = self.manager.session_for_player(other)
        result = self.manager.join(self.player, instance, force_access=True)
        self.toa.complete_instance_entry(self.player, result)
        self.assertEqual(result[0], "failed")
        self.assertNotIn("tester", instance.occupants)
        self.toa.default_leave_flow(self.player)
        self.assert_refused(27339)

    def test_exit_revokes_supplies_and_invocations(self):
        self.enter_toa("On a Diet")
        self.toa.default_leave_flow(self.player)
        self.assert_refused(27339)
        self.inv[3] = (385, 1)
        self.click((3, 385))
        self.assertEqual(self.player.hp, 40)

    def test_party_member_can_use_supplies_after_leader_exit(self):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        self.toa.default_leave_flow(self.player)
        self.assertEqual(instance.toa_raid.original_players, ["member"])
        self.assert_refused(27339)
        logout = PlayerLogoutProcess(self.server._players, Mock(), bus=self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.assertIs(self.manager.session_for_player(member), instance)
        inv = _get_inv(member)
        inv[3] = (27339, 1)
        self.send_inputs(member, client_encoders.if_buttonx(149 << 16, 2, 3, 27339))
        self.assertEqual(inv[3], (27341, 1))

    def test_missing_last_occupant_releases_room_and_actors(self):
        from api.combat.combat_formulas.pvn_formulas import _player_in_toa

        instance = self.enter_toa()
        self.assertTrue(_player_in_toa(self.player))
        self.move_party(instance, "tomb")
        actor, = self.manager.npcs.members(instance.id)
        self.server._players.clear()
        self.manager.process_tick(self.server.tick + 1)
        self.assertIsNone(self.manager.session_for_id(instance.id))
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertFalse(_player_in_toa(self.player))
        self.assertIsNone(self.server.npc_world.get(actor.index))
        self.assertTrue(instance.destroyed)

    def start_het(self, *invocations):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(*invocations, member=member)
        self.raid_door(46164, 2)
        self.raid_door(46164, 2, member)
        raid = instance.toa_raid
        room = raid.get_or_create_room("het")
        toa_mechanics.start_room(room, raid, self.server.tick)
        self.player.cur_x, self.player.cur_z = (3680, 5280)
        return instance, room, member

    def raid_dialogs(self):
        self.inputs.packet_registry = self.server.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.server.bus, self.server.packet_registry)

    def raid_door(self, loc, op=1, player=None):
        self.server.bus.publish(f"loc_op{op}", loc, session=player or self.player, info={"id": loc})
        self.finish_travel(player or self.player)

    def raid_reply(self, pick):
        self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, pick))
        self.finish_travel(self.player)

    def test_incomplete_puzzle_cannot_advance_without_game_state(self):
        instance, room, _ = self.start_het()
        raid = instance.toa_raid
        self.assertIsNotNone(raid.game_state.pop("het")["seal"].npc)
        self.assertNotIn("het", raid.game_state)
        self.raid_door(45131)
        self.assertEqual(raid.current_room, "het")
        raid.game_state["het"] = {"complete": True}
        for stage in (toa_scaling.EncounterStage.STARTED, toa_scaling.EncounterStage.NOT_STARTED):
            room.stage = stage
            self.raid_door(45131, 2)
            self.assertEqual(raid.current_room, "het")

    def test_puzzle_confirmation_and_party_quick_entry_advance_once(self):
        self.raid_dialogs()
        instance, room, member = self.start_het()
        raid = instance.toa_raid
        room.stage = toa_scaling.EncounterStage.COMPLETED
        self.raid_door(45131)
        self.raid_reply(2)
        self.assertEqual(raid.current_room, "het")
        self.raid_door(45131)
        self.raid_door(45131, 2, member)
        self.assertEqual(raid.current_room, "akkha")
        room_before = instance.toa_raid.room
        self.raid_reply(1)
        self.raid_door(45131, 2)
        self.assertIs(instance.toa_raid.room, room_before)
        for player in (member, self.player):
            self.assertEqual((player.cur_x, player.cur_z), (3696, 5407))
            self.assertEqual(player.cur_level, 1)
        self.assertFalse(raid.paths_cleared)

    def test_puzzle_reply_requires_same_attempt_and_member(self):
        self.raid_dialogs()
        instance, room, _ = self.start_het()
        raid = instance.toa_raid
        room.stage = toa_scaling.EncounterStage.COMPLETED
        self.raid_door(45131)
        self.player.cur_x += 1
        self.raid_reply(1)
        self.assertEqual(raid.current_room, "het")
        self.raid_door(45131)
        raid.record_wipe()
        self.raid_reply(1)
        self.assertEqual(raid.current_room, "het")
        self.raid_door(45131)
        self.move_party(instance, "het")
        self.raid_reply(1)
        self.assertEqual(raid.current_room, "het")
        self.raid_door(45131)
        self.manager.handle_logout(self.player)
        self.raid_reply(1)
        self.assertEqual(raid.current_room, "het")

    def test_puzzle_doors_require_their_own_encounter(self):
        self.raid_dialogs()
        instance = self.enter_toa()
        raid = instance.toa_raid
        for key, door, boss in (("het", 45131, "akkha"), ("apmeken", 45500, "baba"),
                                ("scabaras", 45337, "kephri")):
            with self.subTest(key=key):
                self.move_party(instance, key)
                raid.room_states[key].stage = toa_scaling.EncounterStage.COMPLETED
                self.raid_door(45397, 2)
                self.raid_door(door)
                self.assertEqual(raid.current_room, key)
                self.raid_reply(1)
                self.assertEqual(raid.current_room, boss)

    def enter_crondis(self):
        instance = self.enter_toa()
        self.enterContext(patch.object(current_world(), "ground_objs", self.server.ground_objs))
        self.server.map_loader = Mock()
        self.raid_door(46161, 2)
        return instance, instance.toa_raid.game_state["crondis"]

    def fill_container(self):
        instance = self.manager.session_for_player(self.player)
        world = instance.loc_world
        for sx, sz in ((3926, 5250), (3940, 5250), (3926, 5306), (3940, 5306)):
            x, z = (sx, sz)
            if not world.loc_types:
                world.loc_angles.setdefault((x, z, 0, 45398), (10, 0 if sz == 5250 else 2))
            if world.live_loc_is(x, z, 0, 45398)[0] is not None:
                self.server.bus.publish("loc_op1", 45398, session=self.player,
                                        info={"id": 45398, "x": x, "z": z})
                process_queues(self.player)
                return
        self.fail("No live Crondis waterfall")

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_crondis_waterfalls_use_live_placement_and_party_refill(self):
        from content.bosses.toa import crondis_container as container

        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member, cached=True)
        loader = self.server.map_loader = self.raid_loader
        self.raid_door(46161, 2)
        world = instance.loc_world
        dispatcher = InteractionDispatcher(entity_definitions(), self.server.npc_world)
        dispatcher.bus = self.server.bus
        dispatcher.loc_world = world
        player = self.player
        player._collision_ref = world.collision
        for sx, sz, angle in ((3926, 5250, 0), (3940, 5250, 0), (3926, 5306, 2), (3940, 5306, 2)):
            pos = (sx, sz)
            self.assertEqual(world.live_loc_is(*pos, 0, 45398), (10, angle))
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(player, loader)
        x, z = (3926, 5250)
        player.cur_x = player.prev_x = x + 3
        player.cur_z = player.prev_z = z + 5
        world.begin_cycle(100)

        def use(packet):
            op, payload = packet
            self.assertTrue(dispatcher.handle(player, op[0], payload))
            process_interaction(player, loader, self.server.bus, self.server.tick)

        fill = client_encoders.oploc(1, 45398, x, z)
        use(fill)
        self.assertEqual(world.live_loc_is(x, z, 0, 45398), (10, 0))
        self.inv[0] = (27295, 1)
        player.run_energy = 49
        packet, payload = client_encoders.oploct(149 << 16, 0, 27295, 45398, x, z)
        self.assertTrue(dispatcher.handle(player, packet[0], payload))
        self.inv[1], self.inv[0] = self.inv[0], None
        process_interaction(player, loader, self.server.bus, self.server.tick)
        self.assertEqual(container.water(player, 1), 0)
        self.inv[0], self.inv[1] = self.inv[1], None
        use(client_encoders.oploct(149 << 16, 0, 27295, 45398, x, z))
        self.assertEqual(container.water(player, 0), 100)
        self.assertEqual(player.run_energy, 69)
        self.assertTrue(is_delayed(player))
        process_queues(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(world.live_loc_is(x, z, 0, 45399), (10, 0))
        self.assertEqual(world.remaining_ticks(x, z, 0, 10), 110)
        container.set_water(player, 0, 0)
        use(fill)
        self.assertEqual(container.water(player, 0), 0)
        use(client_encoders.oploct(149 << 16, 0, 27295, 45399, x, z))
        self.assertEqual(container.water(player, 0), 0)
        world.process_reverts(209, ())
        self.assertIsNone(world.live_loc_is(x, z, 0, 45398)[0])
        world.process_reverts(210, ())
        self.assertEqual(world.live_loc_is(x, z, 0, 45398), (10, 0))
        player.run_energy = 50
        use(fill)
        self.assertEqual(container.water(player, 0), 100)
        self.assertEqual(player.run_energy, 50)
        self.move_party(instance, "nexus")
        self.assertIsNone(world.remaining_ticks(x, z, 0, 10))
        world.process_reverts(320, ())
        self.assertEqual(world.live_loc_is(x, z, 0, 45398), (10, 0))

    def pass_crondis_barrier(self, instance, op=2):
        x, z = (3950, 5280)
        self.player.cur_x, self.player.cur_z = x + 1, z
        self.server.bus.publish(f"loc_op{op}", 45135, session=self.player, info={"id": 45135, "x": x, "z": z})

    def active_crocodile(self):
        from api.npc.combat_npc_defs import NpcCombatDef

        self.enterContext(patch("content.bosses.toa.crondis_crocodiles.randint", return_value=46))
        combat = self.server.combat_system
        combat.server = self.server
        combat.npc_combat = {11705: NpcCombatDef(11705, hitpoints=30, attackrate=7)}
        combat.engage_npc = CombatSystem.engage_npc.__get__(combat)
        instance, state = self.enter_crondis()
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(self.player, self.raid_loader)
        self.advance_death(46)
        croc, = self.manager.npcs.members(instance.id, lives=state["crocs"].actors)
        self.player.cur_x, self.player.cur_z = croc.cur_x + 1, croc.cur_z
        return instance, state, croc

    def bite_setup(self):
        from api.bosses.runtime.encounter_registry import EncounterRegistry
        from api.npc.npc_content_loader import _build_melee_specs
        from content.npcs import crocodile_lvl71

        instance, state, croc = self.active_crocodile()
        combat = self.server.combat_system
        defs = combat.npc_combat
        combat.npc_combat = SimpleNamespace(get=defs.get, file_cards={})
        registry = EncounterRegistry()
        for npc_id, spec in _build_melee_specs(
                crocodile_lvl71.__name__, crocodile_lvl71, crocodile_lvl71.npc_ids, defs):
            registry.register(npc_id, spec, {}, crocodile_lvl71.__name__)
        self.enterContext(patch.object(current_world(), "encounters", registry))
        self.inv[0] = (27295, 1)
        self.fill_container()
        self.advance_death(4)
        self.player.hp = self.player.max_hp = 99
        self.player.stats[STAT_PRAYER][0] = 30
        return instance, state, croc

    def swing(self, tick, *, miss=False):
        from api.combat.combat_scripts.combat_nvp import npc_combat_tick

        combat = self.server.combat_system
        with patch("api.combat.combat_scripts.combat_nvp.npc_style_rolls", return_value=(100, 0, 99)), \
                patch("api.bosses.runtime.effect_interpreter.random.random", return_value=1 if miss else 0):
            npc_combat_tick(self.server, combat.equipment, combat.npc_combat,
                            self.player, self.player.combat, tick)

    def land_bite(self, tick):
        from api.combat.hit.player_hit_processor import apply_incoming_hits

        apply_incoming_hits(self.server, self.player, self.player.combat, tick)

    def test_crondis_bite_checks_prayer_at_swing_and_again_on_impact(self):
        from content.bosses.toa import crondis_container as container

        _, state, croc = self.bite_setup()
        tick = self.server.tick
        self.swing(tick)
        self.assertEqual(croc.action_delay, tick + 7)
        self.assertEqual(croc.anim_id, 9804)
        self.land_bite(tick)
        self.assertEqual((self.player.hp, container.water(self.player, 0)), (99, 100))
        self.player.varps.set_varbit(4118, 1)
        container.set_water(self.player, 0, 15)
        self.land_bite(tick + 1)
        self.land_bite(tick + 1)
        self.assertEqual((self.player.hp, container.water(self.player, 0)), (81, 8))
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 18)
        self.swing(tick + 6)
        self.assertFalse(self.player.combat.incoming_hits)
        self.swing(tick + 7)
        self.player.varps.set_varbit(4118, 0)
        container.set_water(self.player, 0, 14)
        self.land_bite(tick + 8)
        self.assertEqual((self.player.hp, container.water(self.player, 0)), (75, 4))
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 18)
        self.swing(tick + 14, miss=True)
        self.player.varps.set_varbit(4118, 1)
        self.land_bite(tick + 15)
        self.assertEqual((self.player.hp, container.water(self.player, 0)), (75, 4))
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 18)
        self.swing(tick + 21)
        self.land_bite(tick + 22)
        self.assertEqual(container.water(self.player, 0), 0)
        state["palm"].absorb(state["palm"].npc, 30)
        self.advance_death(1)
        self.assertEqual(croc.action_delay, tick + 28)

    def test_crondis_bite_uses_only_accepted_recent_hazards(self):
        from content.bosses.toa import crondis_container as container

        _, state, croc = self.bite_setup()
        hazards = state["hazards"]
        tick = self.server.tick
        with patch("random.randint", return_value=4):
            for offset in range(14):
                hazards.hit(self.player, tick + offset, base=4, cooldown=2)
        self.assertEqual(hazards.recent_hits(self.player, tick + 13), 7)
        container.set_water(self.player, 0, 100)
        self.swing(tick + 13)
        self.assertEqual(self.player.combat.incoming_hits[0].damage, 36)
        self.land_bite(tick + 14)
        self.assertEqual(hazards.recent_hits(self.player, tick + 49), 7)
        self.assertEqual(hazards.recent_hits(self.player, tick + 50), 6)
        self.swing(tick + 60)
        self.assertEqual(self.player.combat.incoming_hits[0].damage, 21)
        self.land_bite(tick + 61)
        self.assertEqual(hazards.recent_hits(self.player, tick + 62), 0)
        self.player.hp = 5
        self.swing(tick + 67)
        self.assertEqual(self.player.combat.incoming_hits[0].damage, 5)
        croc.spawn_generation += 1
        self.land_bite(tick + 68)
        self.assertEqual(self.player.hp, 5)

    def test_crondis_bite_rejects_ghost_at_impact(self):
        from content.bosses.toa import crondis_container as container

        instance, _, _ = self.bite_setup()
        self.swing(self.server.tick)
        self.assertEqual(len(self.player.combat.incoming_hits), 1)
        instance.toa_raid.get_player("tester").is_ghost = True
        self.land_bite(self.server.tick + 1)
        self.assertEqual((self.player.hp, container.water(self.player, 0)), (99, 100))

    def test_crondis_crawl_survives_player_and_palm_target_switches(self):
        from api.combat.combat_scripts.combat_nvp import npc_combat_tick
        from engine.routefinder.collision_map import CollisionFlagMap

        instance, state, croc = self.active_crocodile()
        world = self.server.npc_world
        world.collision = CollisionFlagMap()
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                world.collision.set(croc.cur_x + dx, croc.cur_z + dz, 0, 0)
        palm = state["palm"]
        palm.absorb(palm.npc, 30)
        self.player.cur_x = croc.cur_x + 3
        self.inv[0] = (27295, 1)
        self.fill_container()
        self.advance_death(3)

        def advance():
            self.advance_death(1)
            world.process_world_main(self.server.tick)
            world.process_tick()
            npc_combat_tick(self.server, None, self.server.combat_system.npc_combat,
                            self.player, self.player.combat, self.server.tick)
            world.post_tick()
            return croc.cur_x, croc.cur_z

        start = croc.cur_x, croc.cur_z
        first = advance()
        self.assertEqual(first, (start[0] + 1, start[1]))
        self.assertEqual(advance(), first)
        second = advance()
        self.assertEqual(second, (start[0] + 2, start[1]))
        self.inv[0] = None
        self.assertEqual(advance(), second)
        self.assertIsNotNone(croc.route_destination)
        third = advance()
        self.assertNotEqual(third, second)
        # Turn back west so the east spawn stays inside the challenge.
        self.player.cur_x, self.player.cur_z = third[0] - 3, third[1]
        self.inv[0] = (27295, 1)
        self.fill_container()
        self.assertEqual(advance(), third)
        self.assertEqual(advance(), (third[0] - 1, third[1]))

    def test_crondis_targets_live_water_carrier_then_palm_and_rejects_ghost(self):
        instance, state, croc = self.active_crocodile()
        self.inv[0] = (27295, 1)
        self.fill_container()
        state["palm"].absorb(state["palm"].npc, 30)
        self.advance_death(3)
        self.assertIsNone(croc.target_index)
        self.advance_death(1)
        self.assertIs(croc.target_combat, self.player.combat.identity)
        self.assertIsNone(croc.route_destination)
        self.player.cur_z += 4
        self.advance_death(1)
        self.assertIsNone(croc.target_index)
        self.assertIsNotNone(croc.route_destination)
        self.player.cur_z -= 1
        self.advance_death(1)
        self.assertEqual(croc.target_index, self.player.player_index)
        instance.toa_raid.get_player("tester").is_ghost = True
        self.advance_death(1)
        self.assertIsNone(croc.target_index)
        self.assertIsNotNone(croc.route_destination)

    def test_crondis_retaliates_only_after_player_hit_without_container(self):
        from api.combat import npc_targeting
        from api.combat.combat_commons.types import PendingHit
        from api.combat.combat_scripts.combat_nvp import npc_combat_tick
        from api.combat.hit.npc_hit_processor import apply_pending_hits

        instance, state, croc = self.active_crocodile()
        player = self.player
        combat = player.combat
        defs = self.server.combat_system.npc_combat
        self.advance_death(4)

        def retaliate(tick, hit):
            combat.queue_npc_retaliation(croc, player.player_index, tick - 1)
            npc_targeting.process_retaliates(self.server, defs, player, combat, tick)
            if hit:
                combat.pending_hits.append(PendingHit(croc, 1, 1))
                apply_pending_hits(self.server, defs, {}, player, combat, tick)
            npc_combat_tick(self.server, None, defs, player, combat, tick)

        retaliate(160, False)
        self.assertIsNone(croc.target_index)
        self.inv[0] = (27295, 1)
        retaliate(170, True)
        self.assertEqual(croc.hp, 29)
        self.assertIsNone(croc.target_index)
        self.inv[0] = None
        retaliate(180, True)
        self.assertIs(croc.target_combat, combat.identity)
        self.assertEqual(croc.action_delay, 183)
        state["palm"].absorb(state["palm"].npc, 30)
        npc_combat_tick(self.server, None, defs, player, combat, 183)
        self.assertIsNone(croc.target_index)
        self.assertFalse(combat.incoming_hits)
        npc_targeting.disengage_on_logout(self.server.npc_world, player)
        self.assertFalse(croc.targeting.attackers)
        self.move_party(instance, "nexus")
        self.assertIsNone(croc.targeting)

    def test_crondis_use_on_palm_rechecks_slot_form_and_current_water_on_arrival(self):
        from content.bosses.toa import crondis_container as container

        instance, state = self.enter_crondis()
        loader = self.raid_loader
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(self.player, loader)
        palm = state["palm"]
        npc = palm.npc
        world = self.server.npc_world
        self.player.npc_info_state.encode_tick(self.player.cur_x, self.player.cur_z, 0, world, area=instance)
        dispatcher = InteractionDispatcher(self.defs, world)
        dispatcher.bus = self.server.bus
        player = self.player
        self.inv[2] = (27295, 1)
        self.fill_container()
        default = Mock()
        fallback = Mock()
        self.server.bus.subscribe("npc_u", npc.type_id, default)
        self.server.bus.subscribe("npc_t", 149 << 16, fallback)

        def use(slot=2, obj=27295):
            packet, payload = client_encoders.opnpct(149 << 16, slot, obj, npc.index)
            self.assertTrue(dispatcher.handle(player, packet[0], payload))

        def process():
            process_interaction(player, loader, self.server.bus, self.server.tick)

        use(0)
        self.assertIsNone(player.interaction)
        delay(player, 1)
        use()
        self.assertIsNone(player.interaction)
        process_queues(player)
        use()
        self.assertIs(player.interaction.pathing_target, npc)
        self.assertEqual(palm.water, 0)
        self.inv[0], self.inv[2] = self.inv[2], None
        process()
        self.assertIsNone(player.interaction)
        self.assertEqual(container.water(player, 0), 100)
        use(0)
        world.change_type(npc, 11701)
        player.npc_info_state.encode_tick(player.cur_x, player.cur_z, 0, world, area=instance)
        process()
        self.assertIsNone(player.interaction)
        self.assertEqual(palm.water, 0)
        world.change_type(npc, 11700)
        player.npc_info_state.encode_tick(player.cur_x, player.cur_z, 0, world, area=instance)
        use(0)
        container.set_water(player, 0, 54)
        player.cur_x, player.cur_z = npc.cur_x - 1, npc.cur_z
        process()
        self.assertEqual(palm.water, 54)
        self.assertEqual(container.water(player, 0), 0)
        default.assert_not_called()
        fallback.assert_not_called()
        self.inv[1] = (385, 1)
        world.change_type(npc, 11700)
        player.npc_info_state.encode_tick(player.cur_x, player.cur_z, 0, world, area=instance)
        use(1, 385)
        process()
        default.assert_called_once()
        world.change_type(npc, 11701)
        player.npc_info_state.encode_tick(player.cur_x, player.cur_z, 0, world, area=instance)
        use(1, 385)
        fallback.assert_called_once()
        self.assertIsNone(player.interaction)
        container.set_water(player, 0, 25)
        use(0)
        self.assertIsNotNone(player.interaction)
        world.delete(npc)
        process()
        self.assertIsNone(player.interaction)
        self.assertEqual(container.water(player, 0), 25)
        self.assertEqual(palm.water, 54)

    def test_crondis_water_follows_the_item_and_held_slot(self):
        self.raid_dialogs()
        instance, state = self.enter_crondis()
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(self.player, self.raid_loader)
        palm = state["palm"]
        self.inv[0] = (27295, 1)
        self.fill_container()
        filled = self.inv[0]
        self.inv[0] = None

        def pour():
            self.server.bus.publish("npc_op1", palm.npc.type_id, session=self.player, npc=palm.npc, info={})

        pour()
        self.assertEqual(palm.water, 0)
        self.inv[0] = (27295, 1)
        pour()
        self.assertEqual(palm.water, 0)
        self.inv[2] = filled
        with patch("content.bosses.toa.crondis_container.mes") as message:
            self.click((2, 27295))
            self.assertIn("100/100", message.call_args.args[1])
            self.server.bus.publish("held_op2", 27295, session=self.player, slot=0)
        self.inv[0] = None
        pour()
        self.assertEqual(palm.water, 100)
        self.fill_container()
        self.send_inputs(self.player, client_encoders.if_buttonx(149 << 16, 3, 2, 27295))
        self.raid_reply(1)
        pour()
        self.assertEqual(palm.water, 100)
        self.fill_container()
        pour()
        self.assertEqual(palm.water, 175)
        self.assertIsNone(self.inv[2])

    def test_crondis_wipe_preserves_identical_replacement_orb_and_its_timer(self):
        instance, state = self.enter_crondis()
        self.pass_crondis_barrier(instance)
        self.advance_death(1)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(8)
        world = instance.loc_world
        first, second = state["acid"].trails[-2:]
        world.place_loc(first.x, first.z, 0, 45403, 10, 0, duration=20)
        self.advance_death(1)
        self.assertFalse(state["acid"].trails)
        self.assertEqual(world.live_loc_is(second.x, second.z, 0, 45403), (None, None))
        self.assertEqual(world.live_loc_is(first.x, first.z, 0, 45403), (10, 0))
        self.assertEqual(world.remaining_ticks(first.x, first.z, 0, 10), 20)
        world.process_reverts(20, ())
        self.assertEqual(world.live_loc_is(first.x, first.z, 0, 45403), (None, None))

    def test_crondis_acid_shares_spear_cooldown_and_history(self):
        from net.effect_codecs import map_anim

        instance, state = self.enter_crondis()
        self.pass_crondis_barrier(instance)
        player = self.player
        for _ in range(2):
            process_movement(player, self.raid_loader)
        x, z = (3941, 5303)
        player.cur_x, player.cur_z = x, z - 1
        player.build_center_x, player.build_center_z = x, z
        world = instance.loc_world
        self.enterContext(patch("content.bosses.toa.crondis_acid.sample",
                                side_effect=lambda columns, n: list(columns)[:n]))
        self.enterContext(patch("content.bosses.toa.crondis_acid.randint", return_value=2))

        def step():
            world.begin_cycle(self.server.tick + 1)
            self.advance_death(1)
            world.process_reverts(self.server.tick, (player,))

        hp = player.hp
        step()
        self.assertEqual(len(state["acid"].trails), 8)
        self.assertEqual(world.live_loc_is(x, z, 0, 45403), (10, 0))
        step()
        player.packet_writer.reset_mock()
        step()
        bx = 48 + (x & 7)
        bz = 48 + (z & 7)
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertIn(map_anim(2129, bx, bz - 1, 0, 10), packets)
        self.assertIn(map_anim(2129, bx, bz - 10, 0, 100), packets)
        self.assertEqual(player.hp, hp)
        with patch("random.randint", return_value=4):
            step()
            self.assertEqual(world.live_loc_is(x, z, 0, 45403), (None, None))
            self.assertEqual(player.hp, hp - 4)
            state["spears"]._damage([(x, z - 1)])
            step()
            self.assertEqual(player.hp, hp - 4)
            player.cur_z = z - 7
            step()
            self.assertEqual(player.hp, hp - 8)
            self.assertEqual(state["hazards"].recent_hits(player, self.server.tick), 2)
            instance.toa_raid.get_player("tester").is_ghost = True
            for _ in range(6):
                step()
            self.assertEqual(player.hp, hp - 8)

    def test_crondis_acid_south_reaches_only_forward_tiles_in_order(self):
        from content.bosses.toa.crondis_acid import Trail

        trail = Trail(42, 100, 1, 10, Mock())
        self.player.cur_x = 42
        for distance, first in ((1, 11), (3, 11), (4, 12), (7, 13), (10, 14)):
            with self.subTest(distance=distance):
                self.player.cur_z = 100 + distance
                self.assertFalse(trail.reaches(self.player, first - 1))
                self.assertTrue(trail.reaches(self.player, first))
                self.assertTrue(trail.reaches(self.player, first + 1))
                self.assertFalse(trail.reaches(self.player, first + 2))
        for distance in (-1, 0, 11):
            self.player.cur_z = 100 + distance
            self.assertFalse(any(trail.reaches(self.player, tick) for tick in range(10, 17)))

    def test_map_spotanim_routes_deck_tiles_through_the_boat_world(self):
        from api.player_output.map_effects import spotanim_map
        from net.zone_codecs import map_anim, partial_header

        deck = SimpleNamespace(region=SimpleNamespace(base_x=3200, base_z=3200))
        self.player.cur_level = 1
        with patch("api.sailing.boat_manager.boat_at", return_value=deck), patch(
                "api.player_output.map_effects._send_deck_effect") as broadcast:
            spotanim_map(self.player, 131, 3203, 3204, height=6, delay=10)
        broadcast.assert_called_once()
        player, target, level, packets = broadcast.call_args.args
        self.assertIs(player, self.player)
        self.assertIs(target, deck)
        self.assertEqual(level, 1)
        self.assertEqual([packet[:2] for packet in packets], [
            partial_header(3200, 3200, 3203, 3204, 1), map_anim(3203, 3204, 131, 6, 10),
        ])

    def test_map_spotanim_uses_each_observers_build_area_and_plane(self):
        from api.player_output.map_effects import spotanim_map_for
        from net.effect_codecs import map_anim

        players = [self.player] + [self.new_player(str(i), i) for i in range(2, 5)]
        for player, center in zip(players, (3200, 3208, 3200, 3400)):
            player.build_center_x, player.build_center_z = center, 3200
            player.cur_level = 0
            player.packet_writer.reset_mock()
        players[2].cur_level = 1
        spotanim_map_for(players, 2129, 3200, 3203, 0, height=3, delay=10)
        for player, x in zip(players, (48, 40)):
            player.packet_writer.send_raw.assert_called_once()
            self.assertEqual(player.packet_writer.send_raw.call_args.args, map_anim(2129, x, 51, 3, 10))
        for player in players[2:]:
            player.packet_writer.send_raw.assert_not_called()

    def test_crondis_overlapping_spears_spill_and_drain_once_per_cooldown(self):
        from api.stats.stats import STAT_AGILITY, STAT_DEFENCE

        instance, _, _ = self.start_spears()
        self.inv[0] = (27295, 1)
        self.fill_container()
        raid = instance.toa_raid
        spears = raid.game_state["crondis"]["spears"]
        tiles = [(self.player.cur_x, self.player.cur_z)]
        self.player.stats[STAT_DEFENCE][0] = 20
        self.player.stats[STAT_AGILITY][0] = 20
        hp = self.player.hp
        with patch("random.randint", return_value=5), patch("random.randrange", return_value=1):
            self.advance_death(4)
            spears._damage(tiles)
            self.advance_death(2)
            spears._damage(tiles)
        self.assertEqual(self.player.hp, hp - 5)
        self.assertEqual(self.player.stats[STAT_DEFENCE][0], 14)
        self.assertEqual(self.player.stats[STAT_AGILITY][0], 17)
        with patch("content.bosses.toa.crondis_container.mes") as message:
            self.server.bus.publish("held_op1", 27295, session=self.player, slot=0)
            self.assertIn("50/100", message.call_args.args[1])
            self.advance_death(1)
            with patch("random.randint", return_value=5), patch("random.randrange", return_value=0):
                spears._damage(tiles)
            self.server.bus.publish("held_op1", 27295, session=self.player, slot=0)
            self.assertIn("42/100", message.call_args.args[1])
        self.assertEqual(self.player.hp, hp - 10)

    def test_crondis_logout_clears_filled_item_and_hazard_before_save(self):
        instance, _, _ = self.start_spears()
        state = instance.toa_raid.game_state["crondis"]
        self.inv[0] = (27295, 1)
        self.fill_container()
        self.advance_death(4)
        self.assertIn(self.player.combat.identity, state["hazards"].ready_at)
        self.assertEqual(state["hazards"].recent_hits(self.player, self.server.tick), 1)
        saved = []

        def snapshot(player):
            self.assertFalse(state["hazards"].history)
            saved.append((self.inv[0], dict(state["hazards"].ready_at)))

        logout = PlayerLogoutProcess(self.server._players, Mock(), Mock(save=snapshot), self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.assertEqual(saved, [(None, {})])

    def test_crondis_waits_for_barrier_and_restarts_after_wipe(self):
        self.enterContext(patch("content.bosses.toa.crondis_crocodiles.randint", return_value=46))
        self.raid_dialogs()
        instance, state = self.enter_crondis()
        room = instance.toa_raid.room_states["crondis"]
        self.advance_death(35)
        self.assertFalse(state["crocs"].actors)
        self.assertIsNotNone(state["palm"].npc)
        self.pass_crondis_barrier(instance, 1)
        self.raid_reply(2)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.pass_crondis_barrier(instance, 1)
        self.raid_reply(1)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        for x in (3950, 3949):
            process_movement(self.player, self.raid_loader)
            self.assertEqual((self.player.cur_x, self.player.cur_z), (x, 5280))
        self.advance_death(45)
        self.assertFalse(state["crocs"].actors)
        self.advance_death(1)
        self.assertEqual(len(state["crocs"].actors), 1)
        croc = self.manager.npcs.find(instance.id, next(iter(state["crocs"].actors)))
        self.assertIs(croc.private_area, instance)
        first_spawn = croc.cur_x, croc.cur_z
        self.inv[0] = (27295, 1)
        self.fill_container()
        palm = state["palm"].npc
        self.server.bus.publish("npc_op1", palm.type_id, session=self.player, npc=palm, info={})
        self.assertGreater(state["palm"].water, 0)
        self.fill_container()
        world = instance.loc_world
        tile = (3926, 5250)
        self.assertEqual(world.remaining_ticks(*tile, 0, 10), 128)
        croc.dead = True
        croc.hp = 0
        self.advance_death(1)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.assertIsNone(self.manager.npcs.instance_id(croc))
        self.assertEqual(state["palm"].water, 0)
        self.assertFalse(state["hazards"].ready_at)
        self.assertFalse(state["hazards"].history)
        self.assertFalse(state["acid"].trails)
        self.assertIsNone(world.remaining_ticks(*tile, 0, 10))
        self.assertEqual(world.live_loc_is(*tile, 0, 45398), (10, 0))
        self.assertEqual(state["palm"].npc.type_id, 11700)
        self.assertIsNone(palm.headbar)
        self.assertFalse(palm.hitsplats)
        with patch.object(self.toa.travel, "open_crondis_exit") as open_exit:
            self.toa._complete_crondis(instance, state)
            open_exit.assert_not_called()
        self.assertNotIn((27295, 1), self.inv)
        self.advance_death(35)
        self.assertFalse(state["crocs"].actors)
        with patch.object(state["spears"], "tick") as tick:
            self.pass_crondis_barrier(instance)
            self.pass_crondis_barrier(instance)
            self.advance_death(35)
            self.assertFalse(state["crocs"].actors)
            self.advance_death(1)
            self.assertEqual([c.args[0] for c in tick.call_args_list], list(range(36)))
        self.assertEqual(len(state["crocs"].actors), 1)
        retry, = self.manager.npcs.members(instance.id, lives=state["crocs"].actors)
        self.assertEqual((retry.cur_x, retry.cur_z), first_spawn)
        self.assertNotEqual(retry.life_id, croc.life_id)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_crondis_walls_follow_room_side_and_release(self):
        from content.bosses.toa import crondis_crocodiles as crocs

        instance = self.enter_toa(cached=True)
        self.server.map_loader = self.raid_loader
        world = instance.loc_world
        for spawns, walls in crocs.SIDES:
            with self.subTest(side=spawns[0]), patch.object(crocs, "choice", return_value=(spawns, walls)):
                self.move_party(instance, "crondis")
                waves = instance.toa_raid.game_state["crondis"]["crocs"]
                self.assertEqual(waves.spawns, spawns)
                tiles = list(walls)
                for x, z, angle in tiles:
                    self.assertEqual(world.loc_angles[x, z, 0, 45432], (10, angle))
                    self.assertEqual(world.live_loc_is(x, z, 0, 45432), (None, None))
                    self.assertEqual(world.live_loc_is(x, z, 0, 45434), (10, angle))
                self.move_party(instance, "nexus")
                for x, z, _ in tiles:
                    self.assertIsNone(world.live_loc_is(x, z, 0, 45434)[0])

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_crondis_crocodile_crawls_to_water_and_bites_only_at_an_edge(self):
        self.raid_dialogs()
        from content.bosses.toa import crondis_crocodiles as crocs

        instance = self.enter_toa(cached=True)
        self.server.map_loader = self.raid_loader
        world = self.server.npc_world
        world.collision = self.server.map_loader.collision
        world.entity_defs = entity_definitions()
        self.enterContext(patch.object(crocs, "randint", side_effect=lambda low, high: high))
        with patch.object(crocs, "choice", return_value=crocs.SIDES[0]):
            self.raid_door(46161, 2)
        state = instance.toa_raid.game_state["crondis"]
        self.enterContext(patch.object(state["spears"], "tick"))
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(self.player, self.raid_loader)
        self.advance_death(50)
        palm = state["palm"].npc
        croc, = self.manager.npcs.members(instance.id, lives=state["crocs"].actors)
        self.assertEqual((croc.size, palm.size), (2, 5))
        for sx in (3929, 3943):
            for sz, angle in ((5255, 0), (5304, 2)):
                tile = (sx, sz)
                self.assertEqual(instance.loc_world.live_loc_is(*tile, 0, 45414), (10, angle))

        def advance():
            self.advance_death(1)
            world.process_world_main(self.server.tick)
            world.process_tick()
            return croc.cur_x, croc.cur_z

        start = croc.cur_x, croc.cur_z
        self.advance_death(3)
        self.assertEqual(advance(), start)
        self.inv[0] = (27295, 1)
        self.fill_container()
        self.server.bus.publish("npc_op1", palm.type_id, session=self.player, npc=palm, info={})
        self.assertEqual(state["palm"].water, 100)
        croc.frozen_until = self.server.tick + 2
        self.assertEqual(advance(), start)
        from engine.routefinder.collision_map import CollisionFlagMap
        loaded = instance.loc_world.collision
        instance.loc_world.collision = CollisionFlagMap()
        try:
            self.assertEqual(advance(), start)
        finally:
            instance.loc_world.collision = loaded
        first = advance()
        self.assertNotEqual(first, start)
        self.assertEqual(advance(), first)
        for _ in range(24):
            advance()
            if state["palm"].water < 100:
                break
        self.assertEqual(state["palm"].water, 95)
        self.assertEqual(croc.anim_id, 9804)
        self.assertEqual(palm.hitsplats[-1], (15, 5, 0))
        self.advance_death(6)
        self.assertEqual(state["palm"].water, 95)
        self.advance_death(1)
        self.assertEqual(state["palm"].water, 90)
        croc.cur_x, croc.cur_z = palm.cur_x - 2, palm.cur_z - 2
        self.advance_death(7)
        self.assertEqual(state["palm"].water, 90)
        self.assertIsNotNone(croc.route_destination)
        croc.cur_z += 1
        self.player.cur_x, self.player.cur_z = croc.cur_x - 1, croc.cur_z
        self.fill_container()
        self.advance_death(1)
        self.assertEqual(state["palm"].water, 90)
        self.assertIsNone(croc.route_destination)
        self.server.bus.publish("held_op2", 27295, session=self.player, slot=0)
        self.raid_reply(1)
        state["palm"].drain(88)
        self.advance_death(1)
        self.assertEqual(state["palm"].water, 0)
        self.assertEqual(palm.type_id, 11700)
        self.assertEqual(palm.hitsplats[-1], (15, 2, 0))

    def test_crondis_party_waves_wake_cap_and_partial_allocation(self):
        from content.bosses.toa import crondis_crocodiles as crocs

        self.enterContext(patch.object(crocs, "randint", return_value=50))
        with patch.object(crocs, "choice", return_value=crocs.SIDES[1]):
            instance, state = self.enter_crondis()
        for name in ("two", "three", "four", "five"):
            instance.toa_raid.original_players.append(name)
            instance.toa_raid.get_player(name)
        self.pass_crondis_barrier(instance)
        npcs = self.manager.npcs
        waves = state["crocs"]
        with patch("engine.game.npc_world.MAX_NPC_INDEX", 2):
            self.advance_death(50)
        self.assertFalse(waves.actors)
        self.assertEqual(len(npcs.members(instance.id)), 1)
        self.advance_death(49)
        self.assertFalse(waves.actors)
        self.advance_death(1)
        group = npcs.members(instance.id, lives=waves.actors)
        self.assertEqual([(n.cur_x, n.cur_z) for n in group],
                         [(3925, 5274), (3946, 5285), (3925, 5285)])
        self.assertEqual(state["palm"].goal, 675)
        state["palm"].absorb(state["palm"].npc, 100)
        self.advance_death(3)
        self.assertTrue(all(n.route_destination is None for n in group))
        self.advance_death(1)
        self.assertTrue(all(n.route_destination is not None for n in group))
        self.advance_death(96)
        self.assertEqual(len(waves.actors), 9)
        self.advance_death(50)
        self.assertEqual(len(waves.actors), 9)
        for npc in group:
            self.server.bus.publish_unbound("npc_death", npc=npc)
        self.assertEqual(len(waves.actors), 6)
        self.advance_death(50)
        self.assertEqual(len(waves.actors), 9)
    def test_crondis_bites_have_independent_cooldowns_and_stop_when_dry(self):
        from content.bosses.toa import crondis_crocodiles as crocs

        self.enterContext(patch.object(crocs, "randint", side_effect=lambda low, high: low))
        instance, state = self.enter_crondis()
        for name in ("two", "three"):
            instance.toa_raid.original_players.append(name)
            instance.toa_raid.get_player(name)
        self.pass_crondis_barrier(instance)
        self.advance_death(46)
        palm = state["palm"]
        palm.absorb(palm.npc, 5)
        first, second = self.manager.npcs.members(instance.id, lives=state["crocs"].actors)
        first.cur_x, first.cur_z = palm.npc.cur_x - 1, palm.npc.cur_z
        self.advance_death(4)
        self.assertEqual(palm.water, 3)
        second.cur_x, second.cur_z = palm.npc.cur_x + 1, palm.npc.cur_z
        self.advance_death(1)
        self.assertEqual(palm.water, 1)
        self.advance_death(6)
        self.assertEqual(palm.water, 0)
        self.advance_death(1)
        self.assertEqual(palm.npc.hitsplats, [(11, 5, 0), (15, 2, 0), (15, 2, 0), (15, 1, 0)])

    def test_crondis_repeatable_pickup_checks_room_source_and_inventory(self):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        self.server.map_loader = Mock()
        self.enterContext(patch.object(current_world(), "ground_objs", self.server.ground_objs))
        self.raid_door(46161, 2)
        self.raid_door(46161, 2, member)
        self.advance_death(2)
        state = instance.toa_raid.game_state["crondis"]
        source, other = state["containers"]
        ground = self.server.ground_objs

        def take(player, obj):
            self.assertTrue(self.server.bus.publish(
                "obj_op3", 27295, session=player, info={"ground_obj": obj}))

        self.inv[:] = [(385, 1)] * len(self.inv)
        take(self.player, source)
        self.assertNotIn((27295, 1), self.inv)
        self.inv[0] = self.inv[1] = None
        self.player.cur_x = self.player.prev_x = source.x - 1
        self.player.cur_z = self.player.prev_z = source.z
        dispatcher = InteractionDispatcher(self.defs, self.server.npc_world, ground_objs=ground)
        dispatcher.bus = self.server.bus
        packet, payload = client_encoders.opobj(3, 27295, source.x, source.z)
        self.assertTrue(dispatcher.handle(self.player, packet[0], payload))
        with patch.object(ground, "delete") as deleted:
            process_interaction(self.player, self.raid_loader,
                                self.server.bus, self.server.tick)
            deleted.assert_not_called()
        self.assertEqual(self.inv[0], (27295, 1))
        take(self.player, other)
        self.assertIsNone(self.inv[1])
        take(member, source)
        self.assertIn((27295, 1), member.invs[INV_INVENTORY])
        self.assertTrue(ground.is_visible(source, self.player.cur_level, self.player.username, area=instance))
        self.inv[0] = None
        self.assertTrue(ground.delete(source))
        take(self.player, source)
        self.assertIsNone(self.inv[0])
        replacement = ground.add(27295, 1, *source.coord_key)
        take(self.player, replacement)
        self.assertIsNone(self.inv[0])
        self.move_party(instance, "nexus")
        take(self.player, other)
        self.assertNotIn((27295, 1), self.inv)

    def test_crondis_empty_confirmation_tracks_the_original_item(self):
        from content.bosses.toa import crondis_container as container

        self.raid_dialogs()
        self.enter_crondis()
        self.inv[0] = (27295, 1)

        def empty():
            self.server.bus.publish("held_op2", 27295, session=self.player, slot=0)

        self.fill_container()
        empty()
        self.raid_reply(2)
        self.assertEqual(container.water(self.player, 0), 100)
        empty()
        container.set_water(self.player, 0, 45)
        self.raid_reply(1)
        self.assertEqual(container.water(self.player, 0), 45)
        empty()
        self.inv[1], self.inv[0] = self.inv[0], None
        self.raid_reply(1)
        self.assertEqual(container.water(self.player, 1), 0)

    def test_crondis_floor_containers_release_on_room_change_or_teardown(self):
        instance, state = self.enter_crondis()
        self.advance_death(2)
        ground = self.server.ground_objs
        tile = (3938, 5287)
        self.assertIsNotNone(ground.find(27295, *tile, area=instance))
        self.move_party(instance, "nexus")
        self.assertIsNone(ground.find(27295, *tile, area=instance))
        self.raid_door(46161, 2)
        self.advance_death(2)
        tile = (3938, 5287)
        self.assertIsNotNone(ground.find(27295, *tile, area=instance))
        self.server._players.clear()
        self.manager.destroy(instance)
        self.assertIsNone(ground.find(27295, *tile, area=instance))

    def test_palm_refresh_and_form_sounds_follow_water_without_changing_health(self):
        instance, state = self.enter_crondis()
        palm = state["palm"]
        npc = palm.npc
        original = npc.life_id, npc.hp, npc.max_hp
        self.pass_crondis_barrier(instance)
        self.advance_death(1)
        self.assertIsNone(npc.headbar)
        self.advance_death(1)
        self.assertEqual(npc.headbar, (11, 0))
        npc.clear_tick_state()
        with patch("content.bosses.toa.crondis_palm._synth_sound") as sound:
            palm.absorb(npc, 100)
            sound.assert_called_once_with(self.player, 6516)
            self.assertEqual(npc.headbar, (11, 69))
            npc.clear_tick_state()
            self.advance_death(1)
            self.assertIsNone(npc.headbar)
            self.advance_death(1)
            self.assertEqual(npc.headbar, (11, 69))
            palm.drain(1)
            self.assertEqual(sound.call_count, 1)
            palm.drain(98)
            sound.assert_called_with(self.player, 6529)
            self.assertEqual(sound.call_count, 2)
            self.assertEqual(npc.headbar, (11, 1))
            self.assertEqual((npc.life_id, npc.hp, npc.max_hp), original)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_crondis_completion_opens_only_the_exit_once_and_releases_it(self):
        from engine.game.step_validator import can_travel
        instance = self.enter_toa(cached=True)
        loader = self.server.map_loader = self.raid_loader
        world = instance.loc_world
        self.raid_door(46161, 2)
        raid = instance.toa_raid
        state = raid.game_state["crondis"]
        tiles = [(3922, z) for z in range(5279, 5282)]
        entrance = (3950, 5280)
        self.pass_crondis_barrier(instance)
        self.inv[0] = (27295, 1)
        for x, z in tiles:
            self.assertEqual(world.live_loc_is(x, z, 0, 45135), (10, 3))
            self.assertFalse(can_travel(world.collision, 0, x + 1, z, -1, 0))
        self.raid_door(45397, 2)
        self.assertEqual(raid.current_room, "crondis")
        for _ in range(2):
            self.fill_container()
            palm = state["palm"].npc
            self.server.bus.publish("npc_op1", palm.type_id, session=self.player, npc=palm, info={})
        self.assertEqual(len(raid.challenge_results), 1)
        for x, z in tiles:
            self.assertEqual(world.live_loc_is(x, z, 0, 29733), (10, 3))
            self.assertEqual(world.live_loc_is(x, z, 0, 27122), (0, 2))
            self.assertTrue(can_travel(world.collision, 0, x + 1, z, -1, 0))
        self.assertEqual(world.live_loc_is(*entrance, 0, 45135)[0], 10)
        with patch.object(self.manager, "_message_occupants") as message:
            self.toa._complete_crondis(instance, state)
            message.assert_not_called()
        self.raid_door(45397, 2)
        self.assertEqual(raid.current_room, "zebak")
        for tile in tiles:
            self.assertIsNone(world.live_loc_is(*tile, 0, 29733)[0])

    def test_crondis_palm_completes_only_during_challenge(self):
        instance = self.enter_toa()
        self.server.map_loader = Mock()
        self.move_party(instance, "crondis")
        raid = instance.toa_raid
        room = raid.room_states["crondis"]
        state = raid.game_state["crondis"]
        self.inv[0] = (27295, 1)

        def water():
            self.fill_container()
            palm = state["palm"].npc
            self.server.bus.publish("npc_op1", palm.type_id, session=self.player, npc=palm, info={})

        water()
        self.assertEqual(state["palm"].water, 0)
        self.pass_crondis_barrier(instance)
        self.advance_death(50)
        self.assertTrue(state["crocs"].actors)
        self.assertEqual(len(state["containers"]), 2)
        for _ in range(2):
            water()
        npc = state["palm"].npc
        self.assertEqual(npc.hitsplats[-1], (11, 100, 0))
        self.assertEqual(npc.headbar, (11, 120))
        npc.clear_tick_state()
        self.advance_death(2)
        self.assertIsNone(npc.headbar)
        self.assertFalse(state["containers"])
        self.assertFalse(state["acid"].trails)
        tile = (3926, 5250)
        self.assertIsNone(instance.loc_world.remaining_ticks(*tile, 0, 10))
        self.assertEqual(instance.loc_world.live_loc_is(*tile, 0, 45398), (10, 0))
        self.assertFalse(state["crocs"].actors)
        self.assertNotIn((27295, 1), self.inv)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.COMPLETED)
        self.assertFalse(raid.paths_cleared)
        self.raid_door(45397, 2)
        self.assertEqual(raid.current_room, "zebak")

    def test_failed_puzzle_transfer_keeps_the_completed_room_and_retries_once(self):
        instance, room, member = self.start_het()
        room.stage = toa_scaling.EncounterStage.COMPLETED
        seal = instance.toa_raid.game_state["het"]["seal"].npc
        positions = [(p.cur_x, p.cur_z) for p in (self.player, member)]
        with patch.object(self.manager, "_telejump", side_effect=OSError("move")), self.assertLogs(level="ERROR"):
            self.raid_door(45131, 2)
        self.assertIs(instance.toa_raid.room, room)
        self.assertEqual(positions, [(p.cur_x, p.cur_z) for p in (self.player, member)])
        self.assertTrue(self.manager.npcs.is_live(instance, seal))
        self.raid_door(45131, 2)
        self.assertIsNone(self.manager.npcs.instance_id(seal))
        self.assertEqual(instance.toa_raid.current_room, "akkha")
        self.assertIs(instance.toa_raid.member_room(member), room)

    def test_both_zebak_squares_are_available_without_copying_the_palm(self):
        instance = self.enter_toa()
        self.raid_door(46161, 2)
        raid = instance.toa_raid
        raid.room.stage = toa_scaling.EncounterStage.COMPLETED
        palm = raid.game_state["crondis"]["palm"].npc
        with patch("api.instances.instance_region.InstanceRegionManager.allocate", side_effect=AssertionError):
            self.raid_door(45397, 2)
        self.assertEqual(raid.current_room, "zebak")
        self.assertIsNone(self.manager.npcs.instance_id(palm))
        for x in (3903, 3904):
            self.assertTrue(instance.spec.boundary(x, 5408, 0))

    def test_nexus_pending_door_cannot_open_after_destroy(self):
        instance = self.enter_toa()
        self.move_party(instance, "het")
        instance.toa_raid.paths_cleared.update(toa_scaling.PATH_TO_BOSS)
        self.move_party(instance, "nexus")
        world = instance.loc_world
        self.manager.destroy(instance)
        world.loc_angles[3548, 5134, 0, 46167] = (10, 2)
        self.server.tick += 3
        self.manager.process_tick(self.server.tick)
        self.assertEqual(world.live_loc_is(3548, 5134, 0, 46167), (10, 2))

    def test_nexus_failed_transfer_keeps_timer_stopped(self):
        instance = self.enter_toa()
        with patch.object(self.manager, "_telejump", side_effect=OSError("move")), self.assertLogs(level="ERROR"):
            self.raid_door(46164, 2)
        self.assertEqual(instance.toa_raid.current_room, "nexus")
        self.assertEqual(instance.toa_raid.start_tick, 0)
        self.player.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
            "The Tombs of Amascut are unavailable at the moment. Please try again shortly."),
            context="INSTANCE_MES")
        self.raid_door(46164, 2)
        self.assertEqual(instance.toa_raid.start_tick, self.server.tick)
        self.manager.destroy(instance)
        self.assertFalse(self.toa._go_to_room(instance, "akkha", self.player))

    def test_nexus_selection_checks_leader_room_and_path_before_moving_party(self):
        self.raid_dialogs()
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        raid = instance.toa_raid
        raid.original_players.reverse()
        self.raid_door(46164, 2, member)
        self.assertEqual(raid.current_room, "nexus")
        raid.paths_cleared.add(toa_scaling.ROOM_TO_PATH["scabaras"])
        self.raid_door(46155, 2)
        self.raid_door(46164)
        self.assertEqual(raid.current_room, "nexus")
        self.raid_reply(2)
        self.assertEqual(raid.start_tick, 0)
        self.raid_door(46165)
        self.raid_reply(1)
        self.assertEqual(raid.current_room, "het")
        self.assertEqual(raid.start_tick, self.server.tick)
        room_before = instance.toa_raid.room
        self.raid_door(46158, 2)
        self.assertIs(instance.toa_raid.room, room_before)
        self.assertEqual(raid.current_room, "het")

    def test_nexus_promotes_remaining_member_and_requires_all_paths_for_wardens(self):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        raid = instance.toa_raid
        self.manager.handle_logout(self.player)
        self.raid_door(46168, 2, member)
        self.assertEqual(raid.current_room, "nexus")
        raid.paths_cleared.update(toa_scaling.PATH_TO_BOSS)
        self.move_party(instance, "het")
        self.move_party(instance, "nexus")
        tile = (3548, 5134)
        self.server.loc_world.loc_angles[*tile, 0, 46167] = (10, 2)
        self.raid_door(46168, 2, member)
        self.assertEqual(raid.current_room, "nexus")
        self.server.tick += 3
        self.manager.process_tick(self.server.tick)
        self.raid_door(46168, 2, member)
        self.assertEqual(raid.current_room, "wardens1")

    def test_crystal_cannot_start_a_different_room(self):
        self.raid_dialogs()
        instance, _, _ = self.start_het()
        for loc in (45506, 45137, 45138, 45579):
            with self.subTest(loc=loc):
                self.raid_door(loc)
                self.assertIsNone(getattr(self.player, "pending_chat", None))
                self.assertNotIn("zebak", instance.toa_raid.room_states)
                self.assertNotIn("akkha", instance.toa_raid.room_states)
                self.assertNotIn("wardens1", instance.toa_raid.room_states)

    def test_crystal_quick_start_invalidates_pending_start_and_allows_join(self):
        self.raid_dialogs()
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member)
        self.move_party(instance, "akkha")
        room = instance.toa_raid.room_states["akkha"]
        self.raid_door(45866)
        self.assertIsNotNone(self.player.pending_chat)
        self.raid_door(45866, 2, member)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        self.assertEqual(member.cur_level, 1)
        started = self.server.tick
        self.server.tick += 1
        self.raid_reply(1)
        self.assertEqual(self.player.cur_level, 1)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3696, 5407))
        self.raid_door(45866)
        self.assertEqual(self.player.cur_level, 1)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3689, 5408))
        self.assertEqual(room.challenge_start_tick, started)
        self.assertEqual(room.team_size, 2)
        self.assertEqual(room.name, "Akkha")

    def test_crystal_confirmation_and_wardens_arrival(self):
        self.raid_dialogs()
        instance = self.enter_toa()
        raid = instance.toa_raid
        for key, loc in (("kephri", 45505), ("baba", 45754)):
            with self.subTest(room=key):
                self.move_party(instance, key)
                room = raid.room_states[key]
                self.raid_door(loc)
                self.raid_reply(2)
                self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
                self.raid_door(loc)
                self.raid_reply(1)
                self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
                self.assertEqual((self.player.cur_x, self.player.cur_z),
                                 toa_scaling.CHALLENGE_SPAWNS[key][:2])
        self.move_party(instance, "wardens1")
        self.raid_door(45579)
        self.assertEqual(self.player.cur_level, 1)
        self.assertEqual(raid.room_states["wardens1"].stage, toa_scaling.EncounterStage.NOT_STARTED)

    def test_wardens_ghost_removal_cannot_delete_a_respawn(self):
        from content.bosses.toa import wardens

        instance = self.enter_toa()
        self.move_party(instance, "wardens1")
        ghost = self.manager.npcs.members(instance.id)[0]
        world = self.server.npc_world
        wardens.activate(self.manager, instance, world)
        world.despawn(ghost, 1)
        world.process_world_main(world.tick + 1)
        world.process_tick()
        self.advance_death(2)
        self.assertTrue(self.manager.npcs.is_live(instance, ghost))

    def test_wardens_begin_requires_live_room_and_resets_after_wipe(self):
        instance = self.enter_toa()
        self.move_party(instance, "wardens1")
        raid = instance.toa_raid
        room = raid.room_states["wardens1"]
        actors = self.manager.npcs.members(instance.id)
        self.assertEqual([actor.type_id for actor in actors], [11690, 11750, 11746, 11747])
        self.assertEqual([(n.cur_x, n.cur_z, n.level) for n in actors],
                         [(3808, 5158, 1), (3807, 5153, 1), (3792, 5152, 1), (3820, 5152, 1)])
        ghost = actors[0]

        def begin(npc):
            self.server.bus.publish("npc_op3", 11690, session=self.player, npc=npc)

        begin(ghost)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.raid_door(45579)
        state = raid.get_player("tester")
        state.is_ghost = True
        begin(ghost)
        state.is_ghost = False
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        dispatcher = InteractionDispatcher(entity_definitions(), self.server.npc_world)
        dispatcher.bus = self.server.bus
        self.player.cur_x, self.player.cur_z = ghost.cur_x, ghost.cur_z + 1
        self.player.npc_info_state.encode_tick(ghost.cur_x, ghost.cur_z, 1, self.server.npc_world, area=instance)
        for op in (1, 3):
            packet, payload = client_encoders.opnpc(op, ghost.index)
            dispatcher.handle(self.player, packet[0], payload)
            process_interaction(self.player, self.raid_loader, self.server.bus, self.server.tick)
            if op == 1:
                self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
                self.player.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
                    "Osmumten is ready. Select 'Begin' to start the challenge."), context="INSTANCE_MES")
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        self.assertEqual([actor.type_id for actor in actors], [11690, 11751, 11748, 11749])
        self.assertEqual(ghost.anim_id, 5546)
        self.advance_death(1)
        begin(ghost)
        self.assertEqual(room.challenge_start_tick, 100)
        self.assertEqual(self.manager.npcs.instance_id(ghost), instance.id)
        self.advance_death(1)
        self.assertIsNone(self.manager.npcs.instance_id(ghost))
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        retry = self.manager.npcs.members(instance.id)
        self.assertEqual([actor.type_id for actor in retry], [11690, 11750, 11746, 11747])
        self.raid_door(45579)
        begin(ghost)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        begin(retry[0])
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        self.assertFalse(raid.challenge_results)
        self.manager.handle_logout(self.player)
        self.advance_death(2)
        self.assertFalse(self.manager.npcs.members(instance.id))

    def test_wardens_group_retries_partial_allocation_and_rejects_missing_actor(self):
        instance = self.enter_toa()
        with patch("engine.game.npc_world.MAX_NPC_INDEX", 3):
            self.move_party(instance, "wardens1")
            self.assertFalse(self.manager.npcs.members(instance.id))
        self.advance_death(2)
        actors = self.manager.npcs.members(instance.id)
        self.assertEqual(len(actors), 4)
        self.raid_door(45579)
        self.manager.npcs.remove(instance, actors[-1])
        self.server.bus.publish("npc_op3", 11690, session=self.player, npc=actors[0])
        self.assertEqual(instance.toa_raid.room_states["wardens1"].stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.assertEqual(actors[1].type_id, 11750)
        with patch("engine.game.npc_world.MAX_NPC_INDEX", 2):
            self.move_party(instance, "wardens1")
        self.move_party(instance, "nexus")
        self.advance_death(3)
        self.assertFalse(self.manager.npcs.members(instance.id))

    def test_puzzle_barrier_quick_pass_starts_once_and_prevents_retreat(self):
        instance = self.enter_toa()
        player = self.player
        player.running = True
        for key, bx, bz, step in (("het", 3691, 5280, -1), ("apmeken", 3796, 5280, 1),
                                  ("scabaras", 3532, 5274, 1)):
            with self.subTest(room=key):
                self.move_party(instance, key)
                room = instance.toa_raid.room_states[key]
                x, z = (bx, bz)
                player.cur_x, player.cur_z = x - step, z
                info = {"id": 45135, "x": x, "z": z}
                self.server.bus.publish("loc_op2", 45135, session=player, info=info)
                self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
                self.assertEqual(player.cur_x, x - step)
                self.assertTrue(is_delayed(player))
                for dest in (x, x + step):
                    process_movement(player, self.raid_loader)
                    self.assertEqual((player.cur_x, player.cur_z), (dest, z))
                    self.assertEqual(player.player_info_state.pending_traversal, 1)
                self.assertFalse(is_delayed(player))
                self.assertTrue(player.running)
                self.server.bus.publish("loc_op1", 45135, session=player, info=info)
                self.assertEqual(player.cur_x, x + step)
                self.assertFalse(player.force_walk_only)
                self.assertEqual(room.name, f"Path of {key.title()}")
                room.stage = toa_scaling.EncounterStage.COMPLETED
                self.server.bus.publish("loc_op1", 45135, session=player, info=info)
                self.assertTrue(is_delayed(player))
                for _ in range(2):
                    process_movement(player, self.raid_loader)
                self.assertEqual(player.cur_x, x - step)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_repeated_barrier_packet_cannot_reverse_a_crossing(self):
        instance = self.enter_toa(cached=True)
        self.raid_door(46164, 2)
        player = self.player
        world = instance.loc_world
        loader = self.raid_loader
        dispatcher = InteractionDispatcher(entity_definitions(), self.server.npc_world)
        dispatcher.bus = self.server.bus
        dispatcher.loc_world = world
        player._collision_ref = world.collision
        x, z = (3691, 5280)
        self.assertEqual(world.live_loc_is(x, z, 0, 45135), (10, 1))
        player.cur_x = player.prev_x = x + 1
        player.cur_z = player.prev_z = z
        packet, payload = client_encoders.oploc(2, 45135, x, z)
        dispatcher.handle(player, packet[0], payload)
        process_interaction(player, loader, self.server.bus, 100)
        self.assertTrue(is_delayed(player))
        process_interaction(player, loader, self.server.bus, 101)
        self.assertEqual(player.cur_x, x)
        dispatcher.handle(player, packet[0], payload)
        process_interaction(player, loader, self.server.bus, 102)
        self.assertEqual(player.cur_x, x - 1)
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player.interaction)
        self.assertEqual(instance.toa_raid.room_states["het"].challenge_start_tick, 100)

    def test_barrier_walk_stops_on_death_or_room_swap(self):
        instance, _ = self.enter_crondis()
        self.pass_crondis_barrier(instance)
        loader = self.raid_loader
        process_movement(self.player, loader)
        self.player.combat.dying_ticks = 1
        process_movement(self.player, loader)
        self.assertFalse(is_delayed(self.player))
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3950, 5280))
        self.player.combat.dying_ticks = -1
        self.pass_crondis_barrier(instance)
        self.assertTrue(is_delayed(self.player))
        self.move_party(instance, "nexus")
        process_movement(self.player, loader)
        self.assertFalse(is_delayed(self.player))
        self.assertIn(self.player.cur_x, range(3550, 3553))
        self.assertEqual(self.player.cur_z, 5161)

    def advance_death(self, ticks):
        combat = self.server.combat_system
        combat.server = self.server
        for _ in range(ticks):
            self.server.tick += 1
            self.manager.process_tick(self.server.tick)
            self.server.bus.publish_unbound("player_tick", session=self.player, tick=self.server.tick)
            CombatSystem.process_tick(combat, self.player, self.server.tick)

    def test_zebak_requires_both_slots_before_starting_or_moving(self):
        instance = self.enter_toa()
        self.move_party(instance, "zebak")
        raid = instance.toa_raid
        room = raid.room_states["zebak"]
        entrance = self.player.cur_x, self.player.cur_z, self.player.cur_level
        for capacity in (0, 1):
            with self.subTest(capacity=capacity), patch("engine.game.npc_world.MAX_NPC_INDEX", capacity):
                self.raid_door(45506, 2)
                self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
                self.assertEqual(room.challenge_start_tick, 0)
                self.assertNotIn("zebak", raid.game_state)
                self.assertEqual(self.manager.npcs.members(instance.id), ())
                self.assertEqual((self.player.cur_x, self.player.cur_z, self.player.cur_level), entrance)
                self.assertIsNone(instance.boss_fight_start_tick)
                self.server.combat_system.engage_npc.assert_not_called()
        self.raid_door(45506, 2)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        body, tail = self.toa._zebak_npc(instance, raid.game_state["zebak"])
        self.assertIsNotNone(body)
        self.assertIsNotNone(tail)
        self.raid_door(45506, 2)
        self.assertEqual(self.manager.npcs.members(instance.id), (body, tail))
        self.server.combat_system.engage_npc.assert_called_once_with(body, self.player)

    def test_het_retries_the_protected_seal_and_rejects_stale_lives(self):
        instance = self.enter_toa()
        raid = instance.toa_raid

        def cross():
            x, z = (3691, 5280)
            self.player.cur_x, self.player.cur_z = x + 1, z
            self.server.bus.publish("loc_op2", 45135, session=self.player, info={"id": 45135, "x": x, "z": z})

        with patch("engine.game.npc_world.MAX_NPC_INDEX", 0):
            self.raid_door(46164, 2)
            cross()
            self.assertEqual(raid.room_states["het"].stage, toa_scaling.EncounterStage.NOT_STARTED)
            self.assertFalse(is_delayed(self.player))
        cross()
        self.assertEqual(raid.room_states["het"].stage, toa_scaling.EncounterStage.STARTED)
        goal = raid.game_state["het"]["seal"]
        seal, = self.manager.npcs.members(instance.id)
        self.assertEqual((seal.type_id, seal.last_direction), (11706, 6))
        self.assertTrue(seal.movement_locked)
        self.assertEqual((seal.cur_x, seal.cur_z), (3679, 5279))
        with patch("content.bosses.toa.het_seal.mes") as message:
            self.server.bus.publish("npc_op1", 11706, session=self.player, npc=seal, info={})
            message.assert_called_once_with(self.player, "The seal is protected.")
            self.raid_door(45131, 2)
            self.assertEqual(raid.current_room, "het")
            self.assertFalse(raid.challenge_results)
            self.move_party(instance, "nexus")
            self.assertIsNone(self.manager.npcs.instance_id(seal))
            self.assertFalse(goal.ensure())
            self.server.bus.publish("npc_op1", 11706, session=self.player, npc=seal, info={})
            self.assertEqual(message.call_count, 1)

    def test_palm_allocation_retries_before_start_and_changes_form_in_place(self):
        with patch("engine.game.npc_world.MAX_NPC_INDEX", 0):
            instance, state = self.enter_crondis()
            room = instance.toa_raid.room_states["crondis"]
            self.pass_crondis_barrier(instance)
            self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
            self.assertEqual((self.player.cur_x, self.player.cur_z), (3951, 5280))
        self.pass_crondis_barrier(instance)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        palm = state["palm"].npc
        self.assertIsNotNone(palm)
        self.inv[0] = (27295, 1)
        self.fill_container()
        with patch.object(self.server.npc_world, "spawn", return_value=None) as spawn:
            self.server.bus.publish("npc_op1", palm.type_id, session=self.player, npc=palm, info={})
            spawn.assert_not_called()
        self.assertIs(state["palm"].npc, palm)
        self.assertEqual(palm.type_id, 11702)
        self.assertEqual(palm.hitsplats[-1], (11, 100, 0))

    def start_zebak(self, *, cached=False):
        member = self.new_player("Member", 2)
        instance = self.enter_toa(member=member, cached=cached)
        self.move_party(instance, "zebak")
        raid = instance.toa_raid
        for player in (self.player, member):
            self.assertEqual(player.npc_info_state.render_distance, 124)
            player.cur_x, player.cur_z = 3934, 5408
        combat = self.server.combat_system
        combat.server = self.server
        combat.npc_combat.get.return_value = SimpleNamespace(hitpoints=100, attackrate=4)
        combat.engage_npc.side_effect = lambda npc, player: CombatSystem.engage_npc(combat, npc, player)
        self.raid_door(45506, 2)
        self.player.cur_x, self.player.cur_z = member.cur_x, member.cur_z
        return instance, raid.game_state["zebak"], member

    def land_acid(self, instance, hazards, *tiles):
        hazards["pending_acid"] = [(*tile, 45570) for tile in tiles]
        with patch.object(self.toa, "_spawn_boulders"), patch.object(self.toa, "_spawn_jugs"):
            self.toa._vomit_landing(instance, hazards)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_zebak_acid_owns_only_its_layer_and_current_placement(self):
        instance, hazards, _ = self.start_zebak(cached=True)
        world = instance.loc_world
        x, z = self.player.cur_x, self.player.cur_z
        collision = world.collision.get(x, z, 0)
        self.land_acid(instance, hazards, (x, z), (x + 1, z))
        self.assertEqual(dict(world.visual_changes())[x, z, 0, 2]["id"], 45570)
        self.assertEqual(world.collision.get(x, z, 0), collision)
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
        with patch("engine.game.loc_world._send_loc_add_to") as replay:
            PlayerZoneUpdateProcessor(world)._send_zone_persistent(self.player, (x >> 3, z >> 3, 0))
            replay.assert_any_call(self.player, 45570, x, z, 0, 10, 0)
        current = world.place_loc(x, z, 0, 45570, 10, 0, duration=7)
        with patch.object(self.toa, "_queue_zebak_hit") as hit:
            self.toa._acid_damage(instance, hazards)
            hit.assert_not_called()
        with patch.object(current_world(), "zone_updates") as queue:
            self.toa._clear_zebak_hazards(instance, hazards)
            queue.queue_loc_del.assert_called_once_with(x + 1, z, 0, 10, 0, area=instance)
        self.assertEqual(world.remaining_ticks(x, z, 0, 10), 7)
        self.assertTrue(current.remove())

    def test_jug_clears_owned_pools_only_within_two_tiles(self):
        instance, hazards, _ = self.start_zebak()
        x, z = self.player.cur_x, self.player.cur_z
        self.land_acid(instance, hazards, (x, z), (x + 2, z - 2), (x + 3, z))
        world = instance.loc_world
        replacement = world.place_loc(x, z, 0, 45570, 10, 0)
        jug = self.manager.npcs.spawn_at(instance, 11735, x, z)
        hazards["jugs"].add(jug.life_id)
        self.server.bus.publish("npc_op4", 11735, session=self.player, npc=jug, info={})
        self.assertFalse(hazards["jugs"])
        self.assertEqual(set(hazards["acid_tiles"]), {(x + 3, z)})
        self.assertEqual(world.live_loc_is(x + 2, z - 2, 0, 45570), (None, None))
        self.assertTrue(replacement.active)
        self.assertTrue(hazards["acid_tiles"][x + 3, z].active)

    def test_zebak_acid_lands_after_one_tick_and_kills_through_combat(self):
        instance, hazards, member = self.start_zebak()
        player = self.player
        self.land_acid(instance, hazards, (player.cur_x, player.cur_z))
        player.hp = 5
        player.combat.poison_immune_until = 200
        instance.toa_raid.get_player("member").is_ghost = True
        self.advance_death(2)
        self.assertEqual(player.hp, 5)
        self.advance_death(1)
        self.assertEqual(player.player_info_state.pending_hitsplats, [(65, 5, 0)])
        self.assertEqual(player.combat.dying_ticks, 1)
        self.assertEqual(member.hp, 20)
        self.advance_death(6)
        self.assertTrue(instance.toa_raid.get_player("tester").is_ghost)
        self.assertEqual(instance.toa_raid.total_deaths, 1)

    def osmumten(self, instance):
        return next(npc for npc in self.manager.npcs.members(instance.id) if npc.type_id == 11689)

    def click_osmumten(self, npc, op=1, player=None):
        self.server.bus.publish(f"npc_op{op}", 11689, session=player or self.player, npc=npc, info={})
        self.finish_travel(player or self.player)

    def test_osmumten_cannot_grant_path_credit(self):
        instance, _, _ = self.start_het()
        npc = self.manager.npcs.spawn_at(instance, 11689, 3680, 5280)
        self.click_osmumten(npc)
        self.assertFalse(instance.toa_raid.paths_cleared)
        self.assertEqual(instance.toa_raid.current_room, "het")

    def test_zebak_death_credits_once_and_proceed_returns_party(self):
        instance, hazards, member = self.start_zebak()
        raid = instance.toa_raid
        boss = self.manager.npcs.find(instance.id, hazards["zebak"])
        for _ in range(2):
            self.server.bus.publish_unbound("npc_death", npc=boss)
        self.assertEqual(raid.paths_cleared, {toa_scaling.ROOM_TO_PATH["zebak"]})
        self.assertEqual(len(raid.challenge_results), 1)
        npc = self.osmumten(instance)
        self.assertEqual(npc.last_direction, 4)
        raid.get_player("tester").is_ghost = True
        self.click_osmumten(npc, 3)
        self.assertEqual(raid.current_room, "zebak")
        self.manager.handle_logout(self.player)
        self.click_osmumten(npc)
        self.assertEqual(raid.current_room, "zebak")
        self.click_osmumten(npc, 3, member)
        self.assertEqual(raid.current_room, "nexus")
        self.assertEqual((member.cur_x, member.cur_z), (3544, 5154))
        self.assertIsNone(self.manager.npcs.instance_id(npc))

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_nexus_doors_follow_registered_kill_and_release_after_last_departure(self):
        instance, hazards, member = self.start_zebak(cached=True)
        boss = self.manager.npcs.find(instance.id, hazards["zebak"])
        self.server.bus.publish_unbound("npc_death", npc=boss)
        self.click_osmumten(self.osmumten(instance))
        room_before = instance.toa_raid.room
        world = instance.loc_world
        tile = (3541, 5155)
        self.assertEqual(world.live_loc_is(*tile, 0, 46163), (10, 3))
        self.assertEqual(world.live_loc_is(*tile, 0, 46161), (None, None))
        self.assertEqual(self.server.loc_world.live_loc_is(3541, 5155, 0, 46161), (10, 3))
        self.click_osmumten(instance.toa_raid.member_room(member).exit_npc, player=member)
        self.move_party(instance, "het")
        instance.toa_raid.paths_cleared.update(toa_scaling.PATH_TO_BOSS)
        self.assertTrue(self.move_party(instance, "nexus"))
        self.assertEqual(world.live_loc_is(*tile, 0, 46163), (10, 3))
        room_before = instance.toa_raid.room
        for x, z, closed, angle in ((3559, 5155, 46157, 0), (3562, 5146, 46160, 1),
                                    (3541, 5155, 46163, 3), (3539, 5146, 46166, 3)):
            with self.subTest(door=closed):
                self.assertEqual(world.live_loc_is(x, z, 0, closed), (10, angle))
        x, z = (3548, 5134)
        self.server.tick += 2
        self.manager.process_tick(self.server.tick)
        self.assertEqual(world.live_loc_is(x, z, 0, 46167), (10, 2))
        self.server.tick += 1
        self.manager.process_tick(self.server.tick)
        self.assertEqual(world.live_loc_is(x, z, 0, 46168), (10, 2))
        dispatcher = InteractionDispatcher(entity_definitions(), self.server.npc_world)
        dispatcher.bus = self.server.bus
        dispatcher.loc_world = world
        self.player.cur_x, self.player.cur_z = x + 3, z + 3
        self.player._collision_ref = world.collision
        packet, payload = client_encoders.oploc(2, 46168, x, z)
        dispatcher.handle(self.player, packet[0], payload)
        self.player.prev_x, self.player.prev_z = self.player.cur_x, self.player.cur_z
        process_interaction(self.player, self.raid_loader, self.server.bus, self.server.tick)
        self.finish_travel(self.player)
        self.assertEqual(instance.toa_raid.current_room, "wardens1")
        self.raid_door(46168, 2, member)
        self.assertEqual(world.live_loc_is(x, z, 0, 46168), (None, None))
        for player in (self.player, member):
            self.assertEqual(player.cur_level, 1)
            self.assertIn(player.cur_x, range(3807, 3810))
            self.assertEqual(player.cur_z, 5176)
        cx, cz = (3808, 5172)
        self.assertEqual(world.live_loc_is(cx, cz, 1, 45579), (10, 1))
        self.assertEqual(world.live_loc_is(cx, cz, 0, 45579), (None, None))
        self.assertEqual(world.collision.get(cx, cz, 1), self.raid_loader.collision.get(3808, 5172, 1))
        self.player.prev_x = self.player.cur_x = cx
        self.player.prev_z = self.player.cur_z = cz + 2
        packet, payload = client_encoders.oploc(1, 45579, cx, cz)
        dispatcher.handle(self.player, packet[0], payload)
        process_interaction(self.player, self.raid_loader, self.server.bus, self.server.tick)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3808, 5166))
        self.assertEqual(instance.toa_raid.room_states["wardens1"].stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.assertTrue(self.move_party(instance, "wardens2"))
        self.assertEqual((member.cur_x, member.cur_z), (3937, 5164))
        self.assertEqual(member.cur_level, 1)
        self.assertEqual(world.live_loc_is(cx, cz, 1, 45579), (10, 1))
        self.assertEqual(world.collision.get(cx, cz, 1), self.raid_loader.collision.get(cx, cz, 1))

    def test_osmumten_requires_live_owner_and_completed_path_boss(self):
        instance, _, _ = self.start_zebak()
        raid = instance.toa_raid
        npc = self.manager.npcs.spawn_at(instance, 11689, 3928, 5408)
        self.click_osmumten(npc)
        self.assertEqual(raid.current_room, "zebak")
        raid.room_states["zebak"].stage = toa_scaling.EncounterStage.COMPLETED
        other = self.new_player("other", 3)
        self.server._players[3] = other
        self.toa.on_enter_object(other)
        self.finish_travel(other)
        foreign = self.manager.session_for_player(other)
        self.click_osmumten(self.manager.npcs.spawn_at(foreign, 11689, 3552, 5152))
        self.assertEqual(raid.current_room, "zebak")
        self.manager.npcs.remove(instance, npc)
        self.click_osmumten(npc)
        self.assertEqual(raid.current_room, "zebak")
        self.click_osmumten(self.manager.npcs.spawn_at(instance, 11689, 3928, 5408))
        self.assertEqual(raid.current_room, "zebak")
        self.toa.travel.spawn_osmumten(instance)
        self.click_osmumten(raid.room.exit_npc)
        self.assertEqual(raid.current_room, "nexus")
        self.assertFalse(raid.paths_cleared)

    def test_osmumten_retries_without_repeating_boss_rewards(self):
        instance, hazards, _ = self.start_zebak()
        body, _ = self.toa._zebak_npc(instance, hazards)
        raid = instance.toa_raid
        with patch.object(self.server.npc_world, "spawn", return_value=None):
            self.server.bus.publish_unbound("npc_death", npc=body)
            self.advance_death(2)
        self.assertEqual(raid.room_states["zebak"].stage, toa_scaling.EncounterStage.COMPLETED)
        self.advance_death(4)
        exits = [npc for npc in self.manager.npcs.members(instance.id) if npc.type_id == 11689]
        self.assertEqual(len(exits), 1)
        self.assertEqual(len(raid.challenge_results), 1)
        self.click_osmumten(exits[0])
        self.assertEqual(raid.current_room, "nexus")

    def test_duplicate_room_requests_during_retry_keep_one_live_exit(self):
        instance = self.enter_toa()
        with patch.object(self.server.npc_world, "spawn", return_value=None):
            self.move_party(instance, "tomb")
        self.toa.travel.spawn_osmumten(instance)
        first, = self.manager.npcs.members(instance.id)
        self.advance_death(2)
        self.assertEqual(len(self.manager.npcs.members(instance.id)), 1)
        self.assertIs(self.manager.npcs.members(instance.id)[0], first)
        self.assertTrue(first.movement_locked)
        self.manager.npcs.remove(instance, first)
        self.toa.travel.spawn_osmumten(instance)
        replacement, = self.manager.npcs.members(instance.id)
        self.assertNotEqual(replacement.life_id, first.life_id)

    def test_tomb_spawn_retry_stops_on_room_replacement_and_logout(self):
        instance = self.enter_toa()
        with patch.object(self.server.npc_world, "spawn", return_value=None):
            self.move_party(instance, "tomb")
        self.move_party(instance, "nexus")
        self.advance_death(3)
        self.assertFalse(self.manager.npcs.members(instance.id))
        with patch.object(self.server.npc_world, "spawn", return_value=None):
            self.move_party(instance, "tomb")
        self.manager.handle_logout(self.player)
        with patch.object(self.manager.npcs, "spawn_at") as spawn:
            self.advance_death(3)
            spawn.assert_not_called()

    def test_reward_osmumten_only_exits_the_speaker(self):
        instance, _, member = self.start_het()
        self.move_party(instance, "tomb")
        npc = self.osmumten(instance)
        self.click_osmumten(npc)
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertIs(self.manager.session_for_player(member), instance)
        self.assertEqual(instance.toa_raid.current_room, "tomb")
        self.assertFalse(instance.toa_raid.paths_cleared)
        self.click_osmumten(npc, 3, member)
        self.assertIsNone(self.manager.session_for_player(member))

    def test_only_the_current_zebak_can_clear_the_path(self):
        instance, hazards, _ = self.start_zebak()
        npcs = self.manager.npcs
        boss = npcs.find(instance.id, hazards["zebak"])
        npcs.remove(instance, boss)
        self.server.npc_world._next_index = boss.index
        other = npcs.spawn_at(instance, boss.type_id, 3934, 5408)
        self.toa._on_npc_death(other)
        self.assertFalse(instance.toa_raid.paths_cleared)
        self.assertEqual(instance.toa_raid.room_states["zebak"].stage,
                         toa_scaling.EncounterStage.STARTED)

    def start_spears(self):
        instance = self.enter_toa()
        self.enterContext(patch.object(current_world(), "ground_objs", self.server.ground_objs))
        self.raid_loader.loc_angles[3939, 5288, 0, 45415] = (10, 0)
        self.raid_loader.loc_angles[3940, 5288, 0, 45416] = (10, 0)
        self.raid_door(46161, 2)
        raid = instance.toa_raid
        room = raid.room_states["crondis"]
        self.advance_death(2)
        self.pass_crondis_barrier(instance)
        for _ in range(2):
            process_movement(self.player, self.raid_loader)
        self.player.cur_x, self.player.cur_z = (3940, 5288)
        loop = self.enterContext(patch("asyncio.get_event_loop")).return_value
        self.advance_death(1)
        return instance, room, loop

    def test_spear_cleanup_from_a_wipe_cannot_hide_the_next_attempt(self):
        instance, room, loop = self.start_spears()
        self.advance_death(3)
        retract = loop.call_later.call_args.args[1]
        raid = instance.toa_raid
        raid.record_wipe()
        room.stage = toa_scaling.EncounterStage.NOT_STARTED
        self.pass_crondis_barrier(instance)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        self.advance_death(1)
        with patch("engine.game.loc_world._send_loc_anim_to") as anim:
            self.advance_death(2)
            anim.assert_not_called()
        self.advance_death(1)
        self.assertEqual(loop.call_later.call_count, 2)
        with patch("engine.game.loc_world._send_loc_del_to") as delete:
            retract()
            delete.assert_not_called()
            loop.call_later.call_args.args[1]()
            delete.assert_called_once()

    def test_room_swap_cancels_spear_windup(self):
        instance, _, loop = self.start_spears()
        self.move_party(instance, "nexus")
        with patch("engine.game.loc_world._send_loc_add_to") as add:
            self.advance_death(3)
            add.assert_not_called()
        loop.call_later.assert_not_called()

    def test_spear_rechecks_ghost_at_impact(self):
        instance, _, _ = self.start_spears()
        self.advance_death(3)
        hp = self.player.hp
        instance.toa_raid.get_player("tester").is_ghost = True
        self.advance_death(1)
        self.assertEqual(self.player.hp, hp)

    def test_spear_hits_then_retracts_between_ticks(self):
        instance, room, loop = self.start_spears()
        with patch("engine.game.loc_world._send_loc_add_to") as add:
            self.advance_death(3)
            add.assert_called_once_with(self.player, 45416, self.player.cur_x, self.player.cur_z, 0, 10, 0)
        hp = self.player.hp
        with patch("random.randint", return_value=5):
            self.advance_death(1)
        self.assertEqual(self.player.hp, hp - 5)
        room.stage = toa_scaling.EncounterStage.COMPLETED
        delay, retract = loop.call_later.call_args.args
        self.assertAlmostEqual(delay, 1.68)
        with patch("engine.game.loc_world._send_loc_del_to") as delete:
            retract()
            delete.assert_called_once()
        with patch("engine.game.loc_world._send_loc_anim_to") as anim:
            self.advance_death(2)
            self.assertEqual(anim.call_args.args[-1], 9562)

    def test_wipe_invalidates_spear_damage_and_replacement_cancels_cleanup(self):
        instance, room, loop = self.start_spears()
        self.advance_death(3)
        hp = self.player.hp
        raid = instance.toa_raid
        raid.record_wipe()
        room.stage = toa_scaling.EncounterStage.NOT_STARTED
        toa_mechanics.start_room(room, raid, self.server.tick)
        self.advance_death(1)
        self.assertEqual(self.player.hp, hp)
        self.move_party(instance, "nexus")
        with patch("engine.game.loc_world._send_loc_del_to") as delete, patch(
                "engine.game.loc_world._send_loc_anim_to") as anim:
            loop.call_later.call_args.args[1]()
            self.advance_death(2)
            delete.assert_not_called()
            anim.assert_not_called()

    def test_zebak_death_pose_only_updates_remaining_lives(self):
        instance, hazards, _ = self.start_zebak()
        body, tail = self.toa._zebak_npc(instance, hazards)
        self.server.bus.publish_unbound("npc_death", npc=body)
        self.manager.npcs.remove(instance, tail)
        self.advance_death(4)
        self.assertEqual(body.anim_id, 9636)
        self.assertEqual(tail.anim_id, 9635)

    def test_crondis_callbacks_stop_after_room_replacement(self):
        instance = self.enter_toa()
        self.server.map_loader = Mock()
        self.move_party(instance, "crondis")
        states = instance.toa_raid.game_state
        previous = states["crondis"]
        self.pass_crondis_barrier(instance)
        states["crondis"] = previous.copy()
        with patch.object(previous["spears"], "tick") as traps, patch.object(
                previous["spears"], "hide") as hide:
            self.advance_death(2)
            self.toa._spawn_crondis_containers(instance, previous)
            traps.assert_not_called()
            hide.assert_not_called()
            self.assertFalse(previous["acid"].trails)

    def test_zebak_wave_never_moves_or_deletes_a_reused_slot(self):
        instance, hazards, member = self.start_zebak()
        npcs = self.manager.npcs
        wave = npcs.spawn_at(instance, 11738, 3934, 5408)
        hazards["waves"].add(wave.life_id)
        npcs.remove(instance, wave)
        self.server.npc_world._next_index = wave.index
        replacement = npcs.spawn_at(instance, 11738, 3934, 5408)
        self.assertEqual(replacement.index, wave.index)
        self.advance_death(3)
        self.assertEqual((self.player.hp, member.hp), (20, 20))
        self.assertEqual(replacement.cur_z, self.player.cur_z)
        self.toa._cleanup_waves(instance, hazards)
        self.assertIs(self.server.npc_world.get(wave.index), replacement)

    def test_zebak_wave_hits_stacked_players_before_moving(self):
        instance, hazards, member = self.start_zebak()
        wave = self.manager.npcs.spawn_at(instance, 11738, 3934, 5408)
        hazards["waves"].add(wave.life_id)
        self.advance_death(3)
        for player in (self.player, member):
            self.assertIn(player.hp, range(10, 15))
            self.assertEqual(len(player.player_info_state.pending_hitsplats), 1)
        self.assertEqual(wave.cur_z, self.player.cur_z - 2)
        self.assertIn(wave.life_id, hazards["waves"])

    def test_zebak_roar_shelters_only_the_strip_east_of_a_boulder(self):
        instance, hazards, member = self.start_zebak()
        member.cur_z += 1
        boulder = self.manager.npcs.spawn_at(instance, 11737, 3931, 5408)
        hazards["boulders"].add(boulder.life_id)
        hazards.update(special_active=True, special_kind=0, special_tick=-11)
        member.hp = 60
        self.advance_death(3)
        self.assertEqual(self.player.hp, 20)
        self.assertIn(member.hp, range(30, 41))

    def test_challenge_targets_rechecks_participants_before_poison_lands(self):
        instance, _, member = self.start_zebak()
        self.toa._queue_zebak_hit(instance, member, 2, acid=True)
        self.toa._queue_zebak_hit(instance, self.player, 2, acid=True)
        member.hp = 0
        self.assertEqual(list(toa_mechanics.challenge_targets(self.manager, instance)),
                         [self.player])
        self.advance_death(1)
        self.assertEqual(member.varps.get_varp(102), 0)
        self.assertEqual(self.player.varps.get_varp(102), 9)

    def test_zebak_hit_is_cancelled_on_exit(self):
        instance, hazards, member = self.start_zebak()
        self.land_acid(instance, hazards, (self.player.cur_x, self.player.cur_z))
        self.advance_death(2)
        self.toa.default_leave_flow(self.player)
        self.advance_death(1)
        self.assertEqual(self.player.hp, 20)
        self.assertEqual(self.player.varps.get_varp(102), 0)
        self.assertEqual(member.varps.get_varp(102), 9)

    def test_zebak_retry_clears_old_hazards_and_stops_old_callbacks(self):
        instance, hazards, member = self.start_zebak()
        self.toa.default_leave_flow(member)
        raid = instance.toa_raid
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(7)
        self.land_acid(instance, hazards, (self.player.cur_x, self.player.cur_z))
        hazards["encounter"].schedule(3, self.toa._spawn_waves, instance, hazards)
        with patch.object(current_world(), "zone_updates") as queue:
            self.advance_death(2)
            queue.queue_loc_del.assert_called_once()
        self.assertNotIn("zebak", raid.game_state)
        self.assertFalse(self.manager.npcs.members(instance.id))
        self.advance_death(3)
        self.raid_door(45506, 2)
        self.advance_death(2)
        self.assertEqual(len(self.manager.npcs.members(instance.id)), 2)
        self.assertFalse(raid.game_state["zebak"]["acid_tiles"])
        self.assertEqual(raid.team_deaths, 1)

    def test_scabaras_death_uses_room_entry_spread(self):
        instance = self.enter_toa()
        self.move_party(instance, "scabaras")
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(7)
        x, z = (self.player.cur_x, self.player.cur_z)
        self.assertEqual(x, 3522)
        self.assertIn(z, range(5279, 5282))

    def test_raid_hud_tracks_health_and_compacts_after_leader_logout(self):
        instance, _, member = self.start_het()
        self.assertEqual(member.varps.get_varbit(14354), 2)
        for hp, expected in ((1, 2), (30, 14), (60, 27), (75, 27)):
            with self.subTest(hp=hp):
                self.player.hp = hp
                self.advance_death(2)
                self.assertEqual(member.varps.get_varbit(14346), expected)
        member.packet_writer.reset_mock()
        self.manager.handle_logout(self.player)
        self.server.bus.publish_unbound("session_logout", session=self.player)
        self.assertEqual(instance.toa_raid.original_players, ["member"])
        self.assertEqual(member.varps.get_varbit(14354), 1)
        self.assertEqual(member.varps.get_varbit(14362), 1)
        packets = [call.args for call in member.packet_writer.send_raw.call_args_list]
        self.assertIn(script_codecs.run_client_script(6585, "Member", *([""] * 7)), packets)
        member.hp = 30
        self.advance_death(2)
        self.assertEqual([member.varps.get_varbit(i) for i in range(14346, 14354)], [14] + [0] * 7)
        self.assertEqual(self.player.varps.get_varbit(14346), 0)

    def test_raid_hud_distinguishes_absent_member_from_empty_slot(self):
        member = self.new_player("Member", 2)
        member.logged_in = False
        self.enter_toa(member=member)
        member.packet_writer.reset_mock()
        self.advance_death(2)
        self.assertEqual(self.player.varps.get_varbit(14347), 31)
        self.assertEqual(self.player.varps.get_varbit(14348), 0)
        member.packet_writer.send_raw.assert_not_called()

    def test_solo_hud_clears_stale_slots_and_stops_on_leave(self):
        self.player.varps.set_varp(3589, 1023)
        self.enter_toa()
        self.assertEqual(self.player.varps.get_varp(3589), 1024)
        self.assertEqual(self.player.varps.get_varbit(14346), 9)
        self.toa.default_leave_flow(self.player)
        self.advance_death(2)
        self.assertEqual(self.player.varps.get_varp(3589), 0)
        self.assertEqual(self.player.varps.get_varbit(14346), 0)

    def test_exit_confirmation_only_removes_the_player_who_accepts(self):
        self.store.defs[10670] = (1021, 28, 28)
        self.inputs.packet_registry = self.server.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.server.bus, self.server.packet_registry)
        instance, _, member = self.start_zebak()
        for pick in (2, 1):
            self.server.bus.publish("loc_op1", 45543, session=self.player, info={"id": 45543})
            self.assertIs(self.manager.session_for_player(self.player), instance)
            self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, pick))
            self.assertIs(self.manager.session_for_player(member), instance)
            self.assertEqual(instance.toa_raid.current_room, "zebak")
            self.assertFalse(instance.toa_raid.paths_cleared)
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertEqual(member.varps.get_varbit(14354), 1)

    def test_ghost_cannot_move_the_party_or_receive_zebak_hits(self):
        instance, _, member = self.start_zebak()
        player = self.player
        apply_typeless_hit(player, player.hp)
        self.advance_death(7)
        self.assertFalse(teleport.land_teleport(player, 3200, 3200, 0))
        self.assertTrue(teleport.can_teleport(player, teleport.TeleportType.EXEMPT))
        self.assertTrue(teleport.can_teleport(member))
        for loc in (45135, 45506, 45543):
            with self.subTest(loc=loc):
                player.packet_writer.reset_mock()
                info = {"id": loc, "x": player.cur_x, "z": player.cur_z}
                self.server.bus.publish("loc_op1", loc, session=player, info=info)
                player.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
                    "A mysterious force prevents you from doing that."), context="INSTANCE_MES")
                self.assertEqual(instance.toa_raid.current_room, "zebak")
        player.cur_x, player.cur_z = member.cur_x, member.cur_z
        self.toa._queue_zebak_hit(instance, player, 5, acid=True)
        self.advance_death(1)
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual(player.varps.get_varp(102), 0)

    def test_ghost_appearance_for_self_and_observer_and_revival_on_new_frame(self):
        instance, room, member = self.start_het()
        player = self.player
        info = player.player_info_state
        registry = PlayerRegistry()
        for index, viewer in enumerate((player, member), 1):
            state = viewer.player_info_state
            state.registry = registry
            state._cur_x, state._cur_z, state._cur_level = 3200, 3200, 0
            registry.register(index, state)
        for tab, child in ((149, 79), (387, 80)):
            player.ui.open_overlay(tab, 161, child)
        apply_typeless_hit(player, player.hp)
        self.advance_death(7)
        for state in registry.infos.values():
            state.prepare_tick()
        appearance = info._build_appearance()
        self.assertEqual(appearance[3:7], bytes.fromhex("ffff2daf"))
        for viewer in (player, member):
            self.assertIn(player_masks.encode_appearance(appearance), viewer.player_info_state.encode_tick())
            position = browser_player_position(player, 0, self.server, viewer)
            self.assertEqual(position["npcTransformationId"], 11695)
            self.assertEqual(position["anim"][:3], [5538, -1, 5539])
            self.assertNotIn("equipment", position)
        info.clear_pending()
        self.assertEqual(player.ui.overlays, {161 << 16 | 18: toa_party.IF_RAID_HUD})
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        for child in (79, 80):
            self.assertIn(interface_output.close_sub(161, child), packets)
        player.current_toplevel = 548
        self.toa._do_complete_room(instance, instance.toa_raid, room)
        self.assertIsNone(info.npc_transformation)
        self.assertTrue(info.needs_appearance)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        for tab, child in ((149, 79), (387, 80)):
            target = translate_target(player, 161, child)
            self.assertEqual(player.ui.get_overlay_target(tab), 548 << 16 | target[1])
            self.assertIn(encode_if_open_sub(tab, *target, 1), packets)

    def test_forced_teardown_restores_only_tabs_and_appearance_owned_by_raid(self):
        instance, _, _ = self.start_het()
        player = self.player
        player.ui.open_overlay(149, 161, 79)
        apply_typeless_hit(player, player.hp)
        self.advance_death(7)
        self.assertEqual(player.player_info_state.npc_transformation.id, 11695)
        self.manager.destroy(instance)
        self.assertIsNone(player.player_info_state.npc_transformation)
        self.assertEqual(player.ui.overlays, {161 << 16 | 79: 149})

    def test_ghost_leave_preserves_unrelated_transformation_and_replacement_tab(self):
        self.start_het()
        player = self.player
        other = NpcTypeData(10)
        player.player_info_state.set_npc_transformation(other)
        player.ui.open_overlay(149, 161, 79)
        apply_typeless_hit(player, player.hp)
        self.advance_death(7)
        self.assertIs(player.player_info_state.npc_transformation, other)
        player.ui.open_overlay(123, 161, 79)
        self.toa.default_leave_flow(player)
        self.assertIs(player.player_info_state.npc_transformation, other)
        self.assertEqual(player.ui.overlays, {161 << 16 | 79: 123})

    def test_het_death_restores_and_ghosts_before_the_wipe_check(self):
        instance, room, member = self.start_het("Hardcore Run")
        raid = instance.toa_raid
        player = self.player
        member.cur_x, member.cur_z = player.cur_x, player.cur_z
        state = raid.get_player("tester")
        state.points = 6000
        player.stats[STAT_PRAYER] = [2, xp_for_level(50) * 100]
        player.stats[STAT_SAILING] = [70, xp_for_level(50) * 100]
        self.inv[3] = (27343, 1)
        self.click((3, 27343))
        player.varps.set_varp(83, 1)
        player.varps.set_varp(301, 1)
        player.player_info_state.overhead_icon = 1
        apply_typeless_hit(player, player.hp)
        self.advance_death(6)
        self.assertEqual((player.hp, raid.total_deaths), (0, 0))
        self.assertEqual(member.varps.get_varbit(14346), 1)
        self.advance_death(1)
        self.assertEqual((player.hp, player.combat.dying_ticks), (60, -1))
        self.assertEqual(player.varps.get_varp(4517), 1)
        self.assertEqual((player.regen_clock, player.boost_restore_clock, player.spec_regen_clock), (100, 100, 50))
        self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
        self.assertEqual((state.individual_deaths, raid.total_deaths, state.points), (1, 1, 4800))
        self.assertTrue(state.is_ghost)
        for viewer in (player, member):
            self.assertEqual(viewer.varps.get_varbit(14346), 30)
            packets = [call.args for call in viewer.packet_writer.send_raw.call_args_list]
            self.assertIn(encode_varp(3588, 2 | 30 << 2 | 9 << 7, "")[:2], packets)
        self.assertEqual(player.salt_until, 0)
        self.assertEqual(player.stats[STAT_ATTACK][0], 1)
        self.assertEqual(player.stats[STAT_PRAYER][0], 50)
        self.assertEqual(player.stats[STAT_SAILING][0], 50)
        self.assertEqual(player.varps.get_varp(83), 0)
        self.assertEqual(player.varps.get_varp(301), 0)
        self.assertIsNone(player.player_info_state.overhead_icon)
        x, z = (player.cur_x, player.cur_z)
        self.assertEqual(x, 3698)
        self.assertIn(z, range(5279, 5282))
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertNotIn(social_codecs.game_message("Oh dear, you are dead!"), packets)
        self.assertIn(social_codecs.game_message("You will respawn when your party completes the challenge."), packets)
        member.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
            "<col=ff0000>tester</col> has died. Total deaths: <col=ff0000>1</col>."), context="INSTANCE_MES")
        self.advance_death(2)
        self.assertEqual((raid.team_deaths, room.stage), (0, toa_scaling.EncounterStage.STARTED))

    def test_solo_het_resets_after_two_ticks_then_revives_and_grants_locusts_three_ticks_later(self):
        instance, room, member = self.start_het()
        previous, = self.manager.npcs.members(instance.id)
        self.toa.default_leave_flow(member)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(8)
        raid = instance.toa_raid
        self.assertTrue(raid.get_player("tester").is_ghost)
        self.assertEqual(raid.team_deaths, 0)
        self.advance_death(1)
        self.assertEqual(raid.team_deaths, 1)
        seal, = self.manager.npcs.members(instance.id)
        self.assertEqual(seal.type_id, 11706)
        self.assertNotEqual(previous.life_id, seal.life_id)
        self.assertIsNone(self.manager.npcs.instance_id(previous))
        with patch("content.bosses.toa.het_seal.mes") as message:
            self.server.bus.publish("npc_op1", 11706, session=self.player, npc=previous, info={})
            message.assert_not_called()
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.advance_death(2)
        self.assertTrue(raid.get_player("tester").is_ghost)
        self.assertIsNone(self.inv[0])
        self.advance_death(1)
        self.assertFalse(raid.get_player("tester").is_ghost)
        self.assertIsNone(self.player.player_info_state.npc_transformation)
        self.assertEqual(self.player.varps.get_varbit(14346), 27)
        self.assertIn(self.inv[0], [(27351, n) for n in range(4, 7)])
        self.assertIn(self.update(0), [c.args for c in self.player.packet_writer.send_raw.call_args_list])
        self.toa.default_leave_flow(self.player)
        self.assertIsNone(self.inv[0])

    def test_softcore_retry_reports_remaining_attempts_and_grants_locusts(self):
        instance, _, member = self.start_het("Softcore Run")
        self.toa.default_leave_flow(member)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertFalse(instance.toa_raid.tombs_failure)
        self.assertNotIn(525, self.player.invs)
        self.assertEqual(self.inv[0][0], 27351)
        self.player.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
            "Your party failed to complete the challenge. You have <col=ef1020>2</col> attempts remaining..."
        ), context="INSTANCE_MES")

    def test_retry_rolls_once_per_member_and_merges_an_existing_stack(self):
        instance, _, member = self.start_het()
        self.inv[4] = (27351, 2)
        self.toa._set_ghost(instance.toa_raid, member, True)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(11)
        with patch("content.bosses.toa.toa_scaling.random.randint", side_effect=[4, 6]) as roll:
            self.advance_death(3)
        self.assertEqual([c.args for c in roll.call_args_list], [(4, 6), (4, 6)])
        self.assertEqual(self.inv[4][0], 27351)
        self.assertEqual(_get_inv(member)[0][0], 27351)
        self.assertEqual({self.inv[4][1] - 2, _get_inv(member)[0][1]}, {4, 6})
        self.manager.destroy(instance)
        self.assertIsNone(self.inv[4])
        self.assertIsNone(_get_inv(member)[0])

    def test_full_inventory_retry_drop_is_private_and_removed_at_teardown(self):
        instance, _, member = self.start_het()
        self.toa.default_leave_flow(member)
        for slot in range(len(self.inv)):
            self.inv[slot] = (385, 1)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        ground = self.server.ground_objs
        tile = self.player.cur_x, self.player.cur_z, self.player.cur_level
        drop = ground.find_visible(27351, *tile, self.player.username, area=instance)
        self.assertIn(drop.count, range(4, 7))
        self.assertEqual(drop.despawn_tick, self.server.tick + 200)
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
        self.player.last_processed_zone = zone_key(*tile)
        self.player.replayed_area = instance
        self.player.visible_zone_keys = {zone_key(*tile)}
        PlayerZoneUpdateProcessor(self.server.loc_world).process(self.player, self.server.tick)
        packets = [c.args[1] for c in self.player.packet_writer.send_raw.call_args_list
                   if c.args[0] == ServerProt.OBJ_ADD_SPECIFIC]
        self.assertEqual(len(packets), 1)
        self.assertEqual(int.from_bytes(packets[0][6:10], "big"), drop.count)
        self.assertEqual(int.from_bytes(packets[0][-2:], "big"), 27351)
        for viewer in (self.player, member):
            viewer.visible_zone_keys = {zone_key(*tile)}
        item, = visible_ground_items(self.server, self.player)
        self.assertEqual((item["itemId"], item["count"], item["take"]), (27351, drop.count, True))
        self.assertFalse(list(visible_ground_items(self.server, member)))
        self.assertIsNone(ground.find_visible(27351, *tile, member.username))
        self.manager.destroy(instance)
        self.assertFalse(ground.find_at(*tile, area=instance))

    def test_retry_with_on_a_diet_revives_without_locusts(self):
        instance, _, member = self.start_het("On a Diet")
        self.toa.default_leave_flow(member)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertFalse(instance.toa_raid.get_player("tester").is_ghost)
        self.assertIsNone(self.inv[0])

    def test_crondis_retry_gives_eight_locusts(self):
        instance = self.enter_toa()
        self.server.map_loader = Mock()
        self.enterContext(patch.object(current_world(), "ground_objs", self.server.ground_objs))
        self.move_party(instance, "crondis")
        raid = instance.toa_raid
        room = raid.room_states["crondis"]
        toa_mechanics.start_room(room, raid, self.server.tick)
        self.player.cur_x, self.player.cur_z = (3943, 5280)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertEqual(self.inv[0], (27351, 8))

    def pending_retry(self):
        instance, _, member = self.start_het()
        self.toa._set_ghost(instance.toa_raid, member, True)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(10)
        self.assertEqual(instance.toa_raid.team_deaths, 1)
        return instance, member

    def test_logout_during_retry_only_cancels_the_departing_players_reward(self):
        _, member = self.pending_retry()
        self.manager.handle_logout(self.player)
        self.advance_death(3)
        self.assertIsNone(self.inv[0])
        self.assertEqual(_get_inv(member)[0][0], 27351)

    def test_leaving_during_retry_cancels_the_reward(self):
        _, member = self.pending_retry()
        self.toa.default_leave_flow(self.player)
        self.advance_death(3)
        self.assertIsNone(self.inv[0])
        self.assertEqual(_get_inv(member)[0][0], 27351)

    def test_room_replacement_cancels_pending_retry(self):
        instance, member = self.pending_retry()
        self.toa._build_room(instance, "nexus")
        self.advance_death(3)
        self.assertIsNone(self.inv[0])
        self.assertIsNone(_get_inv(member)[0])

    def test_forced_teardown_cancels_pending_retry(self):
        instance, member = self.pending_retry()
        self.manager.destroy(instance)
        self.advance_death(3)
        self.assertIsNone(self.inv[0])
        self.assertIsNone(_get_inv(member)[0])

    def reload_retrieval(self):
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        registry = self.server.persistence_registry
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo, registry), self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        loader = AccountLoader(repo, persistence_registry=registry)
        self.player = self.new_player("tester", 1)
        saved = loader.load("tester")
        loader.apply_entity(self.player, saved)
        loader.apply_varps(self.player, saved)
        self.inv = _get_inv(self.player)
        self.server._players[1] = self.player

    def claim(self):
        self.server.bus.publish("loc_op1", 46078, session=self.player, info={"id": 46078})

    def retrieval_click(self, component=6, op=1, slot=-1, obj=-1):
        packet = client_encoders.if_buttonx(602 << 16 | component, op, slot, obj)
        return self.send_inputs(self.player, packet)

    def test_retrieval_requires_granted_live_item_after_delay(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        for reason in ("item", "delay", "grant", "missing"):
            with self.subTest(reason=reason):
                chest[0] = (385, 1)
                self.inv[0] = None
                self.claim()
                if reason == "delay":
                    delay(self.player, 2)
                if reason == "grant":
                    self.player.ui.clear_events(602)
                obj = {"item": 379, "missing": -1}.get(reason, 385)
                self.retrieval_click(3, 2, 0, obj)
                self.assertEqual(chest[0], (385, 1))
                self.assertIsNone(self.inv[0])
                if reason == "delay":
                    process_queues(self.player)
                    self.retrieval_click(3, 2, 0, 385)
                    self.assertIsNone(self.inv[0])
                    process_queues(self.player)
                if reason == "grant":
                    self.claim()
                self.retrieval_click(3, 2, 0, 385)
                self.assertEqual(self.inv[0], (385, 1))
                self.assertTrue(chest.is_empty())

    def test_retrieval_display_stops_on_every_exit_and_reopens_in_order(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        chest[0] = (995, 100_000)
        self.player.toa_retrieval_locked = True
        for action in ("reopen", "replace", "walk", "main", "close", "logout"):
            with self.subTest(action=action):
                self.claim()
                self.player.packet_writer.reset_mock()
                if action == "reopen":
                    self.claim()
                elif action == "replace":
                    if_open_main_modal(self.player, 212)
                elif action == "walk":
                    self.send_inputs(self.player, encode_game_click(MoveGameClick(3223, 3218, 0)))
                elif action == "main":
                    if_close_sub(self.player, MAINMODAL)
                elif action == "close":
                    self.send_inputs(self.player, (ClientProt.CLOSE_MODAL, b""))
                else:
                    PlayerLogoutProcess({}, Mock(), bus=self.server.bus).queue_logout(self.player)
                packets = [call.args[0] for call in self.player.packet_writer.send_raw.call_args_list]
                self.assertEqual(525 in self.player.inv_transmitted, action == "reopen")
                self.assertEqual(packets.count(ServerProt.UPDATE_INV_STOPTRANSMIT), int(action != "logout"))
                if action == "reopen":
                    self.assertLess(packets.index(ServerProt.UPDATE_INV_STOPTRANSMIT),
                                    packets.index(ServerProt.UPDATE_INV_FULL))
                    self.assertLess(packets.index(ServerProt.UPDATE_INV_FULL), packets.index(ServerProt.IF_OPENSUB))
                else:
                    self.assertNotIn(602, self.player.ui.events)
                    self.assertIsNone(self.player.main_modal_data)
                self.assertEqual(chest[0], (995, 100_000))
                self.assertTrue(self.player.toa_retrieval_locked)

    def test_retrieval_packs_only_remaining_copies_and_updates_changed_slots(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        first, second = [item_stack(4151, 1, {"charges": value}) for value in (3, 7)]
        chest[:4] = [(385, 1), first, second, (379, 1)]
        self.claim()
        packets = self.retrieval_click(3, 2, 0, 385)
        self.assertIs(chest[0], first)
        self.assertIs(chest[1], second)
        self.assertEqual(chest[2], (379, 1))
        self.assertIsNone(chest[3])
        self.assertEqual(packets[1], encode_inv_partial(525, chest, [0, 1, 2, 3])[:2])
        self.inv[1:27] = [(379, 1)] * 26
        self.retrieval_click()
        self.assertEqual(item_meta(self.inv[27]), {"charges": 3})
        self.assertIs(chest[0], second)
        self.assertEqual(chest[1], (379, 1))
        self.assertEqual(chest.occupied_space(), 2)

    def test_retrieval_survives_logout_and_collects_only_what_fits(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        self.assertEqual(len(chest), 120)
        chest[0] = item_stack(385, 1, {"charges": 7})
        chest[119] = (385, 1)
        self.inv[:27] = [(379, 1)] * 27
        self.reload_retrieval()
        self.retrieval_click()
        self.assertIsNone(self.inv[27])
        self.player.packet_writer.reset_mock()
        self.claim()
        self.assertIn(525, self.player.inv_transmitted)
        self.retrieval_click()
        self.assertEqual(item_meta(self.inv[27]), {"charges": 7})
        self.assertEqual(self.player.invs[525][0], (385, 1))
        self.reload_retrieval()
        self.inv[2] = None
        self.claim()
        self.retrieval_click(3, 2, 0, 385)
        self.assertEqual(self.inv[2], (385, 1))
        self.assertTrue(self.player.invs[525].is_empty())
        self.assertNotIn(525, self.player.inv_transmitted)

    def test_retrieval_browser_actions_require_open_chest_and_authorized_slots(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        get_inv(self.player, 525)[119] = (385, 1)
        self.player.packet_writer.reset_mock()
        self.claim()
        ui = BrowserWidgetActions()
        for call in self.player.packet_writer.send_raw.call_args_list:
            protocol, payload = call.args
            ui.record(_UI_PACKET_TYPES[protocol[0]], payload)
        for component, op, slot, allowed in (
                (6, 1, -1, True), (10, 1, -1, True), (3, 2, 119, True),
                (3, 9, 0, True), (3, 10, 0, True), (3, 2, 120, False), (3, 3, 0, False)):
            with self.subTest(component=component, op=op, slot=slot):
                self.assertEqual(ui.allows_action(602 << 16 | component, op, slot,
                                                  self.server.bus, self.player), allowed)

        async def socket():
            for obj in (379, 385):
                yield json.dumps({"type": "widget_action", "uid": 602 << 16 | 3,
                                  "op": 2, "slot": 119, "itemId": obj})

        native = AsyncMock()
        asyncio.run(relay_input(socket(), native, self.player, self.server, ui))
        stale, current = native.if_buttonx.await_args_list
        self.send_inputs(self.player, client_encoders.if_buttonx(*stale.args))
        self.assertIsNone(self.inv[0])
        self.send_inputs(self.player, client_encoders.if_buttonx(*current.args))
        self.assertEqual(self.inv[0], (385, 1))
        for call in self.player.packet_writer.send_raw.call_args_list:
            protocol, payload = call.args
            ui.record(_UI_PACKET_TYPES[protocol[0]], payload)
        self.assertFalse(ui.allows_action(602 << 16 | 3, 2, 0, self.server.bus, self.player))

    def test_hardcore_wipe_stores_after_raid_cleanup(self):
        instance, _, member = self.start_het("Hardcore Run")
        self.toa.default_leave_flow(member)
        self.inv[:5] = [(385, 1)] * 5
        self.inv[6] = (27351, 5)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertEqual(self.inv.occupied_space(), 3)
        self.assertEqual(self.player.invs[525][:2], [(385, 1)] * 2)
        self.reload_retrieval()
        self.claim()
        self.retrieval_click()
        self.assertEqual(self.inv[:5], [(385, 1)] * 5)

    def test_hardcore_protect_item_survives_prayer_reset(self):
        _, _, member = self.start_het("Hardcore Run")
        self.toa.default_leave_flow(member)
        self.inv[:5] = [(385, 1)] * 5
        self.player.varps.set_varbit(4112, 1)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertFalse(self.player.varps.get_varbit(4112))
        self.assertEqual(self.inv.occupied_space(), 4)
        self.assertEqual(self.player.invs[525].occupied_space(), 1)

    def test_limited_challenge_logout_stores_before_save_with_attempts_left(self):
        instance, _, member = self.start_het("Softcore Run")
        self.inv[:5] = [(385, 1)] * 5
        self.player.worn[3] = item_stack(4151, 1, {"charges": 15})
        self.reload_retrieval()
        self.assertFalse(instance.toa_raid.tombs_failure)
        self.assertTrue(self.player.worn.is_empty())
        self.assertEqual(self.inv[0], (4151, 1))
        self.assertEqual(item_meta(self.inv[0]), {"charges": 15})
        self.assertEqual(self.player.invs[525].occupied_space(), 3)

    def test_retrieval_ultimate_keeps_only_bonds_and_merges_lost_stacks(self):
        self.start_het("Softcore Run")
        self.player.varps.set_varbit(1777, 2)
        self.inv[:4] = [(13190, 1), (385, 1), (995, 60_000), (995, 50_000)]
        self.manager.handle_logout(self.player)
        self.assertEqual(self.inv.occupied_space(), 1)
        self.assertEqual(self.inv[0], (13190, 1))
        self.assertEqual(self.player.invs[525][:2], [(385, 1), (995, 110_000)])
        self.assertTrue(self.player.toa_retrieval_locked)

    def test_retrieval_voluntary_exit_preserves_carried_items_and_previous_chest(self):
        self.start_het("Hardcore Run")
        self.inv[:5] = [(385, 1)] * 5
        chest = get_inv(self.player, 525)
        chest[:3] = [(379, 1), (385, 1), (379, 1)]
        self.toa.default_leave_flow(self.player)
        self.assertEqual(self.inv.occupied_space(), 5)
        self.claim()
        self.assertIn(social_codecs.game_message("The value of Lobster x 1 is 70 coins."),
                      self.retrieval_click(3, 9, 0, 379))
        self.assertIn(social_codecs.game_message(self.defs.objs[379].desc),
                      self.retrieval_click(3, 10, 0, 379))
        self.retrieval_click(3, 2, 0, 379)
        self.assertEqual(self.inv[5:7], [(379, 1)] * 2)
        self.assertEqual(chest[0], (385, 1))
        self.assertEqual(chest.occupied_space(), 1)

    def test_retrieval_fee_uses_unit_price_for_protection_and_stack_total_for_payment(self):
        _, _, member = self.start_het("Hardcore Run")
        self.toa.default_leave_flow(member)
        self.inv[:4] = [(385, 1)] * 3 + [(995, 100_000)]
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.reload_retrieval()
        self.assertEqual(self.player.invs[525][0], (995, 100_000))
        self.inv[3] = (995, 400)
        bank = get_inv(self.player, 95)
        bank[0] = (995, 599)
        bank.clear_modified()
        self.claim()
        self.assertEqual(self.player.varps.get_varp(261), 39)
        self.retrieval_click(3, 2, 0, 995)
        self.retrieval_click()
        self.assertEqual(self.inv[3], (995, 400))
        self.assertEqual(bank[0], (995, 599))
        self.assertFalse(bank.modified)
        self.assertFalse(self.inv.modified)
        self.assertTrue(self.player.toa_retrieval_locked)
        bank[0] = (995, 700)
        delay(self.player, 1)
        self.retrieval_click()
        self.assertEqual(self.inv[3], (995, 400))
        self.assertEqual(bank[0], (995, 700))
        process_queues(self.player)
        self.retrieval_click()
        self.assertIsNone(self.inv[3])
        self.assertEqual(bank[0], (995, 100))
        self.assertEqual(self.player.varps.get_varp(261), 38)
        self.reload_retrieval()
        self.claim()
        self.retrieval_click()
        self.assertEqual(self.inv[3], (995, 100_000))
        self.assertTrue(self.player.invs[525].is_empty())

    def test_retrieval_unlock_debits_exactly_once_from_either_container(self):
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        self.store.defs.update(loaded_dumps().varbit_defs)
        bank = get_inv(self.player, 95)
        for carried in (True, False):
            with self.subTest(carried=carried):
                chest[0] = (995, 100_000)
                self.player.toa_retrieval_locked = True
                self.inv[0] = (995, 1_000) if carried else None
                bank[:2] = [(995, 400), item_stack(995, 700, {"tag": 1})]
                bank.clear_modified()
                self.claim()
                packets = self.retrieval_click()
                self.assertFalse(self.player.toa_retrieval_locked)
                self.assertIsNone(self.inv[0])
                self.assertEqual(chest[0], (995, 100_000))
                self.assertEqual(bank[:2], [(995, 400), (995, 700)] if carried else [(995, 100), None])
                self.assertEqual(item_meta(bank[1 if carried else 0]), {"tag": 1})
                self.assertEqual(bool(bank.modified), not carried)
                self.assertEqual(any(p[0] == ServerProt.UPDATE_INV_PARTIAL for p in packets), carried)
                self.retrieval_click()
                self.assertTrue(chest.is_empty())
                self.assertEqual(self.inv[0], (995, 100_000))
                self.assertEqual(bank[0], (995, 400 if carried else 100))

    def test_retrieval_tiers_cap_and_iron_discount(self):
        self.enter_toa()
        chest = get_inv(self.player, 525)
        for mode, expected in ((0, 500_000), (1, 250_000), (2, 500_000)):
            with self.subTest(mode=mode):
                self.player.varps.set_varbit(1777, mode)
                chest[:6] = [(995, 10_000_000)] * 6
                self.assertEqual(self.toa.retrieval.fee(self.player, chest), expected)
        chest[:6] = [(995, amount) for amount in (99_999, 100_000, 1_000_000, 10_000_000, 1, 1)]
        self.assertEqual(self.toa.retrieval.fee(self.player, chest), 111_000)

    def test_retrieval_discard_rejects_stale_and_cancelled_answers(self):
        self.inputs.packet_registry = self.server.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.server.bus, self.server.packet_registry)
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        for reason in ("metadata", "equal", "reorder", "added", "death", "chest", "modal", "logout"):
            with self.subTest(reason=reason):
                chest = get_inv(self.player, 525)
                chest[:3] = [item_stack(4151, 1, {"charges": 3}), (995, 100_000), None]
                self.player.toa_retrieval_locked = True
                self.claim()
                self.retrieval_click(10)
                self.assertTrue(self.player.toa_retrieval_locked)
                self.assertTrue(self.player.ui.contains_modal(219))
                if reason == "metadata":
                    item_meta(chest[0])["charges"] = 1
                elif reason == "equal":
                    chest[0] = item_stack(4151, 1, {"charges": 3})
                elif reason == "reorder":
                    chest[0], chest[1] = chest[1], chest[0]
                elif reason == "added":
                    chest[2] = (385, 1)
                elif reason == "death":
                    self.server.bus.publish_unbound("player_death_finish", session=self.player)
                    self.assertTrue(chest.is_empty())
                    chest[0] = (995, 200_000)
                    self.player.toa_retrieval_locked = True
                elif reason == "chest":
                    del self.player.invs[525]
                    get_inv(self.player, 525)[:] = list(chest)
                elif reason == "modal":
                    if_open_main_modal(self.player, 212)
                else:
                    PlayerLogoutProcess({}, Mock(), bus=self.server.bus).queue_logout(self.player)
                current = self.player.invs[525]
                before = list(current)
                if reason != "logout":
                    self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, 1))
                self.assertFalse(self.player.ui.contains_modal(219))
                self.assertEqual(list(current), before)
                if reason == "metadata":
                    self.assertEqual(item_meta(current[0]), {"charges": 1})
                self.assertTrue(self.player.toa_retrieval_locked)

    def test_retrieval_overflow_and_discard_confirmation(self):
        self.inputs.packet_registry = self.server.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.server.bus, self.server.packet_registry)
        self.enter_toa()
        self.toa.default_leave_flow(self.player)
        chest = get_inv(self.player, 525)
        chest[0] = (995, 5)
        self.inv[0] = (995, 2_147_483_647)
        self.claim()
        self.retrieval_click()
        self.assertEqual(chest[0], (995, 5))
        self.retrieval_click(10, slot=0)
        self.retrieval_click(10, obj=995)
        self.retrieval_click(10, op=2)
        self.assertFalse(self.player.ui.contains_modal(219))
        self.retrieval_click(10)
        self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, 2))
        self.assertEqual(chest[0], (995, 5))
        self.retrieval_click(10)
        self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, 1))
        self.assertTrue(chest.is_empty())
        self.assertFalse(self.player.toa_retrieval_locked)
        chest[0] = (995, 100_000)
        self.player.toa_retrieval_locked = True
        self.send_inputs(self.player, client_encoders.resume_pause_button(219 << 16 | 1, 1))
        self.assertEqual(chest[0], (995, 100_000))
        self.assertTrue(self.player.toa_retrieval_locked)

    def test_retrieval_replaces_old_chest_and_normal_death_discards_it(self):
        _, _, member = self.start_het("Hardcore Run")
        self.toa.default_leave_flow(member)
        get_inv(self.player, 525)[0] = (379, 1)
        self.server.combat_system.equip_ctx = EquipCtx(EquipmentDefs(self.defs), self.server, None, None, None)
        self.player.worn[3] = (4151, 1)
        self.inv[:5] = [(385, 1)] * 4 + [(13190, 1)]
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertEqual(self.inv[:4], [(13190, 1), (4151, 1), (385, 1), (385, 1)])
        self.assertTrue(self.player.worn.is_empty())
        self.assertEqual(self.player.player_info_state.worn_objs, [None] * 12)
        chest = self.player.invs[525]
        self.assertEqual(chest[:2], [(385, 1)] * 2)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(12)
        self.assertTrue(chest.is_empty())

    def test_retrieval_missing_definition_preserves_both_inventories(self):
        self.start_het("Hardcore Run")
        self.inv[:5] = [(385, 1)] * 5
        self.server.obj_types.clear()
        chest = get_inv(self.player, 525)
        chest[0] = (379, 1)
        with self.assertLogs("rsprox.content.bosses.toa", "WARNING"):
            self.manager.handle_logout(self.player)
        self.assertEqual(self.inv[:5], [(385, 1)] * 5)
        self.assertEqual(chest[0], (379, 1))

    def test_hardcore_death_exhausts_attempt_and_ejects_party(self):
        instance, room, member = self.start_het("Hardcore Run")
        instance.toa_raid.get_player("member").is_ghost = True
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(9)
        self.assertTrue(instance.toa_raid.tombs_failure)
        self.advance_death(3)
        self.assertIsNone(self.inv[0])
        self.assertIsNone(self.player.player_info_state.npc_transformation)
        for player in (self.player, member):
            self.assertIsNone(self.manager.session_for_player(player))
            self.assertEqual((player.cur_x, player.cur_z, player.cur_level), instance.spec.exit_coord)

    def test_death_in_main_hall_uses_entry_without_ghosting(self):
        instance = self.enter_toa()
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(9)
        x, z = (self.player.cur_x, self.player.cur_z)
        self.assertIn(x, range(3550, 3553))
        self.assertEqual(z, 5161)
        self.assertFalse(instance.toa_raid.get_player("tester").is_ghost)
        self.assertEqual(instance.toa_raid.total_deaths, 1)

    def test_room_completed_during_death_uses_challenge_spawn(self):
        instance, room, member = self.start_het()
        apply_typeless_hit(self.player, self.player.hp)
        room.stage = toa_scaling.EncounterStage.COMPLETED
        self.advance_death(9)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3667, 5280))
        self.assertFalse(instance.toa_raid.get_player("tester").is_ghost)

    def test_teardown_during_death_keeps_exit_location(self):
        instance, room, member = self.start_het()
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(2)
        self.manager.destroy(instance)
        self.advance_death(7)
        self.assertEqual((self.player.cur_x, self.player.cur_z, self.player.cur_level), instance.spec.exit_coord)
        self.assertEqual(self.player.hp, self.player.max_hp)
        self.assertEqual(instance.toa_raid.total_deaths, 0)

    def test_room_change_during_death_does_not_teleport_back(self):
        instance, room, member = self.start_het()
        apply_typeless_hit(self.player, self.player.hp)
        self.move_party(instance, "nexus")
        destination = self.player.cur_x, self.player.cur_z
        self.advance_death(9)
        self.assertEqual((self.player.cur_x, self.player.cur_z), destination)
        self.assertEqual(self.player.hp, self.player.max_hp)
        self.assertEqual(instance.toa_raid.total_deaths, 0)

    def test_wipe_does_not_follow_room_change(self):
        instance, room, member = self.start_het()
        self.toa.default_leave_flow(member)
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(7)
        self.toa._build_room(instance, "nexus")
        self.advance_death(2)
        self.assertEqual(instance.toa_raid.team_deaths, 0)

    def test_resolved_death_then_logout_cannot_double_count_or_repeat_wipe(self):
        instance, room, member = self.start_het()
        raid = instance.toa_raid
        raid.get_player("member").is_ghost = True
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(7)
        self.manager.handle_logout(self.player)
        self.advance_death(3)
        self.assertIsNone(self.player.player_info_state.npc_transformation)
        self.assertEqual((raid.total_deaths, raid.team_deaths), (1, 1))
        self.assertNotIn("tester", raid.player_states)
        self.assertFalse(raid.get_player("member").is_ghost)

    def test_logout_during_death_only_counts_challenge_logout(self):
        instance, room, member = self.start_het()
        apply_typeless_hit(self.player, self.player.hp)
        self.advance_death(2)
        logout = PlayerLogoutProcess(self.server._players, Mock(), bus=self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.manager.process_tick(110)
        self.assertEqual(instance.toa_raid.total_deaths, 1)
        self.assertNotIn("tester", instance.toa_raid.player_states)
        self.assertEqual((self.player.cur_x, self.player.cur_z, self.player.cur_level), instance.spec.exit_coord)

    def test_challenge_logout_counts_once_before_save_and_keeps_member_in_room(self):
        instance, room, member = self.start_het()
        raid = instance.toa_raid
        self.inv[3] = (27343, 1)
        self.inv[4] = (27351, 5)
        self.click((3, 27343))
        snapshots = []

        def snapshot(session, **_):
            self.assertIsNone(_get_inv(session)[4])
            snapshots.append((self.manager.session_for_player(session) is instance,
                              session.username.lower() in raid.original_players,
                              (session.cur_x, session.cur_z, session.cur_level),
                              session.salt_until, session.stats[STAT_ATTACK][0], raid.total_deaths))

        self.assertIs(self.manager.session_for_player(self.player), instance)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3680, 5280))
        self.server.bus.subscribe_unbound("session_logout", snapshot)
        logout = PlayerLogoutProcess(self.server._players, Mock(), Mock(save=snapshot), self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.assertEqual(snapshots, [(False, False, instance.spec.exit_coord, 0, 1, 1)] * 2)
        self.assertEqual(raid.team_deaths, 0)
        self.assertNotIn(525, self.player.invs)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.STARTED)
        self.assertEqual(instance.occupants, {"member"})
        member.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
            "<col=ff0000>tester</col> has logged out. Total deaths: <col=ff0000>1</col>."), context="INSTANCE_MES")

    def test_challenge_logout_resets_room_for_remaining_ghost(self):
        instance, room, member = self.start_het()
        raid = instance.toa_raid
        raid.get_player("member").is_ghost = True
        self.manager.handle_logout(self.player)
        self.assertEqual(raid.team_deaths, 1)
        self.assertEqual(room.stage, toa_scaling.EncounterStage.NOT_STARTED)
        self.advance_death(3)
        self.assertFalse(raid.get_player("member").is_ghost)
        self.assertEqual(member.hp, member.max_hp)

    def test_challenge_logout_exhausts_hardcore_attempt(self):
        instance, room, member = self.start_het("Hardcore Run")
        raid = instance.toa_raid
        raid.get_player("member").is_ghost = True
        self.manager.handle_logout(self.player)
        self.assertTrue(raid.tombs_failure)
        self.advance_death(3)
        self.assertIsNone(self.manager.session_for_player(member))
        for player in (member, self.player):
            self.assertEqual((player.cur_x, player.cur_z, player.cur_level), instance.spec.exit_coord)

    def test_logout_outside_challenge_does_not_count_as_death(self):
        instance, room, member = self.start_het()
        self.manager.handle_logout(member)
        self.assertEqual(instance.toa_raid.total_deaths, 0)
        self.assertEqual(instance.toa_raid.team_deaths, 0)

    def test_logout_revokes_supply_access_before_relogin(self):
        instance = self.enter_toa()
        logout = PlayerLogoutProcess(self.server._players, Mock(), bus=self.server.bus)
        logout.queue_logout(self.player)
        logout.process()
        self.assertNotIn("tester", instance.occupants)
        self.assertIsNone(self.manager.session_for_id(instance.id))
        self.player = self.new_player("tester", 1)
        self.inv = _get_inv(self.player)
        self.assert_refused(27339)

    def test_teardown_revokes_access_even_at_the_old_tile(self):
        instance = self.enter_toa()
        tile = self.player.cur_x, self.player.cur_z
        self.manager.destroy(instance)
        self.player.cur_x, self.player.cur_z = tile
        self.assert_refused(27339)

    def test_honey_locust_restores_combat_stats_and_prayer_without_potion_bonuses(self):
        self.enter_toa("Dehydration")
        self.inv[1] = (6714, 1)
        self.inv[3] = (27351, 3)
        self.player.action_delay = self.server.tick + 1
        xp = xp_for_level(60) * 100
        for stat in (STAT_ATTACK, STAT_STRENGTH, STAT_RANGED, STAT_DEFENCE, STAT_MAGIC,
                     STAT_PRAYER, STAT_SAILING):
            self.player.stats[stat] = [10, xp]
        self.player.stats[STAT_DEFENCE][0] = 55
        self.player.stats[STAT_RANGED][0] = 70
        packets = self.click((3, 27351), (3, 27351))
        self.assertEqual(self.inv[3], (27351, 2))
        self.assertEqual(self.player.hp, 40)
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 32)
        for stat in (STAT_ATTACK, STAT_STRENGTH, STAT_MAGIC):
            self.assertEqual(self.player.stats[stat][0], 33)
        self.assertEqual(self.player.stats[STAT_DEFENCE][0], 60)
        self.assertEqual(self.player.stats[STAT_RANGED][0], 70)
        self.assertEqual(self.player.stats[STAT_SAILING][0], 10)
        self.assertEqual(self.player.food_delay_until, self.server.tick + 3)
        self.assertEqual(self.player.action_delay, self.server.tick + 4)
        self.assertIn(self.update(3), packets)
        self.assertIn(social_codecs.game_message("You eat the honey locust."), packets)
        self.assertNotIn(social_codecs.game_message("It heals some health."), packets)

    def test_on_a_diet_blocks_food_and_combo_food(self):
        self.enter_toa("On a Diet")
        for item in (385, 3144, 27351):
            self.assert_refused(item, "You've been prevented from consuming food within the Tombs of Amascut")
        self.inv[3] = (27315, 1)
        self.click((3, 27315))
        self.assertGreater(self.player.hp, 20)

    def test_dehydration_blocks_only_healing_potions(self):
        self.enter_toa("Dehydration")
        for item in (6685, 4421, 27315, 27347):
            self.assert_refused(item, "You've been prevented from drinking this potion within the Tombs of Amascut")
        self.inv[3] = (385, 1)
        self.click((3, 385))
        self.assertEqual(self.player.hp, 40)
        self.inv[3] = (27327, 1)
        self.click((3, 27327))
        self.assertEqual(self.inv[3], (27329, 1))

    def test_guthix_rest_returns_a_cup_and_keeps_its_custom_messages(self):
        self.inv[3] = (4421, 1)
        for item, result, message in (
            (4421, 4423, "The potion restores some energy."),
            (4423, 1980, "You have finished your potion."),
        ):
            packets = self.click((3, item))
            self.assertEqual(self.inv[3], (result, 1))
            self.assertEqual(packets[1:4], [
                social_codecs.game_message("You drink the herbal tea."),
                social_codecs.game_message(message),
                self.update(3),
            ])
            self.server.tick += 3
        self.assertEqual(self.player.run_energy, 60)
        self.assertEqual(self.player.hp, 30)
