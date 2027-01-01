from engine.world import current_world
from engine.game.loc_world import LocWorld
from engine.routefinder.collision_map import CollisionFlagMap
import asyncio
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.account.saver.account_saving_service import AccountSavingService
from api.combat.combat_commons.types import CombatState
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.config.refs import varbits
from api.inv_plugin.combat_equipment_ops import EquipCtx
from api.parsers.entity_defs import EntityDefs
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.stats.stats import (
    STAT_CONSTRUCTION, STAT_CRAFTING, STAT_FARMING, STAT_FISHING, STAT_HUNTER,
    STAT_IDS, STAT_MAGIC, STAT_STRENGTH, init_stats, xp_for_level,
)
from content.bosses.zulrah.instance import EXIT_SCROLL, ZUL_ANDRA, ZulrahInstanceScript
from content.interfaces.equipment_tab import EquipmentTabPlugin
from content.items.skillcapes import SkillcapePlugin, is_wearing_cape
from content.skills.construction.construction import ConstructionPlugin, FurnitureItem
from content.skills.construction.rooms import portal_nexus
from content.transports.fairy_ring import FairyRingScript
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game import teleport
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import INV_WORN, _get_inv, get_inv
from engine.game.item import item_stack
from engine.game.movement import telejump
from engine.game.player_queue import (
    delay, has_action, is_delayed, process_queues, queue_at_tick, tick_action_deadline, weak_queue,
)
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_area_processor import process_player_areas
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_session import PlayerSession
from net import client_encoders, effect_codecs, player_codecs, social_codecs
from net import zone_codecs as zones
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt
from net.player_info import PlayerInfoState
from net.protocol import encode_inv_full
from tests.fixtures import DUMPS, loaded_dumps


class TeleportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = EntityDefs(DUMPS).load()
        cls.store = VarbitStore()
        cls.store.defs.update(loaded_dumps().varbit_defs)

    def setUp(self):
        self.enterContext(patch.object(current_world(), "teleport_validators", []))
        self.bus = EventBus()
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.ground = GroundObjRegistry()
        self.enterContext(patch("engine.game.ground_obj.get_ground_objs", return_value=self.ground))
        combat = Mock(inv_comp=(149, 0), worn_slot_comps={1: (387, 16), 3: (387, 18)})
        server = SimpleNamespace(bus=self.bus, tick=100, packet_registry=PacketHandlerRegistry(),
                                 persistence_registry=Mock(), combat_system=combat, npc_world=Mock())
        server.combat_system.equip_ctx = EquipCtx(EquipmentDefs(self.defs), server, None, None, None)
        dialogs.register_dialog_packets(self.bus, server.packet_registry)
        PluginScan("api.inv_plugin").start(self.bus, server)
        combat.equipment_slot_comps = {1: (84, 11)}
        EquipmentTabPlugin().startup(self.bus, server)
        SkillcapePlugin().startup(self.bus, server)
        portal_nexus.register_interactions(self.bus)
        FairyRingScript().startup(self.bus, server)
        self.shrine = ZulrahInstanceScript()
        self.shrine.manager = Mock()
        self.shrine.configure(self.bus, server)
        dispatcher = InteractionDispatcher(self.defs, None)
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock(),
                                         packet_registry=server.packet_registry)

    def player(self):
        player = PlayerSession("tester", 1, None, None, None, Mock(), fully_ready=True,
                               packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.incoming_packets = deque()
        player.combat = CombatState()
        player.stats = init_stats()
        get_inv(player, INV_WORN)
        player.ui = InterfaceState()
        player.ui.open_overlay(387, 161, 80)
        player.varps = PlayerVarps(self.store)
        player.build_center_x, player.build_center_z = player.cur_x, player.cur_z
        return player

    def send(self, player, packet):
        opcode, payload = packet
        player.incoming_packets.append((opcode[0], payload))
        self.inputs.process(player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def click_loc(self, player, loc, op):
        self.send(player, client_encoders.oploc(op, loc, player.cur_x + 1, player.cur_z))
        process_interaction(player, Mock(), self.bus, 100)

    def choose(self, player, option):
        self.assertTrue(player.ui.contains_modal(219))
        self.send(player, client_encoders.resume_pause_button(219 << 16 | 1, option))
        self.assertFalse(player.ui.contains_modal(219))

    def test_ring_loc_to_log_confirmation_and_arrival(self):
        player = self.player()
        self.click_loc(player, 29495, 2)
        self.assertEqual(player.open_modal_ifaces, [398, 381])
        self.send(player, client_encoders.if_buttonx(381 << 16 | 16, 1, -1, -1))
        self.send(player, client_encoders.if_buttonx(398 << 16 | 26, 1, -1, -1))
        self.assertEqual(player.player_info_state.pending_seq, (3265, 30))
        for _ in range(3):
            process_queues(player)
        self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2700, 3247, 0))
        self.assertEqual(player.varps.get_varbit(5374), 2)

    def test_held_input_cannot_replace_a_cape_teleport(self):
        player = self.player()
        inv = _get_inv(player)
        inv[2:6] = [(9750, 1), (9774, 1), (13280, 1), (1323, 1)]
        player.stats[STAT_STRENGTH] = [99, xp_for_level(99) * 100]
        teleport_click = client_encoders.if_buttonx(149 << 16, 4, 2, 9750)
        search = client_encoders.if_buttonx(149 << 16, 4, 3, 9774)
        self.send(player, teleport_click)
        process_queues(player)
        snapshot = inv[:]
        for name, packet in (
            ("search", search), ("repeat", teleport_click),
            ("max search", client_encoders.if_subop(149 << 16, 6, 4, 13280, 1)),
            ("max spellbook", client_encoders.if_subop(149 << 16, 4, 4, 13280, 2)),
            ("equip", client_encoders.if_buttonx(149 << 16, 3, 5, 1323)),
            ("drop", client_encoders.if_buttonx(149 << 16, 7, 2, 9750)),
            ("drag", client_encoders.if_buttond(149 << 16, 2, 3, 9750, 9774)),
        ):
            with self.subTest(name=name):
                player.packet_writer.reset_mock()
                self.send(player, packet)
                self.assertEqual(inv[:], snapshot)
                self.assertIsNone(player.worn[3])
                self.assertEqual(player.varps.get_varbit(varbits.spellbook), 0)
                self.assertEqual(player.player_info_state.pending_seq, (714, 0))
                self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list],
                                 [encode_inv_full(93, inv)[:2]])
        with patch.object(teleport, "telejump", wraps=telejump) as jump:
            process_queues(player)
            jump.assert_not_called()
            process_queues(player)
            process_queues(player)
            jump.assert_called_once_with(player, 2846, 3541, 0)
        self.assertFalse(is_delayed(player))
        self.assertEqual((player.cur_x, player.cur_z), (2846, 3541))
        self.assertFalse(self.ground.find_at(3222, 3218))
        self.send(player, search)
        self.assertEqual(inv[0], (227, 1))
        self.assertEqual(player.player_info_state.pending_seq, (1376, 0))

    def test_examine_preserves_dialogue_and_blocked_click_only_closes_it(self):
        player = self.player()
        inv = _get_inv(player)
        inv[2] = (9774, 1)
        callback = Mock()
        dialogs.choice_dialog(player, "Choose", ["Yes"], callback)
        weak_queue(player, "catch", 5, Mock())
        action = player.interaction = SimpleNamespace()
        delay(player, 1)
        player.packet_writer.reset_mock()
        self.send(player, client_encoders.if_buttonx(149 << 16, 10, 2, 9774))
        self.assertTrue(player.ui.contains_modal(219))
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list],
                         [social_codecs.game_message(EquipmentDefs(self.defs).examine(9774))])
        self.send(player, client_encoders.if_buttonx(149 << 16, 4, 2, 9774))
        self.assertFalse(player.ui.contains_modal(219))
        self.send(player, client_encoders.resume_pause_button(219 << 16 | 1, 1))
        callback.assert_not_called()
        self.assertIs(player.interaction, action)
        self.assertTrue(has_action(player, "catch"))
        self.assertTrue(is_delayed(player))
        self.assertIsNone(inv[0])

    def test_worn_remove_and_drop_recheck_access_without_interrupting_combat_cooldown(self):
        player = self.player()
        player.action_delay = 105
        inv = _get_inv(player)
        inv[3] = (1323, 1)
        self.send(player, client_encoders.if_buttonx(149 << 16, 3, 3, 1323))
        self.assertIsNone(inv[3])
        self.assertEqual(player.worn[3], (1323, 1))
        remove = client_encoders.if_buttonx(387 << 16 | 18, 1)
        delay(player, 1)
        player.packet_writer.reset_mock()
        self.send(player, remove)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list],
                         [encode_inv_full(INV_WORN, player.worn)[:2]])
        self.assertEqual(player.worn[3], (1323, 1))
        process_queues(player)
        self.send(player, remove)
        self.assertIsNone(player.worn[3])
        self.assertEqual(inv[0], (1323, 1))
        drop = client_encoders.if_buttonx(149 << 16, 7, 0, 1323)
        self.send(player, drop)
        self.send(player, drop)
        self.assertIsNone(inv[0])
        self.assertEqual(len(self.ground.find_at(player.cur_x, player.cur_z)), 1)
        self.assertEqual(player.action_delay, 105)

    def test_max_cape_equipment_swap(self):
        player = self.player()
        inv = _get_inv(player)
        inv[2:4] = [(13280, 1), (9789, 1)]
        self.send(player, client_encoders.if_buttonx(149 << 16, 2, 2, 13280))
        self.assertIsNone(inv[2])
        self.assertEqual(player.worn[1], (13342, 1))
        self.assertTrue(is_wearing_cape(player, "smithing"))
        self.send(player, client_encoders.if_buttonx(149 << 16, 3, 3, 9789))
        self.assertEqual(inv[3], (13280, 1))
        self.assertEqual(player.worn[1], (9789, 1))
        self.assertFalse(is_wearing_cape(player, "smithing"))

    def test_saved_cape_forms_preserve_metadata_on_removal(self):
        for held, worn in ((13280, 13342), (9771, 13340), (9772, 13341)):
            for obj in (held, worn):
                with self.subTest(saved=obj):
                    player = self.player()
                    row = {"slot": 1, "obj": obj, "count": 1, "meta": {"test": 42}}
                    CharacterApplier().apply(player, {"invs": [{"type": INV_WORN, "objs": [row]}]})
                    self.assertEqual(player.worn[1], (worn, 1))
                    self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 1))
                    self.assertIsNone(player.worn[1])
                    self.assertEqual(_get_inv(player)[0], (held, 1))
                    self.assertEqual(_get_inv(player)[0].meta, {"test": 42})

    def test_cape_portal_submenus_use_their_own_one_based_rows_without_a_house(self):
        portals = (
            (2954, 3224), (2894, 3465), (3340, 3004), (1744, 3517), (1422, 2965),
            (2670, 3632), (2758, 3178), (2544, 3095), (3239, 6076),
        )
        for cape, op, first, worn in (
            (9789, 4, 2, False), (9790, 4, 2, False), (13280, 3, 11, False),
            (9789, 3, 2, True), (9790, 3, 2, True), (13342, 6, 2, True),
        ):
            for row, (x, z) in enumerate(portals, first):
                with self.subTest(cape=cape, row=row, worn=worn):
                    player = self.player()
                    if cape in (9789, 9790):
                        player.stats[STAT_CONSTRUCTION] = [98, xp_for_level(99) * 100]
                    if worn:
                        container, slot = player.worn, 1
                        click = client_encoders.if_subop(387 << 16 | 16, op, 65535, 65535, row)
                    else:
                        container, slot = _get_inv(player), 2
                        click = client_encoders.if_subop(149 << 16, op, slot, cape, row)
                    container[slot] = (cape, 1)
                    self.send(player, click)
                    self.assertEqual(player.action_delay, 105)
                    self.assertFalse(player.ui.contains_modal(219))
                    for _ in range(2):
                        process_queues(player)
                        self.assertIsNone(player.player_info_state.pending_teleport)
                    process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (x, z, 0))
                    self.assertIsNone(getattr(player, "poh_house", None))
                    self.assertEqual(container[slot], (cape, 1))
                    self.send(player, click)
                    self.assertFalse(is_delayed(player))

    def test_worn_agility_cape_stamina_uses_the_same_daily_charge_as_held(self):
        for held, worn in ((9771, 13340), (9772, 13341)):
            with self.subTest(cape=held):
                player = self.player()
                player.run_energy = 5
                _get_inv(player)[2] = (held, 1)
                self.send(player, client_encoders.if_buttonx(149 << 16, 3, 2, held))
                self.assertEqual(player.worn[1], (worn, 1))
                self.assertEqual(self.defs.objs[worn].params["param_452"], "Stamina Boost")
                self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 3))
                self.assertEqual(player.run_energy, 100)
                self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 200)
                self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 1))
                player.run_energy = 37
                self.assertEqual(_get_inv(player)[0], (held, 1))
                self.send(player, client_encoders.if_buttonx(149 << 16, 4, 0, held))
                self.assertEqual(player.run_energy, 37)

    def test_worn_skillcape_boosts_from_equipment_menu(self):
        xp = xp_for_level(99) * 100 + 37
        for skill, first in (
            ("crafting", 9780), ("attack", 9747), ("strength", 9750), ("defence", 9753),
            ("ranged", 9756), ("magic", 9762), ("runecraft", 9765), ("agility", 9771),
            ("herblore", 9774), ("thieving", 9777), ("fletching", 9783), ("slayer", 9786),
            ("construction", 9789), ("mining", 9792), ("smithing", 9795), ("fishing", 9798),
            ("cooking", 9801), ("firemaking", 9804), ("woodcutting", 9807), ("farming", 9810),
            ("hunter", 9948), ("sailing", 31288),
        ):
            stat = STAT_IDS[skill]
            for cape in (first, first + (2 if skill == "sailing" else 1)):
                with self.subTest(skill=skill, cape=cape):
                    player = self.player()
                    player.stats[stat] = [99, xp]
                    _get_inv(player)[2] = (cape, 1)
                    self.send(player, client_encoders.if_buttonx(149 << 16, 3, 2, cape))
                    worn = player.worn[1][0]
                    self.assertEqual(self.defs.objs[worn].params["param_451"], "Boost")
                    self.assertTrue(is_wearing_cape(player, skill))
                    player.packet_writer.reset_mock()
                    click = client_encoders.if_buttonx(387 << 16 | 16, 2)
                    self.send(player, click)
                    self.send(player, click)
                    self.assertEqual(player.stats[stat], [100, xp])
                    player.packet_writer.send_raw.assert_called_once()
                    self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                     player_codecs.update_stat(stat, 100, xp // 100))
                    self.assertEqual(player.action_delay, -1)
                    self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 1))
                    self.assertEqual(_get_inv(player)[0], (cape, 1))

    def test_crafting_boost_uses_base_level_and_existing_decay_clock(self):
        PluginScan("api.stats").start(self.bus, None)
        player = self.player()
        player.worn[1] = (9781, 1)
        click = client_encoders.if_buttonx(387 << 16 | 16, 2)
        player.stats[STAT_CRAFTING] = [99, xp_for_level(98) * 100]
        self.send(player, click)
        self.assertEqual(player.stats[STAT_CRAFTING][0], 99)
        self.assertIn(b"level of 99", player.packet_writer.send_raw.call_args.args[1])
        xp = xp_for_level(99) * 100
        player.boost_restore_clock = 1
        for level, expected in ((95, 96), (104, 104), (99, 100)):
            player.stats[STAT_CRAFTING] = [level, xp]
            self.send(player, click)
            self.assertEqual(player.stats[STAT_CRAFTING], [expected, xp])
        self.bus.publish_unbound("player_tick", session=player, tick=100)
        self.assertEqual(player.stats[STAT_CRAFTING], [99, xp])

    def test_worn_boost_rejects_stale_and_blocked_clicks(self):
        for reason in ("stale", "modal", "delayed", "closed"):
            with self.subTest(reason=reason):
                player = self.player()
                player.worn[1] = (9780, 1)
                player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
                if reason == "modal":
                    player.ui.open_modal(12, 161, 16)
                elif reason == "delayed":
                    delay(player, 1)
                elif reason == "closed":
                    player.ui.close_overlay(387)
                obj = 9781 if reason == "stale" else -1
                self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 2, -1, obj))
                self.assertEqual(player.stats[STAT_CRAFTING][0], 99)

    def test_ordinary_cape_teleports_require_base_level_and_share_landings(self):
        for cape, stat, button, row, worn_op, landing in (
            (9750, STAT_STRENGTH, 4, None, 3, (2846, 3541)),
            (9798, STAT_FISHING, 4, None, 3, (2611, 3393)),
            (9798, STAT_FISHING, 6, None, 4, (2501, 3488)),
            (9780, STAT_CRAFTING, 4, None, 3, (2933, 3285)),
            (9810, STAT_FARMING, 4, None, 3, (1248, 3718)),
            (9948, STAT_HUNTER, 4, 1, 3, (1558, 3046)),
            (9948, STAT_HUNTER, 4, 2, 4, (2525, 2916)),
            (9948, STAT_HUNTER, 4, 3, 5, (3138, 3783)),
        ):
            for item in (cape, cape + 1):
                for worn in (False, True):
                    with self.subTest(item=item, worn=worn, op=worn_op):
                        player = self.player()
                        _get_inv(player)[2] = (item, 1)
                        player.stats[stat] = [99, xp_for_level(99) * 100]
                        if worn:
                            self.send(player, client_encoders.if_buttonx(149 << 16, 3, 2, item))
                            self.assertEqual(player.worn[1], (item, 1))
                            click = client_encoders.if_buttonx(387 << 16 | 16, worn_op)
                        elif row:
                            click = client_encoders.if_subop(149 << 16, button, 2, item, row)
                        else:
                            click = client_encoders.if_buttonx(149 << 16, button, 2, item)
                        player.stats[stat] = [99, xp_for_level(98) * 100]
                        self.send(player, click)
                        self.assertEqual(player.action_delay, -1)
                        self.assertIn(b"level of 99", player.packet_writer.send_raw.call_args.args[1])
                        player.stats[stat] = [98, xp_for_level(99) * 100]
                        self.send(player, click)
                        if stat == STAT_FARMING:
                            self.assertEqual(player.action_delay, -1)
                            self.assertIn(b"Great Kourend", player.packet_writer.send_raw.call_args.args[1])
                            player.varps.set_varbit(4897, 1)
                            self.send(player, click)
                        self.assertEqual(player.action_delay, 105)
                        for _ in range(3 if stat == STAT_CRAFTING else 2):
                            process_queues(player)
                            self.assertIsNone(player.player_info_state.pending_teleport)
                        process_queues(player)
                        self.assertEqual((player.cur_x, player.cur_z), landing)
                        self.send(player, click)
                        self.assertFalse(is_delayed(player))

    def test_kourend_visit_uses_final_position_and_survives_json_reload(self):
        player = self.player()
        player.varps.set_varp(1317, 37)
        player._login_varp_baseline = dict(player.varps.varps)
        main = PlayerMainProcess(self.bus, Mock(), Mock(), Mock())
        def arrive(session, *args):
            telejump(session, 1152, 3392, 3)
        with patch("engine.interact.interaction_processor.process_interaction", arrive):
            asyncio.run(main.process(player, 100))
        self.assertEqual(player.varps.get_varbit(4897), 1)
        telejump(player, 3222, 3218, 0)
        process_player_areas(player)
        with TemporaryDirectory() as directory:
            repository = CharacterRepository(Path(directory))
            self.assertTrue(AccountSavingService(repository).save(player))
            restored = self.player()
            CharacterApplier().apply_varps(restored, repository.load(player.username))
        self.assertEqual(restored.varps.get_varp(1317), 37 - (1 << 31))

    def test_kourend_edges_and_copied_zones(self):
        for x, z, expected in ((1151, 3392, 0), (1152, 3391, 0), (1919, 4095, 1),
                               (1920, 4095, 0), (1919, 4096, 0), (6432, 32, 1)):
            with self.subTest(x=x, z=z), patch("api.areas.get_region_manager") as manager:
                player = self.player()
                player.cur_x, player.cur_z = x, z
                manager.return_value.zone_copy_at.return_value = (144, 424, 0, 3)
                process_player_areas(player)
                self.assertEqual(player.varps.get_varbit(4897), expected)

    def test_stationary_areas_skip_world_lookup_but_plane_changes_do_not(self):
        player = self.player()
        with patch("engine.game.multiway_areas.in_multiway_area", side_effect=[True, False]) as lookup:
            process_player_areas(player)
            process_player_areas(player)
            self.assertEqual(lookup.call_count, 1)
            self.assertEqual(player.varps.get_varbit(4605), 1)
            player.cur_level = 1
            process_player_areas(player)
            lookup.assert_called_with(player.cur_x, player.cur_z, 1)
            self.assertEqual(player.varps.get_varbit(4605), 0)

    def test_stationary_instance_rechecks_source_and_combat_flag_independently(self):
        player = self.player()
        player.cur_x, player.cur_z = 6432, 32
        with (patch("api.areas.get_region_manager") as regions,
              patch.object(current_world(), "instance_manager") as instances):
            zone = regions.return_value.zone_copy_at
            room = instances.session_for_player.return_value
            zone.return_value = None
            room.spec.multiway = True
            process_player_areas(player)
            self.assertEqual(player.varps.get_varbit(4605), 1)
            self.assertEqual(player.varps.get_varbit(4897), 0)
            zone.return_value = (144, 424, 0, 3)
            process_player_areas(player)
            self.assertTrue(player.kourend_active)
            self.assertEqual(player.varps.get_varbit(4897), 1)
            instances.session_for_player.return_value = None
            process_player_areas(player)
            self.assertEqual(player.varps.get_varbit(4605), 0)
            self.assertTrue(player.kourend_active)
            zone.return_value = None
            process_player_areas(player)
            self.assertFalse(player.kourend_active)
            self.assertEqual(player.varps.get_varbit(4897), 1)

    def test_logout_clears_only_transient_area_bit_before_relogin_save(self):
        player = self.player()
        player.cur_x, player.cur_z = 1152, 3392
        player.varps.set_varbit(varbits.minimap_toggle, 1)
        with patch("engine.game.multiway_areas.in_multiway_area", return_value=True):
            process_player_areas(player)
        self.assertEqual(player.varps.get_varbit(4605), 1)
        with TemporaryDirectory() as directory:
            repository = CharacterRepository(Path(directory))
            logout = PlayerLogoutProcess({1: player}, Mock(), AccountSavingService(repository))
            with patch("api.player_output.output._flush_varps") as flush:
                logout.save_before_relogin(player)
                process_player_areas(player)
                flush.assert_not_called()
            self.assertIsNone(player.last_processed_area_coord)
            self.assertFalse(player.kourend_active)
            self.assertIsNone(player.multiway_active)
            restored = self.player()
            CharacterApplier().apply_varps(restored, repository.load(player.username))
        self.assertEqual(restored.varps.get_varbit(4605), 0)
        self.assertEqual(restored.varps.get_varbit(varbits.minimap_toggle), 1)
        self.assertEqual(restored.varps.get_varbit(4897), 1)

    def test_farming_cape_rechecks_visit_before_landing(self):
        player = self.player()
        player.stats[STAT_FARMING] = [99, xp_for_level(99) * 100]
        player.worn[1] = (9811, 1)
        player.varps.set_varbit(4897, 1)
        self.send(player, client_encoders.if_buttonx(387 << 16 | 16, 3))
        self.assertTrue(is_delayed(player))
        player.varps.set_varbit(4897, 0)
        for _ in range(3):
            process_queues(player)
        self.assertIsNone(player.player_info_state.pending_teleport)
        self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
        self.assertFalse(is_delayed(player))

    def test_hunter_submenu_rejects_unmapped_rows_and_wrong_button(self):
        for button, row in ((4, 4), (4, 20), (6, 1)):
            with self.subTest(button=button, row=row):
                player = self.player()
                player.stats[STAT_HUNTER] = [99, xp_for_level(99) * 100]
                _get_inv(player)[2] = (9949, 1)
                self.send(player, client_encoders.if_subop(149 << 16, button, 2, 9949, row))
                self.assertEqual(player.action_delay, -1)
                self.assertFalse(player.ui.contains_modal(219))

    def test_max_cape_held_and_worn_teleport_rows(self):
        for held_row, op, worn_row, x, z in (
            (1, 4, 5, 2846, 3541), (2, 4, 3, 2611, 3393), (3, 4, 1, 2933, 3285),
            (4, 4, 2, 1248, 3718), (5, 5, 1, 2501, 3488), (6, 5, 2, 2525, 2916),
            (7, 5, 3, 3138, 3783), (8, 4, 4, 1558, 3046), (9, 5, 4, 3048, 2972),
        ):
            for worn in (False, True):
                with self.subTest(held_row=held_row, worn=worn):
                    player = self.player()
                    _get_inv(player)[2] = (13280, 1)
                    if worn:
                        self.send(player, client_encoders.if_buttonx(149 << 16, 2, 2, 13280))
                        self.assertEqual(player.worn[1], (13342, 1))
                        click = client_encoders.if_subop(387 << 16 | 16, op, -1, -1, worn_row)
                    else:
                        click = client_encoders.if_subop(149 << 16, 3, 2, 13280, held_row)
                    self.send(player, click)
                    self.assertEqual(player.action_delay, 105)
                    for _ in range(3):
                        process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (x, z, 0))
                    self.send(player, click)
                    self.assertFalse(is_delayed(player))

    def test_direct_worn_teleport_checks_slot_and_access_before_closing(self):
        for reason in ("unmounted", "stale", "child", "modal", "delayed", "unbound", "replaced"):
            with self.subTest(reason=reason):
                player = self.player()
                player.worn[1] = (13342, 1)
                if reason == "unmounted":
                    player.ui.close_overlay(387)
                if reason == "modal":
                    player.ui.open_modal(12, 161, 16)
                if reason == "delayed":
                    delay(player, 1)
                close = Mock()
                if reason == "replaced":
                    def replace(session):
                        session.worn[1] = (9789, 1)
                    close.side_effect = replace
                self.bus.subscribe_unbound("dialog_close", close)
                self.send(player, client_encoders.if_buttonx(
                    387 << 16 | 16, 4 if reason == "unbound" else 3,
                    1 if reason == "child" else -1, 13280 if reason == "stale" else -1))
                self.assertEqual(close.called, reason == "replaced")
                self.assertEqual(player.action_delay, -1)
                self.assertEqual(player.ui.contains_modal(12), reason == "modal")

    def test_stats_window_worn_click_requires_mounted_slot_and_current_cape(self):
        for reason in ("closed", "stale", "child", "valid"):
            with self.subTest(reason=reason):
                player = self.player()
                player.worn[1] = (13342, 1)
                if reason != "closed":
                    self.send(player, client_encoders.if_buttonx(387 << 16 | 1, 1))
                    self.assertEqual(player.open_modal_ifaces, [84, 85])
                self.send(player, client_encoders.if_buttonx(
                    84 << 16 | 11, 3, 1 if reason == "child" else -1, 9789 if reason == "stale" else -1))
                self.assertEqual(player.action_delay, 105 if reason == "valid" else -1)

    def test_max_cape_rejects_unbound_rows_and_submenus(self):
        for op, row in ((3, 1), (4, 6), (5, 5), (5, 6), (5, 20)):
            with self.subTest(op=op, row=row):
                player = self.player()
                player.worn[1] = (13342, 1)
                self.send(player, client_encoders.if_subop(387 << 16 | 16, op, -1, -1, row))
                self.assertEqual(player.action_delay, -1)
                self.assertFalse(is_delayed(player))

    def test_cape_search_requires_space_for_both_rewards(self):
        for cape, click in (
            (13280, client_encoders.if_subop(149 << 16, 6, 0, 13280, 1)),
            (9783, client_encoders.if_buttonx(149 << 16, 4, 0, 9783)),
        ):
            with self.subTest(cape=cape):
                player = self.player()
                inv = _get_inv(player)
                inv[0] = (cape, 1)
                inv[1:27] = [(385, 1)] * 26
                before = inv[:]
                self.send(player, click)
                self.assertEqual(inv[:], before)
                self.assertIn(b"free inventory space", player.packet_writer.send_raw.call_args.args[1])
                inv[26] = None
                self.send(player, click)
                self.assertEqual(inv[26:], [(9174, 1), (9419, 1)])

    def test_max_cape_spellbook_and_features_share_held_and_worn_actions(self):
        for worn in (False, True):
            with self.subTest(worn=worn):
                player = self.player()
                inv = _get_inv(player)
                inv[2] = (13280, 1)
                if worn:
                    self.send(player, client_encoders.if_buttonx(149 << 16, 2, 2, 13280))

                def select(op, row):
                    if worn:
                        click = client_encoders.if_subop(387 << 16 | 16, op, -1, -1, row)
                    else:
                        click = client_encoders.if_subop(149 << 16, 4 if op == 7 else 6, 2, 13280, row)
                    self.send(player, click)

                queue_at_tick(player, varbits.spellbook, 120, self.fail)
                player.varps.set_varp(439, 64)
                select(7, 2)
                self.assertEqual(player.varps.get_varp(439), 65)
                self.assertEqual(tick_action_deadline(player, varbits.spellbook), 0)
                player.varps.set_varbit(varbits.autocast_set, 1)
                select(7, 2)
                self.assertEqual(player.varps.get_varbit(varbits.autocast_set), 1)
                self.assertTrue(any(b"already" in call.args[1] for call in player.packet_writer.send_raw.call_args_list))
                select(7, 5)
                self.assertIn(b"Ancient", player.packet_writer.send_raw.call_args.args[1])
                select(7, 6)
                self.assertEqual(player.varps.get_varbit(varbits.spellbook), 1)
                restored = self.player()
                CharacterApplier().apply_varps(restored, player.to_save_dict())
                self.assertEqual(restored.varps.get_varbit(varbits.spellbook), 1)
                player.run_energy = 12
                select(8, 4)
                self.assertEqual(player.run_energy, 100)
                self.assertEqual(player.varps.get_varbit(varbits.stamina_active), 1)
                self.assertEqual(tick_action_deadline(player, varbits.stamina_active), 200)
                select(8, 1)
                self.assertIn((9174, 1), inv)
                self.assertIn((9419, 1), inv)
                self.assertEqual(player.varps.get_varbit(varbits.spellbook), 1)

    def test_magic_cape_rows_and_separate_check_button(self):
        for cape in (9762, 9763):
            for worn in (False, True):
                with self.subTest(cape=cape, worn=worn):
                    player = self.player()
                    uid, op, slot = (387 << 16 | 16, 3, -1) if worn else (149 << 16, 4, 2)
                    if worn:
                        player.worn[1] = (cape, 1)
                    else:
                        _get_inv(player)[2] = (cape, 1)
                    for row in (2, 3, 4, 1):
                        self.send(player, client_encoders.if_subop(uid, op, slot, cape, row))
                        self.assertEqual(player.varps.get_varbit(varbits.spellbook), row - 1)
                    player.packet_writer.reset_mock()
                    self.send(player, client_encoders.if_subop(uid, op, slot, cape, 5))
                    player.packet_writer.send_raw.assert_not_called()
                    self.send(player, client_encoders.if_buttonx(uid, 4 if worn else 6, slot, cape))
                    self.assertIn(b"Standard", player.packet_writer.send_raw.call_args.args[1])

    def test_magic_dialogue_cannot_switch_after_cape_replacement(self):
        player = self.player()
        inv = _get_inv(player)
        inv[0] = (9762, 1)
        self.send(player, client_encoders.if_buttonx(149 << 16, 4, 0, 9762))
        inv[0] = (9763, 1)
        self.choose(player, 1)
        self.assertEqual(player.varps.get_varbit(varbits.spellbook), 0)

    def test_worn_search_uses_backpack_space(self):
        for cape, rewards in ((9774, [227]), (9775, [227]), (9783, [9174, 9419]), (9784, [9174, 9419])):
            with self.subTest(cape=cape):
                player = self.player()
                player.worn[1] = (cape, 1)
                inv = _get_inv(player)
                inv[:] = [(385, 1)] * 28
                click = client_encoders.if_buttonx(387 << 16 | 16, 3)
                self.send(player, click)
                self.assertEqual(inv[:], [(385, 1)] * 28)
                inv[:len(rewards)] = [None] * len(rewards)
                self.send(player, click)
                self.assertEqual(inv[:len(rewards)], [(item, 1) for item in rewards])
                self.assertEqual(player.worn[1], (cape, 1))

    def test_worn_max_cape_rejects_blocked_and_stale_submenus(self):
        for reason in ("modal", "delayed", "stale", "closed"):
            with self.subTest(reason=reason):
                player = self.player()
                player.worn[1] = (13342, 1)
                if reason == "modal":
                    player.ui.open_modal(12, 161, 16)
                if reason == "delayed":
                    delay(player, 1)
                if reason == "closed":
                    player.ui.close_overlay(387)
                for op, row in ((7, 2), (8, 1)):
                    self.send(player, client_encoders.if_subop(
                        387 << 16 | 16, op, -1, 13280 if reason == "stale" else -1, row))
                self.assertTrue(_get_inv(player).is_empty())
                self.assertEqual(player.varps.get_varbit(varbits.spellbook), 0)

    def test_held_cape_choice_rejects_an_identical_replacement(self):
        for cape, stat in ((9762, STAT_MAGIC), (9789, STAT_CONSTRUCTION)):
            with self.subTest(cape=cape):
                player = self.player()
                player.stats[stat] = [99, xp_for_level(99) * 100]
                inv = _get_inv(player)
                inv[0] = item_stack(cape, 1, {"serial": 1})
                self.send(player, client_encoders.if_buttonx(149 << 16, 4, 0, cape))
                inv[0] = None
                inv[0] = item_stack(cape, 1, {"serial": 1})
                self.choose(player, 1)
                self.assertEqual(player.varps.get_varbit(varbits.spellbook), 0)
                self.assertEqual(player.action_delay, -1)

    def test_held_spellbook_choices_and_worn_portals_do_not_share_operations(self):
        player = self.player()
        inv = _get_inv(player)
        inv[0:2] = [(13280, 1), (9762, 1)]
        player.worn[1] = (9789, 1)
        self.send(player, client_encoders.if_subop(149 << 16, 4, 0, 13280, 3))
        self.assertEqual(player.varps.get_varbit(varbits.spellbook), 2)
        self.send(player, client_encoders.if_buttonx(149 << 16, 4, 1, 9762))
        self.choose(player, 3)
        self.assertEqual(player.varps.get_varbit(varbits.spellbook), 3)
        self.send(player, client_encoders.if_subop(387 << 16 | 16, 3, -1, 13280, 2))
        self.assertEqual(player.varps.get_varbit(varbits.spellbook), 3)
        self.assertEqual(player.action_delay, -1)

    def test_worn_submenu_requires_a_live_slot_and_unblocked_player(self):
        for reason in ("unmounted", "wrong slot", "wrong child", "stale", "empty", "wrong op",
                       "modal", "boosted", "delayed", "invalid row", "close replacement"):
            with self.subTest(reason=reason):
                player = self.player()
                player.worn[1] = None if reason == "empty" else (9789, 1)
                _get_inv(player)[1] = (9789, 1)
                player.stats[STAT_CONSTRUCTION] = [99, xp_for_level(98 if reason == "boosted" else 99) * 100]
                if reason == "unmounted":
                    player.ui.close_overlay(387)
                if reason == "modal":
                    player.ui.open_modal(12, 161, 16)
                if reason == "delayed":
                    delay(player, 1)
                if reason == "close replacement":
                    def replace(session):
                        session.worn[1] = (9790, 1)
                    self.bus.subscribe_unbound("dialog_close", replace)
                click = client_encoders.if_subop(
                    387 << 16 | (18 if reason == "wrong slot" else 16),
                    6 if reason == "wrong op" else 3, 1 if reason == "wrong child" else -1,
                    9790 if reason == "stale" else -1, 11 if reason == "invalid row" else 2)
                self.send(player, click)
                self.assertEqual(player.action_delay, -1)
                self.assertIsNone(player.player_info_state.pending_seq)
                self.assertEqual(player.ui.contains_modal(12), reason == "modal")
                if reason in ("empty", "stale", "close replacement", "modal", "delayed"):
                    self.assertEqual(player.packet_writer.send_raw.call_args.args, encode_inv_full(INV_WORN, player.worn)[:2])
                if reason == "boosted":
                    self.assertIn(b"level of 99", player.packet_writer.send_raw.call_args.args[1])

    def test_cape_portals_reject_invalid_rows_wrong_ops_and_boosted_construction(self):
        for cape, op, row in ((9789, 4, 11), (9790, 3, 2), (13280, 3, 20), (13280, 4, 11)):
            with self.subTest(cape=cape, op=op, row=row):
                player = self.player()
                player.stats[STAT_CONSTRUCTION] = [99, xp_for_level(99) * 100]
                _get_inv(player)[2] = (cape, 1)
                self.send(player, client_encoders.if_subop(149 << 16, op, 2, cape, row))
                self.assertFalse(is_delayed(player))
                self.assertEqual(player.action_delay, -1)
        for cape in (9789, 9790):
            with self.subTest(cape=cape):
                player = self.player()
                player.stats[STAT_CONSTRUCTION] = [99, xp_for_level(98) * 100]
                _get_inv(player)[2] = (cape, 1)
                self.send(player, client_encoders.if_subop(149 << 16, 4, 2, cape, 2))
                self.assertFalse(is_delayed(player))
                self.assertIn(b"level of 99", player.packet_writer.send_raw.call_args.args[1])

    def test_cape_eligibility_at_departure_and_landing(self):
        for cape, click, destination in (
            (9750, client_encoders.if_buttonx(149 << 16, 4, 2, 9750), (2846, 3541)),
            (9790, client_encoders.if_subop(149 << 16, 4, 2, 9790, 9), (2544, 3095)),
            (13280, client_encoders.if_subop(149 << 16, 3, 2, 13280, 18), (2544, 3095)),
        ):
            with self.subTest(cape=cape):
                self.check_cape_eligibility(cape, click, destination)

        back = 387 << 16 | 16
        for cape, click, destination in (
            (9751, client_encoders.if_buttonx(back, 3), (2846, 3541)),
            (9781, client_encoders.if_buttonx(back, 3), (2933, 3285)),
            (9789, client_encoders.if_subop(back, 3, -1, 9789, 2), (2954, 3224)),
            (13342, client_encoders.if_subop(back, 6, -1, 13342, 2), (2954, 3224)),
            (13342, client_encoders.if_subop(back, 4, -1, -1, 4), (1558, 3046)),
            (13342, client_encoders.if_subop(back, 5, -1, -1, 4), (3048, 2972)),
            (13342, client_encoders.if_buttonx(back, 3), (2933, 3285)),
        ):
            with self.subTest(worn=cape, destination=destination):
                self.check_cape_eligibility(cape, click, destination, worn=True)

    def check_cape_eligibility(self, cape, click, destination, worn=False):
        for reason in ("initial", "blocked", "dead", "dying", "logout", "moved", "replaced", "success"):
            with self.subTest(reason=reason), patch.object(current_world(), "teleport_validators", []):
                player = self.player()
                origin = player.cur_x, player.cur_z
                inv, slot = (player.worn, 1) if worn else (_get_inv(player), 2)
                inv[slot] = (cape, 1)
                player.stats[STAT_CONSTRUCTION] = [99, xp_for_level(99) * 100]
                player.stats[STAT_STRENGTH] = [99, xp_for_level(99) * 100]
                player.stats[STAT_CRAFTING] = [99, xp_for_level(99) * 100]
                check = Mock(return_value="Blocked" if reason == "initial" else None)
                teleport.register_teleport_validator(check)
                self.send(player, click)
                if reason == "initial":
                    self.assertFalse(is_delayed(player))
                    self.assertIsNone(player.player_info_state.pending_seq)
                    self.assertFalse(getattr(player, "_action_queue", None))
                else:
                    self.assertEqual(player.player_info_state.pending_seq, (714, 0))
                    self.send(player, click)
                    for _ in range(3 if cape == 9781 else 2):
                        process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z), origin)
                    if reason == "blocked":
                        check.return_value = "Blocked"
                    elif reason == "dead":
                        player.hp = 0
                    elif reason == "dying":
                        player.combat.dying_ticks = 1
                        player.player_info_state.set_sequence(836)
                    elif reason == "logout":
                        PlayerLogoutProcess({1: player}, Mock()).queue_logout(player)
                    elif reason == "moved":
                        inv[3], inv[slot] = inv[slot], None
                    elif reason == "replaced":
                        inv[slot] = None
                        inv[slot] = (cape, 1)
                    player.packet_writer.reset_mock()
                    process_queues(player)
                    self.assertFalse(is_delayed(player))
                    self.assertFalse(player._action_queue)
                landed = reason == "success"
                self.assertEqual((player.cur_x, player.cur_z), destination if landed else origin)
                self.assertEqual(player.player_info_state.pending_teleport is not None, landed)
                self.assertEqual(check.call_count, 2 if reason in ("success", "blocked", "moved", "replaced") else 1)
                packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                self.assertEqual(packets.count(social_codecs.game_message("Blocked")), int(reason in ("initial", "blocked")))
                if reason in ("blocked", "moved", "replaced"):
                    self.assertIn(effect_codecs.player_spot(1, -1, 0, 0, 0), packets)
                    self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
                if reason == "dying":
                    self.assertEqual(player.player_info_state.pending_seq, (836, 0))
                if reason == "logout":
                    self.assertFalse(packets)

    def test_unavailable_player_cannot_start_and_forced_movement_stays_independent(self):
        check = Mock(return_value="Blocked")
        teleport.register_teleport_validator(check)
        for reason in ("dead", "dying", "logout"):
            with self.subTest(reason=reason):
                player = self.player()
                if reason == "dead":
                    player.hp = 0
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                else:
                    player.logged_in = False
                player.stats[STAT_STRENGTH] = [99, xp_for_level(99) * 100]
                _get_inv(player)[2] = (9750, 1)
                self.send(player, client_encoders.if_buttonx(149 << 16, 4, 2, 9750))
                self.assertIsNone(player.player_info_state.pending_seq)
                self.assertFalse(is_delayed(player))
                self.assertFalse(getattr(player, "_action_queue", None))
                telejump(player, 3201, 3200, 1)
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (3201, 3200, 1))
        check.assert_not_called()

    def test_cape_choices_require_the_original_cape(self):
        for item, pick, expected in ((9789, 2, (2894, 3465)), (9790, 5, (2670, 3632)),
                                    (9948, 1, (2525, 2916)), (13280, 11, (2954, 3224)),
                                    (13280, 5, (2501, 3488))):
            for moved in (False, True):
                with self.subTest(item=item, pick=pick, moved=moved):
                    player = self.player()
                    inv = _get_inv(player)
                    inv[2] = (item, 1)
                    player.stats[STAT_CONSTRUCTION] = [99, xp_for_level(99) * 100]
                    origin = player.cur_x, player.cur_z
                    player.stats[STAT_HUNTER] = [99, xp_for_level(99) * 100]
                    if item == 13280:
                        self.send(player, client_encoders.if_subop(149 << 16, 3, 2, item, pick))
                    else:
                        self.send(player, client_encoders.if_buttonx(149 << 16, 4, 2, item))
                    if moved:
                        inv[2] = (9750, 1)
                    if item != 13280:
                        self.choose(player, pick)
                        self.assertEqual(is_delayed(player), not moved)
                    for _ in range(3):
                        process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z), origin if moved else expected)

    def test_teleport_type_is_preserved_and_first_denial_wins(self):
        check = Mock(side_effect=[None, "Blocked"])
        later = Mock(return_value=None)
        teleport.register_teleport_validator(check)
        teleport.register_teleport_validator(later)
        player = self.player()
        kind = teleport.TeleportType.MEMBER_LEVEL30
        self.assertTrue(teleport.standard_teleport(player, 3200, 3200, tele_type=kind))
        for _ in range(3):
            process_queues(player)
        self.assertIsNone(player.player_info_state.pending_teleport)
        self.assertEqual([c.args for c in check.call_args_list], [(player, kind)] * 2)
        later.assert_called_once_with(player, kind)
        self.assertTrue(teleport.land_teleport(player, 3200, 3200, 0, teleport.TeleportType.EXEMPT))
        self.assertEqual((player.cur_x, player.cur_z), (3200, 3200))

    def test_mounted_amulet_menu_and_configured_teleport(self):
        for loc, dest in ((33419, (1754, 3564)), (33420, (3763, 3869))):
            for op in (1, 2):
                with self.subTest(loc=loc, op=op):
                    player = self.player()
                    if op == 1:
                        self.click_loc(player, loc, 3)
                        self.choose(player, 2)
                    self.click_loc(player, loc, op)
                    if op == 2:
                        self.choose(player, 2)
                    for _ in range(3):
                        process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z), dest)

    def nexus_drag(self, player, source, slot, target, sub=-1):
        self.send(player, client_encoders.if_buttond(
            19 << 16 | source, slot, sub, -1, -1, target_uid=19 << 16 | target))

    def test_nexus_edit_confirm_cancel_and_save_once(self):
        player = self.player()
        placement = (player.cur_x + 1, player.cur_z, player.cur_level, 33408, 10, 3)
        player.poh_active = SimpleNamespace(nexus_tile=placement)
        self.click_loc(player, 33408, 3)
        read = player.varps.get_varbit
        self.send(player, client_encoders.if_buttonx(19 << 16 | 27, 1, 5))
        self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 0)
        self.nexus_drag(player, 27, 5, 9)
        self.nexus_drag(player, 27, 5, 42)
        self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 11)
        self.assertEqual(read(varbits.poh_nexus_tele_2_temp), 0)
        self.send(player, client_encoders.if_buttonx(19 << 16 | 44, 1, 1))
        self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 11)
        done = client_encoders.if_buttonx(19 << 16 | 15, 1)
        confirm = client_encoders.if_buttonx(19 << 16 | 35, 1)
        with patch.object(zones, "build_loc_add_change", wraps=zones.build_loc_add_change) as update:
            self.send(player, confirm)
            self.send(player, done)
            self.nexus_drag(player, 44, 1, 25)
            self.send(player, client_encoders.if_buttonx(19 << 16 | 36, 1))
            self.send(player, confirm)
            self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 11)
            self.assertEqual(read(varbits.poh_nexus_tele_1), 0)
            update.assert_not_called()
            self.nexus_drag(player, 27, 1, 44, 1)
            self.nexus_drag(player, 44, 2, 14)
            self.send(player, done)
            delay(player, 1)
            self.send(player, confirm)
            update.assert_not_called()
            delay(player, 0)
            self.send(player, confirm)
            self.send(player, confirm)
            update.assert_called_once()
            self.assertEqual(update.call_args.args[:5], (33408, *placement[:2], 10, 3))
            self.assertEqual(update.call_args.args[-1][1], "Varrock")
        expected = zones.build_loc_add_change(*update.call_args.args)
        self.assertEqual(sum(call.args == expected for call in player.packet_writer.send_raw.call_args_list), 1)
        player.packet_writer.reset_mock()
        player.poh_active.pending_load = True
        ConstructionPlugin()._on_map_built(player)
        self.assertIn(expected, [call.args for call in player.packet_writer.send_raw.call_args_list])
        self.assertEqual(read(varbits.poh_nexus_tele_1), 11)
        self.assertEqual(read(varbits.poh_nexus_tele_2), 1)
        self.assertEqual(read(varbits.poh_nexus_left_click), 1)
        self.assertIsNone(player.main_modal_data)
        self.assertFalse(player.open_modal_ifaces)

    def test_nexus_drag_grants_capacity_and_reorder(self):
        for loc, limit, last in ((33408, 4, 4), (33409, 8, 6), (33410, 41, 41)):
            with self.subTest(loc=loc):
                player = self.player()
                self.click_loc(player, loc, 3)
                read = player.varps.get_varbit
                for drag in ((27, 0, 42), (27, 42, 42), (27, 1, 42, 0), (27, 1, 9, 0),
                             (27, 1, 44, 1), (27, 1, 14)):
                    self.nexus_drag(player, *drag)
                delay(player, 1)
                self.nexus_drag(player, 27, 1, 42)
                delay(player, 0)
                self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 0)
                for ordinal in range(1, limit + 2):
                    self.nexus_drag(player, 27, ordinal, 42)
                self.assertEqual(read(getattr(varbits, f"poh_nexus_tele_{limit}_temp")), last)
                overflow = getattr(varbits, f"poh_nexus_tele_{limit + 1}_temp")
                self.assertEqual(read(overflow), 0)
                self.nexus_drag(player, 44, 1, 44, limit + 1)
                self.nexus_drag(player, 44, 1, 14, 0)
                self.nexus_drag(player, 44, 1, 44, 2)
                self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 2)
                self.assertEqual(read(varbits.poh_nexus_tele_2_temp), 1)
                self.send(player, client_encoders.if_buttonx(19 << 16 | 15, 1))
                self.send(player, client_encoders.if_buttonx(19 << 16 | 35, 1))
                self.click_loc(player, loc, 3)
                self.nexus_drag(player, 44, 2, 14)
                self.nexus_drag(player, 44, 2, 25)
                self.assertEqual(read(varbits.poh_nexus_left_click_temp), 0)
                self.nexus_drag(player, 44, 1, 44, 2)
                self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 2)
                self.assertEqual(read(varbits.poh_nexus_tele_2_temp), 0)
                self.assertEqual(read(varbits.poh_nexus_tele_2), 1)
                player.ui.clear_events(19)
                self.nexus_drag(player, 44, 1, 25)
                self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 2)

    def test_nexus_rejects_hidden_rows_and_replaced_furniture(self):
        player = self.player()
        tile = (player.cur_x + 1, player.cur_z, player.cur_level, 33408, 10, 1)
        player.poh_active = SimpleNamespace(nexus_tile=tile)
        self.click_loc(player, 33408, 3)
        self.nexus_drag(player, 27, 5, 42)
        self.nexus_drag(player, 44, 1, 27, 5)
        self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_tele_1_temp), 11)
        self.nexus_drag(player, 44, 1, 27, 3)
        self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_tele_1_temp), 0)
        self.nexus_drag(player, 27, 5, 42)
        self.send(player, client_encoders.if_buttonx(19 << 16 | 15, 1))
        plugin = ConstructionPlugin()
        plugin.server = SimpleNamespace(loc_world=Mock(loc_angles={tile[:4]: tile[4:]}))
        item = FurnitureItem("PORTAL_NEXUS_SPACE", "MARBLE_PORTAL_NEXUS", 0, 0, 10, 1)
        x, z, level, loc, shape, angle = tile
        plugin._apply_item(player.poh_active, SimpleNamespace(plane=level), item,
                           [(x, z, loc, shape, angle)], remove=True)
        self.assertIsNone(player.poh_active.nexus_tile)
        self.send(player, client_encoders.if_buttonx(19 << 16 | 35, 1))
        self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_tele_1), 0)

    def test_nexus_done_saves_selection_without_confirmation(self):
        player = self.player()
        player.varps.set_varbit(varbits.poh_nexus_tele_1, 3)
        self.click_loc(player, 33408, 3)
        self.nexus_drag(player, 44, 1, 14)
        self.send(player, client_encoders.if_buttonx(19 << 16 | 15, 1))
        self.assertFalse(player.open_modal_ifaces)
        self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_left_click), 3)

    def test_nexus_interruption_drops_configuration_and_rejects_replays(self):
        for reason in ("close", "walk", "picker", "logout"):
            with self.subTest(reason=reason):
                player = self.player()
                self.click_loc(player, 33408, 3)
                self.nexus_drag(player, 27, 1, 42)
                self.send(player, client_encoders.if_buttonx(19 << 16 | 15, 1))
                if reason == "close":
                    self.send(player, client_encoders.close_modal())
                elif reason == "walk":
                    move = JagBuf()
                    move.p2(player.cur_x + 1)
                    move.p2_alt3(player.cur_z)
                    move.p1_alt1(0)
                    self.send(player, (ClientProt.MOVE_GAMECLICK, move.to_bytes()))
                elif reason == "picker":
                    self.click_loc(player, 33408, 2)
                    self.assertEqual(player.open_modal_ifaces, [17])
                else:
                    PlayerLogoutProcess({1: player}, Mock()).queue_logout(player)
                self.assertIsNone(player.main_modal_data)
                self.assertNotIn(19, player.ui.events)
                read = player.varps.get_varbit
                before = read(varbits.poh_nexus_tele_1_temp)
                with patch.object(zones, "build_loc_add_change") as update:
                    self.nexus_drag(player, 44, 1, 25)
                    self.nexus_drag(player, 27, 2, 42)
                    for child in (35, 17, 15):
                        self.send(player, client_encoders.if_buttonx(19 << 16 | child, 1))
                    update.assert_not_called()
                self.assertEqual(read(varbits.poh_nexus_tele_1_temp), before)
                self.assertEqual(read(varbits.poh_nexus_tele_1), 0)
                self.assertEqual(read(varbits.poh_nexus_left_click), 0)
                if reason != "logout":
                    self.click_loc(player, 33408, 3)
                    self.assertEqual(read(varbits.poh_nexus_tele_1_temp), 0)
                    self.send(player, client_encoders.if_buttonx(19 << 16 | 35, 1))
                    self.assertEqual(player.open_modal_ifaces, [19])

    def test_nexus_checkbox_requires_mounted_static_operation(self):
        player = self.player()
        selected = varbits.poh_nexus_left_click_temp
        for mounted in (False, True):
            if mounted:
                self.click_loc(player, 33408, 3)
                self.assertEqual(player.open_modal_ifaces, [19])
            for op, sub in ((2, 0), (2, -1), (1, 0), (1, -1)):
                with self.subTest(mounted=mounted, op=op, sub=sub):
                    player.varps.set_varbit(selected, 1)
                    self.send(player, client_encoders.if_buttonx(19 << 16 | 17, op, sub, -1))
                    expected = 0 if mounted and (op, sub) == (1, -1) else 1
                    self.assertEqual(player.varps.get_varbit(selected), expected)

    def test_nexus_keyboard_belongs_to_picker_only(self):
        player = self.player()
        for op, group in ((3, 19), (2, 17)):
            self.click_loc(player, 33408, op)
            self.assertEqual(player.open_modal_ifaces, [group])
            self.assertEqual(player.ui.keyboard_owners, {17} if op == 2 else set())
            self.send(player, client_encoders.close_modal())
            self.assertFalse(player.ui.keyboard_owners)
        output = [c.kwargs["context"] for c in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(output.count("CS2_2158"), 1)

    def test_nexus_picker_requires_open_modal_and_uses_visible_rows(self):
        for child in (13, 8):
            with self.subTest(child=child):
                player = self.player()
                player.varps.set_varbit(varbits.poh_nexus_tele_2, 1)
                select = client_encoders.resume_pause_button(17 << 16 | child, 0)
                self.send(player, select)
                self.assertFalse(getattr(player, "_action_queue", None))
                self.click_loc(player, 33408, 2)
                self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_tele_2_temp), 1)
                player.ui.clear_events(17)
                self.send(player, select)
                self.assertEqual(player.open_modal_ifaces, [17])
                self.send(player, client_encoders.close_modal())
                self.send(player, select)
                self.assertFalse(getattr(player, "_action_queue", None))
                self.click_loc(player, 33408, 2)
                for component, row in ((5, 0), (13, -1), (13, 1)):
                    self.send(player, client_encoders.resume_pause_button(17 << 16 | component, row))
                    self.assertFalse(getattr(player, "_action_queue", None))
                self.send(player, select)
                for _ in range(3):
                    process_queues(player)
                self.assertEqual((player.cur_x, player.cur_z), (3212, 3428))
                self.send(player, select)
                self.assertFalse(player._action_queue)

    def test_delayed_nexus_selection_consumes_only_valid_travel_rows(self):
        for child in (13, 8, 17, 7):
            with self.subTest(child=child):
                player = self.player()
                player.varps.set_varbit(varbits.poh_nexus_tele_2, 1)
                self.click_loc(player, 33408, 2)
                start = player.cur_x, player.cur_z
                select = client_encoders.resume_pause_button(17 << 16 | child, 0)
                delay(player, 2)
                self.send(player, client_encoders.resume_pause_button(17 << 16 | child, 1))
                self.assertEqual(player.open_modal_ifaces, [17])
                if child in (17, 7):
                    self.send(player, select)
                    self.assertEqual(player.open_modal_ifaces, [17])
                    player.stats[STAT_MAGIC] = [25, xp_for_level(25) * 100]
                    player.varps.set_varbit(4520, 1)
                self.send(player, select)
                self.assertFalse(player.open_modal_ifaces)
                self.assertNotIn(17, player.ui.events)
                self.assertEqual(player._delay_ticks, 2)
                process_queues(player)
                process_queues(player)
                self.send(player, select)
                self.assertFalse(is_delayed(player))
                for _ in range(3):
                    process_queues(player)
                self.assertEqual((player.cur_x, player.cur_z), start)

    def test_nexus_alternates_use_separate_rows_and_require_unlocks(self):
        for dest, level, reward, expected in ((1, 25, 4520, (3164, 3487)), (4, 45, 4518, (2725, 3472)),
                                              (6, 58, 4501, (2544, 3095)), (41, 67, None, (1735, 3087))):
            for child in (17, 7):
                with self.subTest(dest=dest, child=child):
                    player = self.player()
                    player.varps.set_varbit(varbits.poh_nexus_tele_1, 3)
                    player.varps.set_varbit(varbits.poh_nexus_tele_2, dest)
                    self.click_loc(player, 33410, 2)
                    select = client_encoders.resume_pause_button(17 << 16 | child, 0)
                    player.stats[STAT_MAGIC] = [level, xp_for_level(level) * 100]
                    self.send(player, select)
                    self.assertFalse(is_delayed(player))
                    if reward:
                        player.varps.set_varbit(reward, 1)
                    else:
                        player.varps.set_varp(4959, 50)
                    player.stats[STAT_MAGIC][1] -= 1
                    self.send(player, select)
                    self.assertFalse(is_delayed(player))
                    player.stats[STAT_MAGIC][1] += 1
                    self.send(player, select)
                    for _ in range(3):
                        process_queues(player)
                    self.assertEqual((player.cur_x, player.cur_z), expected)

    def test_nexus_quick_teleport_rechecks_access(self):
        player = self.player()
        self.click_loc(player, 33408, 3)
        self.nexus_drag(player, 27, 1, 42)
        self.send(player, client_encoders.if_buttonx(19 << 16 | 15, 1))
        self.send(player, client_encoders.if_buttonx(19 << 16 | 35, 1))
        self.assertEqual(player.varps.get_varbit(varbits.poh_nexus_left_click), 1)
        self.click_loc(player, 33408, 1)
        self.assertTrue(is_delayed(player))
        teleport.register_teleport_validator(lambda *_: "Blocked")
        for _ in range(3):
            process_queues(player)
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player.player_info_state.pending_teleport)

    def test_exit_scroll_rechecks_shrine_and_teleport_access(self):
        for reason in ("blocked", "ended", "replaced", "left", "death", "success"):
            with self.subTest(reason=reason), patch.object(current_world(), "teleport_validators", []):
                player = self.player()
                origin = player.cur_x, player.cur_z, player.cur_level
                instance = SimpleNamespace(key="zulrah", loc_world=LocWorld(CollisionFlagMap(), {}))
                self.shrine.manager.session_for_player.return_value = instance
                scroll = (player.cur_x + 1, player.cur_z, player.cur_level, EXIT_SCROLL, 10, 0)
                instance.loc_world.loc_add(*scroll)
                self.click_loc(player, EXIT_SCROLL, 1)
                self.choose(player, 1)
                self.assertTrue(is_delayed(player))
                self.assertEqual(player.player_info_state.pending_seq, (3864, 0))
                process_queues(player)
                process_queues(player)
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), origin)
                if reason == "blocked":
                    teleport.register_teleport_validator(lambda *_: "Blocked")
                elif reason == "ended":
                    instance.loc_world.loc_del(*scroll)
                elif reason == "replaced":
                    instance.loc_world.loc_add(*scroll)
                elif reason == "left":
                    self.shrine.manager.session_for_player.return_value = None
                elif reason == "death":
                    player.hp = 0
                process_queues(player)
                self.assertFalse(is_delayed(player))
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level),
                                 ZUL_ANDRA if reason == "success" else origin)
