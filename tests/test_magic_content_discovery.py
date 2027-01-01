from engine.world import current_world
import asyncio
import json
from collections import deque
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.account.character.character_repository import CharacterRepository
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.loader.account_loader import AccountLoader
from api.account.saver.account_saving_service import AccountSavingService
from api.bosses.runtime.effect_interpreter import EffectInterpreter, NpcRoll
from api.bosses.spec.effect import Hit
from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import SpellAttackRegistry, SpellAttackRepository
from api.combat.combat_formulas.combat_attributes import CombatMagicAttributeCollector, CombatNpcAttributeCollector
from api.combat.combat_formulas.pvn_formulas import PvNMagicAccuracy, PvNMagicMaxHit
from api.combat.combat_scripts.combat_pvn import magic_attack
from api.combat.combat_scripts.pvn_combat_script import PvNCombatScript
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.npc.combat_npc_defs import NpcCombatDef, NpcCombatDefs
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.combat.combat_commons.types import CombatState
from api.combat.combat_scripts.combat_nvp import _npc_swing
from api.combat.death.npc_death import process_deaths
from api.combat.death.npc_death_hooks import NpcDeathHooks
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
from api.cheat.commands import COMMANDS
from api.instances import instance_region
from api.mechanics.toxins.npc_poison import NPC_GREEN_HITMARK, NpcToxins
from api.mechanics.toxins.player_poison import POISON_VARP, process_poison
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.spells_autocast.autocast_weapons import init_autocast_weapons
from api.spells_runes.magic_rune_repos import init_rune_repositories
from api.stats.stats import (
    STAT_COOKING, STAT_DEFENCE, STAT_HERBLORE, STAT_HITPOINTS, STAT_MAGIC, STAT_PRAYER, STAT_THIEVING,
    heal_hitpoints, init_stats, xp_for_level,
)
from api.config.refs import components, varbits
from api.parsers import sym_resolve
from api.parsers.entity_defs import EntityDefs
from api.sailing.sailing_state import BoatLocation, get_sailing_state, boat_slot_varbit, previous_boat_slot
from api.skills import production_task
from api.skills.skill_registry import SkillRegistry
from api.spells.magic_spell_registry import MagicSpellRegistry
from content.items.skillcapes import SkillcapePlugin
from content.skills.cooking.wine_creation import WineCreationPlugin
from content.skills.herblore.herblore_defs import CLEANING_HERBS
from content.skills.magic.ancient_spells import ANCIENT_SPELLS
from content.skills.magic.crumble_undead import CrumbleUndeadAttack
from content.skills.prayer.prayer_defs import ALL_BONE_DEFS
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.ground_obj import GroundObjRegistry
from engine.game.zone_updates import ZoneUpdateQueue, zone_key
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.game.inv import INV_INVENTORY, INV_WORN, _get_inv, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.movement import set_route
from engine.game.multiway_areas import init_multiway_areas
from engine.game.npc_world import Npc, NpcWorld, npc_effective_level
from engine.routefinder.collision_flags import (
    BLOCK_PLAYERS, BLOCK_WALK, GROUND_DECOR, LOC, WALL_EAST, WALL_EAST_PROJ_BLOCKER, WALL_WEST,
)
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.route_finding import find_route
from engine.game.player_queue import delay, is_delayed, process_queues, process_timers, tick_action_deadline
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_login_process import send_login_packets
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_route_request_process import PlayerRouteRequestProcess
from net.player_session import PlayerSession
from net import client_encoders, effect_codecs, interface_output, player_codecs, script_codecs, social_codecs, zone_codecs
from net.browser_server import relay_input
from net.browser_widget_actions import BrowserWidgetActions
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol_defs_r243 import ClientProt
from net.protocol import encode_game_click, encode_if_open_sub, encode_inv_full, encode_varp
from tests.fixtures import loaded_dumps


VARBIT_SPELLBOOK = varbits.spellbook


class MagicContentDiscoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dumps = loaded_dumps()
        cls.enterClassContext(patch.object(sym_resolve, "_loader", None))
        sym_resolve.init_resolver(dumps)
        cls.early_scroll_id = sym_resolve.resolve_sym("obj", "death_charge_scroll")
        defs = EntityDefs(dumps.path).load()
        spells = MagicSpellRegistry().init(dumps, defs)
        cls.spells, cls.defs, cls.dumps = spells, defs, dumps
        cls.runes = MagicRuneManager(entity_defs=defs, **init_rune_repositories(dumps, defs))

    def setUp(self):
        attacks = self.attacks = SpellAttackRegistry()
        self.equipment = EquipmentDefs(self.defs)
        npc_combat = {i: NpcCombatDef(i, block_anim=-1) for i in (2005, 3106, 8062)}
        max_hit = PvNMagicMaxHit(None, self.equipment, npc_combat,
                                CombatMagicAttributeCollector(self.equipment), CombatNpcAttributeCollector())
        manager = SpellAttackManager(self.runes, self.equipment, npc_combat, max_hit=max_hit,
                                     accuracy=Mock(roll_spell_accuracy=lambda *_: True))
        self.server = SimpleNamespace(
            ground_objs=GroundObjRegistry(), map_loader=Mock(collision=CollisionFlagMap()),
            tick=100, _players={}, dumps_loader=self.dumps, entity_defs=self.defs, magic_spell_registry=self.spells,
            magic_rune_manager=self.runes, spell_attack_manager=manager, spell_attack_registry=attacks,
            spell_attack_repo=SpellAttackRepository(attacks),
        )

        self.server.packet_registry = PacketHandlerRegistry()
        self.bus = self.server.bus = EventBus()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.server.npc_death_hooks = NpcDeathHooks()
        self.server.npc_world = NpcWorld(entity_defs=self.defs)
        self.server.npc_world.npc_combat = npc_combat
        self.server.combat_system = SimpleNamespace(npc_combat=npc_combat, equipment=self.equipment,
                                                    autocast_slot_to_child={}, seq_durations={}, npc_toxins=NpcToxins())
        PvNCombatScript().startup(self.bus, self.server)
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            scan = PluginScan("content.skills.magic")
            scan.bind(self.server)
            self.assertEqual(scan.start(self.bus, self.server), 5)

    def test_magic_plugins_register_spells_and_alchemy(self):
        self.assertEqual(len(self.attacks.spell_ids()), 50)
        self.assertTrue(self.bus.contains("if_button", 218 << 16 | 175))
        for obj in (3283, 3300, 3322, 15303, 20398, 20399, 20400, 21826, 21829, 21832):
            self.assertTrue(self.attacks.contains(obj))
        for data in ANCIENT_SPELLS.values():
            self.assertTrue(self.attacks.contains(data["obj"]))
        crumble = self.defs.objs_by_sym["39_crumble_undead"].id
        self.assertIsInstance(self.attacks.get(crumble), CrumbleUndeadAttack)

        inv_component = (components.inventory_items[0] << 16) | components.inventory_items[1]
        for sym in ("21_low_alchemy", "55_high_alchemy"):
            spell = self.spells.get_obj_spell(self.defs.objs_by_sym[sym].id)
            key = EventBus.compose_key(spell.component, inv_component)
            self.assertTrue(self.bus.contains("if_button_t", key))

    def test_charge_orb_reaches_obelisk_without_inventory_item_dispatch(self):
        player = self.lunar_player()
        player.ui = InterfaceState()
        player.cur_x = player.prev_x = player.cur_z = player.prev_z = 3200
        _get_inv(player)[0] = (567, 1)
        spell = self.spells.get_obj_spell(self.defs.objs_by_sym["56_charge_water_orb"].id)
        loc = sym_resolve.resolve_sym("loc", "obelisk_water")
        self.send_input(player, *client_encoders.oploct(spell.component, -1, -1, loc, 3201, 3200))
        with patch("content.skills.magic.magic.skill_menu") as menu:
            process_interaction(player, None, self.bus, self.server.tick)
            menu.assert_called_once()
        self.assertIsNone(player.interaction)

    def queue_alchemy(self, player, sym, slot):
        spell = self.spells.get_obj_spell(self.defs.objs_by_sym[sym].id)
        inventory = components.inventory_items
        key = EventBus.compose_key(spell.component, inventory[0] << 16 | inventory[1])
        self.assertTrue(self.bus.publish("if_button_t", key, session=player,
                                         tgt_sub=slot, tgt_obj=_get_inv(player)[slot][0]))

    def test_superheat_checks_target_and_shares_gold_cape_bonus(self):
        from api.stats.stats import STAT_SMITHING

        player = self.lunar_player()
        player.ui = InterfaceState()
        player.varps.get_varbit = lambda _: 0
        player.stats[STAT_SMITHING] = [99, xp_for_level(99) * 100]
        player.worn[1] = (9795, 1)
        inv = _get_inv(player)
        inv[:3] = [(444, 1), (561, 1), (554, 4)]
        spell = self.spells.get_obj_spell(self.defs.objs_by_sym["43_superheat_item"].id)
        key = EventBus.compose_key(spell.component, 149 << 16)
        before = inv[:]
        self.bus.publish("if_button_t", key, session=player, tgt_sub=0, tgt_obj=440)
        self.assertEqual(inv[:], before)
        self.bus.publish("if_button_t", key, session=player, tgt_sub=0, tgt_obj=444)
        self.assertEqual(inv[:3], [(2357, 1), None, None])
        self.assertEqual(player.stats[STAT_SMITHING][1], xp_for_level(99) * 100 + 5620)
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(79) * 100 + round(spell.cast_xp * 100))

    def test_alchemy_replaces_cast_and_rechecks_delay_at_player_tick(self):
        player = self.lunar_player()
        player.ui = InterfaceState()
        player.varps.get_varbit = lambda _: 0
        inv = _get_inv(player)
        inv[:4] = [(946, 1), (1323, 1), (561, 2), (554, 10)]
        player.action_delay = 101
        self.queue_alchemy(player, "21_low_alchemy", 0)
        self.queue_alchemy(player, "55_high_alchemy", 1)
        self.tick(player)
        player.action_delay = 102
        self.tick(player)
        self.assertTrue(ui_api.has_modal(player))
        self.assertEqual(inv[1], (1323, 1))
        self.tick(player)
        self.assertFalse(ui_api.has_modal(player))
        self.assertEqual(inv[0], (946, 1))
        self.assertEqual(inv[1][0], 995)
        self.assertEqual(inv[2], (561, 1))
        self.assertEqual(player.action_delay, 107)

    def test_protected_alchemy_click_does_not_interrupt_a_run(self):
        player = self.lunar_player()
        player.ui = InterfaceState()
        step = Mock(return_value=False)
        production_task.start(player, "magic_task", cycle=1, step=step)
        delay(player, 2)
        with patch("content.skills.magic.alchemy._send_inv") as resend:
            self.queue_alchemy(player, "21_low_alchemy", 0)
            resend.assert_called_once()
        self.tick(player)
        step.assert_called_once_with(player)
        self.assertFalse(ui_api.has_modal(player))

    def test_queued_alchemy_and_production_replace_each_other_and_stop_on_death(self):
        from api.combat.death.player_death import player_death
        from engine.game.player_queue import has_action, weak_queue

        for cause in ("death", "production", "logout"):
            with self.subTest(cause=cause):
                player = self.lunar_player()
                player.ui = InterfaceState()
                player.varps.get_varbit = lambda _: 0
                inv = _get_inv(player)
                inv[:3] = [(946, 1), (561, 1), (554, 5)]
                before = list(inv), player.stats[STAT_MAGIC][1]
                player.action_delay = self.server.tick + 1
                stale = Mock()
                production_task.start(player, "magic_task", cycle=1, step=stale)
                weak_queue(player, "catch", 1, stale)
                self.queue_alchemy(player, "21_low_alchemy", 0)
                self.assertIsNone(player.magic_task)
                self.assertFalse(has_action(player, "catch"))
                self.assertTrue(ui_api.has_modal(player))
                if cause == "death":
                    player_death(player, player.combat)
                    production_task.start(player, "magic_task", cycle=1, step=stale, immediate=True)
                elif cause == "logout":
                    PlayerLogoutProcess(self.server._players, Mock()).queue_logout(player)
                else:
                    production_task.start(player, "magic_task", cycle=1, step=lambda _: False)
                self.assertFalse(ui_api.has_modal(player))
                self.server.tick += 1
                self.tick(player)
                stale.assert_not_called()
                self.assertEqual((list(inv), player.stats[STAT_MAGIC][1]), before)

    def test_alchemy_close_or_changed_slot_prevents_payment(self):
        player = self.lunar_player()
        player.ui = InterfaceState()
        inv = _get_inv(player)
        inv[0] = (946, 1)
        with patch("content.skills.magic.alchemy._send_inv") as resend:
            player.action_delay = 101
            self.queue_alchemy(player, "21_low_alchemy", 0)
            ui_api.if_close(player, self.bus, from_overlay=True)
            self.assertFalse(ui_api.has_modal(player))
            self.server.tick = 101
            self.tick(player)
            resend.assert_not_called()
            player.action_delay = 103
            self.queue_alchemy(player, "55_high_alchemy", 0)
            inv[0] = (1323, 1)
            self.server.tick = 103
            self.tick(player)
            resend.assert_called_once()
            self.assertFalse(ui_api.has_modal(player))
            self.assertEqual(inv[0], (1323, 1))

    def lunar_player(self, hp=8, *, index=1):
        player = PlayerSession(f"player{index}", index, None, None, None, Mock(), fully_ready=True,
                               packet_writer=Mock(), player_info_state=PlayerInfoState(index))
        self.server._players[index] = player
        self.server._players[1].player_info_state._high_res_set.add(index)
        player.varps = Mock(get_varp=Mock(return_value=0), get_varbit=lambda bit: 2 if bit == VARBIT_SPELLBOOK else 0,
                            flush_changed=lambda: ())
        player.stats = init_stats()
        player.stats[STAT_MAGIC] = [79, xp_for_level(79) * 100]
        player.stats[STAT_HITPOINTS][1] += 99
        player.hp = hp
        player.combat = CombatState()
        player.worn = [None] * 14
        player.incoming_packets = deque()
        inv = _get_inv(player)
        inv[:3] = [(9075, 4), (564, 2), (559, 10)]
        return player

    def cast(self, player, child, target=None, *, op=1, slot=-1):
        uid = 218 << 16 | child
        if target is None:
            packet, payload = client_encoders.if_buttonx(uid, op, slot)
        else:
            packet, payload = client_encoders.opplayert(uid, -1, -1, target.player_index)
        self.send_input(player, packet, payload)

    def send_input(self, player, packet, payload, *, npc_world=None):
        player.incoming_packets.append((packet[0], payload))
        dispatcher = InteractionDispatcher(self.defs, npc_world, players=self.server._players,
                                           ground_objs=self.server.ground_objs)
        dispatcher.bus = self.bus
        inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock(),
                                    packet_registry=self.server.packet_registry)
        inputs.process(player)
        inputs.logout_process.queue_logout.assert_not_called()

    def tick(self, player):
        process_queues(player)
        self.bus.publish_unbound("player_tick", session=player, tick=self.server.tick)
        process_timers(player)
        self.server.tick += 1

    def cure_player(self, index=1, severity=20):
        player = self.lunar_player(index=index)
        player.stats[STAT_DEFENCE] = [40, xp_for_level(40) * 100]
        store = VarbitStore()
        store.defs.update({
            VARBIT_SPELLBOOK: (439, 0, 1), 5438: (439, 2, 3), 2450: (439, 6, 6), 2451: (439, 7, 7),
            12138: (2972, 6, 6), 12411: (1042, 23, 24), 16269: (4711, 9, 9),
            12136: (2972, 0, 1), 12142: (2974, 18, 31), 12288: (2972, 4, 4), 12293: (2972, 10, 10),
            12289: (2972, 5, 5), 12291: (2972, 8, 8), 12414: (1042, 22, 22),
            12292: (2972, 9, 9), 12423: (2972, 11, 11), 3923: (638, 12, 12), 5314: (1377, 1, 1),
            11028: (1320, 31, 31), 4145: (375, 1, 1), 12356: (3074, 6, 6), 12406: (3075, 3, 3),
            276: (108, 1, 31), 2668: (439, 8, 8), 12393: (3077, 16, 16),
            4125: (83, 21, 21), 4127: (83, 23, 23), 5465: (83, 27, 27), 275: (108, 0, 0),
        })
        player.varps = PlayerVarps(store)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
        player.varps.set_varp(POISON_VARP, severity)
        player.varps.flush_changed()
        player.combat.poison_next_tick = 100 if severity else 0
        _get_inv(player)[:4] = [(9075, 4), (564, 4), (563, 4), (557, 20)]
        return player

    def test_spellbook_choice_cancels_target_without_stopping_follow(self):
        player = self.cure_player(severity=0)
        player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
        player.interaction = object()
        player.combat.target_index = 7
        follow = player.follow_target = object()
        player.target_x = 3210
        self.cast(player, 149)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.combat.target_index)
        self.assertIs(player.follow_target, follow)
        self.assertEqual(player.target_x, 3210)

    def test_spellbook_swap_expires_and_clears_the_wielded_staff_only(self):
        player = self.cure_player(severity=0)
        player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        player.worn[3] = (1381, 1)
        player.saved_autocast = {"staff": (1, True), "bladed_staff": (2, False)}
        player.varps.set_varbit(varbits.autocast_set, 1)
        player.varps.set_varbit(varbits.autocast_spell, 1)
        player.varps.set_varbit(varbits.autocast_defmode, 1)
        self.cast(player, 149, op=3)
        self.assertEqual(player.varps.get_varbit(VARBIT_SPELLBOOK), 1)
        self.assertEqual(tick_action_deadline(player, varbits.spellbook), 300)
        self.assertEqual(player.saved_autocast, {"staff": (0, False), "bladed_staff": (2, False)})
        self.assertEqual(player.varps.get_varp(108), 0)
        self.assertEqual(player.varps.get_varbit(varbits.autocast_defmode), 0)
        self.assertEqual(player.varps.get_varp(4720), -1)
        self.server.tick = 299
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(VARBIT_SPELLBOOK), 1)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(VARBIT_SPELLBOOK), 2)
        self.assertEqual(tick_action_deadline(player, varbits.spellbook), 0)

    def assert_cured(self, player, *, poison_immunity=0):
        self.assertEqual(player.varps.get_varp(POISON_VARP), 0)
        self.assertEqual(player.combat.poison_next_tick, 0)
        self.assertEqual(player.combat.poison_immune_until, poison_immunity)
        self.assertEqual(player.combat.venom_immune_until, 0)
        process_poison(player, player.combat, self.server.tick)
        self.assertEqual(player.hp, 8)

    def test_cure_me_removes_venom_before_damage_and_recovers_on_third_tick(self):
        player = self.cure_player(severity=1_000_002)
        player.interaction = object()
        player.combat.target_index = 8
        player.combat.cast_spell = 1
        self.cast(player, 118)
        self.assert_cured(player)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.combat.target_index)
        self.assertIsNone(player.combat.cast_spell)
        self.assertEqual(player.action_delay, 103)
        self.assertEqual(player.player_info_state.pending_seq, (4411, 0))
        inv = _get_inv(player)
        self.assertEqual(inv[:4], [(9075, 2), (564, 2), (563, 3), (557, 20)])
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            effect_codecs.player_spot(1, 742, 92, 0, 0),
            effect_codecs.synth_sound(2884),
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 69),
            encode_varp(POISON_VARP, 0, "")[:2],
        ])
        player.varps.set_varp(POISON_VARP, 3)
        for tick in range(100, 103):
            self.server.tick = tick
            self.cast(player, 118)
            self.assertEqual(player.varps.get_varp(POISON_VARP), 3)
        self.server.tick = 103
        self.cast(player, 118)
        self.assert_cured(player)
        self.assertEqual(inv[:3], [None, None, (563, 2)])

    def test_cast_interrupts_combat_route_and_production(self):
        for child, make_caster in ((71, self.charge_player), (118, self.cure_player), (133, self.imbue_player),
                                   (175, self.mark_player), (179, self.ward_player), (180, self.arceuus_buff_player),
                                   (181, self.arceuus_buff_player), (182, self.offering_player),
                                   (183, self.offering_player),
                                   (184, self.degrime_player), (185, self.veil_player),
                                   (188, self.arceuus_buff_player)):
            with self.subTest(child=child):
                caster = make_caster()
                step = Mock()
                production_task.start(caster, "magic_task", step=step, cycle=1, count=1)
                caster.combat.target_index = 9
                caster.interaction = SimpleNamespace(pathing_target=object())
                set_route(caster, caster.cur_x + 1, caster.cur_z)
                self.cast(caster, child)
                self.tick(caster)
                self.assertIsNone(caster.combat.target_index)
                self.assertIsNone(caster.interaction)
                self.assertEqual((caster.target_x, caster.target_z), (-1, -1))
                step.assert_not_called()

    def test_cure_other_only_cures_selected_player_and_pays_once(self):
        caster, target = self.cure_player(), self.cure_player(2)
        target.cur_x += 4
        target.combat.poison_immune_until = 200
        self.cast(caster, 114, target)
        self.cast(caster, 114, target)
        self.assert_cured(target, poison_immunity=200)
        self.assertEqual(caster.varps.get_varp(POISON_VARP), 20)
        self.assertEqual(caster.action_delay, 105)
        self.assertEqual(caster.player_info_state.pending_seq, (4411, 0))
        inv = _get_inv(caster)
        self.assertEqual(inv[:4], [(9075, 3), (564, 4), (563, 3), (557, 10)])
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            effect_codecs.synth_sound(2886),
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 65),
            social_codecs.game_message("You have cured the afflictions of player2."),
        ])
        self.assertEqual([c.args for c in target.packet_writer.send_raw.call_args_list], [
            effect_codecs.player_spot(2, 736, 92, 0, 0),
            effect_codecs.synth_sound(2889),
            social_codecs.game_message("Your afflictions have been cured by player1."),
        ])
        self.assertEqual(target.varps.flush_changed(), [encode_varp(POISON_VARP, 0, "")])

    def test_cure_group_excludes_caster_healthy_distant_and_other_planes(self):
        caster = self.cure_player()
        same_tile = self.cure_player(2)
        diagonal = self.cure_player(3, 1_000_000)
        diagonal.cur_x += 1
        diagonal.cur_z -= 1
        healthy = self.cure_player(4, 0)
        distant = self.cure_player(5)
        distant.cur_z += 2
        upstairs = self.cure_player(6)
        upstairs.cur_level += 1
        self.cast(caster, 122)
        self.cast(caster, 122)
        for player in (same_tile, diagonal):
            self.assert_cured(player)
            self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
                effect_codecs.player_spot(player.player_index, 736, 92, 0, 0),
                effect_codecs.synth_sound(2889),
                social_codecs.game_message("You have been cured of all illnesses!"),
            ])
        for player in (healthy, distant, upstairs):
            player.packet_writer.send_raw.assert_not_called()
        for player in (caster, distant, upstairs):
            self.assertEqual(player.varps.get_varp(POISON_VARP), 20)
        inv = _get_inv(caster)
        self.assertEqual(inv[:4], [(9075, 2), (564, 2), (563, 2), (557, 20)])
        self.assertEqual(caster.action_delay, 105)
        self.assertEqual(caster.player_info_state.pending_seq, (4411, 0))
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            effect_codecs.synth_sound(2886),
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 74),
            social_codecs.game_message("The spell affected 2 nearby people."),
        ])

    def test_healthy_cure_refusals_preserve_interaction_and_cost_nothing(self):
        caster, target = self.cure_player(1, 0), self.cure_player(2, 0)
        caster.interaction = action = object()
        for child, message in (
            (118, "You aren't poisoned."),
            (114, "player2 is not poisoned."),
            (122, "There are no players around you whom you can cure."),
        ):
            caster.packet_writer.reset_mock()
            self.cast(caster, child, target if child == 114 else None)
            self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
                social_codecs.game_message(message),
            ])
            self.assertIs(caster.interaction, action)
            self.assertEqual(caster.action_delay, -1)

    def test_cure_rejects_unavailable_players(self):
        for reason in ("logout", "loading", "dead", "dying", "missing", "invisible", "plane", "self"):
            with self.subTest(reason=reason):
                caster, target = self.cure_player(), self.cure_player(2)
                if reason == "logout":
                    target.logged_in = False
                elif reason == "loading":
                    target.fully_ready = False
                elif reason == "dead":
                    target.hp = 0
                elif reason == "dying":
                    target.combat.dying_ticks = 1
                elif reason == "missing":
                    del self.server._players[2]
                elif reason == "invisible":
                    caster.player_info_state._high_res_set.remove(2)
                elif reason == "plane":
                    target.cur_level += 1
                before = list(_get_inv(caster))
                self.cast(caster, 114, caster if reason == "self" else target)
                if reason not in ("invisible", "self"):
                    self.cast(caster, 122)
                self.assertEqual(list(_get_inv(caster)), before)
                self.assertEqual(caster.action_delay, -1)
                self.assertEqual(target.varps.get_varp(POISON_VARP), 20)
                target.packet_writer.send_raw.assert_not_called()

    def test_group_and_target_casts_share_cooldown_and_require_full_payment(self):
        caster, target = self.cure_player(), self.cure_player(2)
        inv = _get_inv(caster)
        inv[2] = (563, 1)
        before = list(inv)
        self.cast(caster, 122)
        self.assertEqual(list(inv), before)
        self.assertEqual(target.varps.get_varp(POISON_VARP), 20)
        self.cast(caster, 114, target)
        self.assert_cured(target)
        inv[2] = (563, 2)
        target.varps.set_varp(POISON_VARP, 1_000_001)
        self.server.tick = 104
        self.cast(caster, 122)
        self.assertEqual(target.varps.get_varp(POISON_VARP), 1_000_001)
        self.server.tick = 105
        self.cast(caster, 122)
        self.assert_cured(target)
        self.assertIsNone(inv[2])
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(79) + 65 + 74) * 100)

    def test_rejected_cures_never_pay_or_change_toxins(self):
        for reason in ("op", "slot", "delay", "dead", "dying", "defence", "magic", "book", "runes"):
            with self.subTest(reason=reason):
                player = self.cure_player()
                if reason == "delay":
                    delay(player, 1)
                elif reason == "dead":
                    player.hp = 0
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "defence":
                    player.stats[STAT_DEFENCE][0] = 39
                elif reason == "magic":
                    player.stats[STAT_MAGIC][0] = 70
                elif reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                elif reason == "runes":
                    _get_inv(player)[2] = None
                before = list(_get_inv(player))
                player.interaction = action = object()
                self.cast(player, 118, op=2 if reason == "op" else 1, slot=0 if reason == "slot" else -1)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(79) * 100)
                self.assertEqual(player.varps.get_varp(POISON_VARP), 20)
                self.assertEqual(player.combat.poison_next_tick, 100)
                self.assertEqual(player.action_delay, -1)
                self.assertIs(player.interaction, None if reason in ("magic", "book", "runes") else action)

    def arceuus_player(self):
        player = self.lunar_player()
        bits = {VARBIT_SPELLBOOK: 3}
        player.varps = Mock(get_varp=Mock(return_value=0), get_varbit=lambda bit: bits.get(bit, 0),
                            set_varbit=bits.__setitem__, flush_changed=lambda: ())
        player.stats[STAT_PRAYER] = [12, xp_for_level(50) * 100 + 73]
        player.run_energy = 85.25
        _get_inv(player)[:3] = [(566, 2), (556, 6), None]
        return player

    def offering_player(self, index=1):
        player = self.cure_player(index, severity=0)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        player.varps.flush_changed()
        player.stats[STAT_MAGIC] = [92, xp_for_level(92) * 100]
        player.stats[STAT_PRAYER] = [12, xp_for_level(80) * 100 + 73]
        _get_inv(player)[:5] = [(566, 2), (565, 2), (21880, 4), (25766, 1), (526, 1)]
        return player

    def test_offering_rewards_and_effects_for_every_bone_and_ash(self):
        for obj_id, bone in ALL_BONE_DEFS.items():
            with self.subTest(obj_id=obj_id):
                player = self.offering_player()
                player.stats[STAT_PRAYER][0] = 70
                inv = _get_inv(player)
                inv[3:5] = [(obj_id, 1), None]
                if bone.is_ash:
                    child, rune_slot, xp, spot, sound = 182, 0, 175, 1871, 5051
                else:
                    child, rune_slot, xp, spot, sound = 183, 1, 180, 1872, 5033
                paid = list(inv)
                paid[rune_slot] = (paid[rune_slot][0], 1)
                paid[2] = (21880, 3)
                prayer_xp = player.stats[STAT_PRAYER][1] + round(bone.xp * 300)
                prayer = 72 if obj_id in (25778, 4834, 6729, 22786, 22124) else 71
                self.cast(player, child)
                self.assertIsNone(inv[3])
                self.assertEqual(player.stats[STAT_PRAYER], [prayer, prayer_xp])
                self.assertEqual(player.player_info_state.pending_seq, (8975, 0))
                self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
                    encode_inv_full(INV_INVENTORY, paid)[:2],
                    encode_inv_full(INV_INVENTORY, inv)[:2],
                    player_codecs.update_stat(STAT_MAGIC, 92, xp_for_level(92) + xp),
                    player_codecs.update_stat(STAT_PRAYER, 70, prayer_xp // 100),
                    player_codecs.update_stat(STAT_PRAYER, prayer, prayer_xp // 100),
                    effect_codecs.player_spot(1, spot, 0, 0, 0),
                    effect_codecs.synth_sound(sound),
                    encode_varp(2972, 2048, "")[:2],
                ])

    def test_offerings_pick_three_in_order_and_share_one_cooldown(self):
        player = self.offering_player()
        inv = _get_inv(player)
        inv[5:10] = [(25778, 1), (536, 1), (25769, 1), (25775, 1), (4834, 1)]
        prayer_xp = player.stats[STAT_PRAYER][1]
        self.cast(player, 182)
        self.cast(player, 182)
        self.assertEqual(inv[:4], [(566, 1), (565, 2), (21880, 3), None])
        self.assertEqual(inv[4:10], [(526, 1), None, (536, 1), None, (25775, 1), (4834, 1)])
        self.assertEqual(player.stats[STAT_PRAYER], [16, prayer_xp + 43500])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(92) + 175) * 100)
        self.assertEqual(player.action_delay, 103)
        self.assertEqual(player.varps.get_varbit(12423), 1)
        self.server.tick = 109
        player.interaction = action = object()
        self.cast(player, 183)
        self.assertIs(player.interaction, action)
        self.assertEqual(inv[1:3], [(565, 2), (21880, 3)])
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12423), 1)
        self.tick(player)
        self.assertEqual(player.varps.flush_changed(), [encode_varp(2972, 0, "")])
        self.cast(player, 183)
        self.assertEqual(inv[:3], [(566, 1), (565, 1), (21880, 2)])
        self.assertEqual(inv[3:10], [None, None, None, None, None, (25775, 1), None])
        self.assertEqual(player.stats[STAT_PRAYER], [20, prayer_xp + 43500 + 64950])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(92) + 355) * 100)
        self.assertEqual(player.varps.get_varbit(12423), 1)

    def test_offering_keeps_unspent_stack_metadata_and_ignores_fourth_item(self):
        player = self.offering_player()
        inv = _get_inv(player)
        inv[4:7] = [(526, 2), item_stack(6729, 4, {"source": 7}), (22124, 1)]
        xp = player.stats[STAT_PRAYER][1]
        self.cast(player, 183)
        self.assertEqual(inv[4:7], [None, (6729, 3), (22124, 1)])
        self.assertEqual(item_meta(inv[5]), {"source": 7})
        self.assertEqual(player.stats[STAT_PRAYER], [16, xp + 40200])

    def test_offering_superior_bones_requires_current_70_before_payment(self):
        for level in (69, 70):
            with self.subTest(level=level):
                player = self.offering_player()
                player.stats[STAT_PRAYER][0] = level
                inv = _get_inv(player)
                inv[5:7] = [(22124, 1), (22786, 1)]
                before = list(inv)
                self.cast(player, 183)
                if level == 69:
                    self.assertEqual(list(inv), before)
                    self.assertEqual(player.varps.get_varbit(12423), 0)
                    self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                     social_codecs.game_message("You require a Prayer level of 70 to do that."))
                else:
                    self.assertEqual(inv[4:7], [None] * 3)
                    self.assertEqual(player.stats[STAT_PRAYER][0], 75)

    def test_offering_restores_after_xp_up_to_new_base_and_preserves_boosts(self):
        for current, expected in ((78, 80), (79, 80), (85, 85)):
            with self.subTest(current=current):
                player = self.offering_player()
                _get_inv(player)[3] = (25778, 1)
                threshold = xp_for_level(80) * 100
                player.stats[STAT_PRAYER] = [current, threshold - 33000]
                self.cast(player, 182)
                self.assertEqual(player.stats[STAT_PRAYER], [expected, threshold])

    def test_offering_rejections_spend_nothing(self):
        for reason in ("delay", "action", "dying", "dead", "slot", "op", "empty", "book", "level", "runes"):
            with self.subTest(reason=reason):
                player = self.offering_player()
                inv = _get_inv(player)
                if reason == "delay":
                    delay(player, 1)
                elif reason == "action":
                    player.action_delay = 101
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "dead":
                    player.hp = 0
                elif reason == "empty":
                    inv[3] = None
                elif reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
                elif reason == "level":
                    player.stats[STAT_MAGIC][0] = 83
                elif reason == "runes":
                    inv[2] = None
                before = list(inv), player.stats[STAT_MAGIC][:], player.stats[STAT_PRAYER][:]
                player.interaction = action = object()
                self.cast(player, 182, op=2 if reason == "op" else 1, slot=0 if reason == "slot" else -1)
                self.assertEqual((list(inv), player.stats[STAT_MAGIC], player.stats[STAT_PRAYER]), before)
                self.assertEqual(player.varps.get_varbit(12423), 0)
                self.assertIs(player.interaction, None if reason in ("book", "level", "runes") else action)

    def test_offering_cast_stops_the_altar_before_its_next_sacrifice(self):
        PluginScan("content.skills.prayer").start(self.bus, self.server)
        player = self.offering_player()
        inv = _get_inv(player)
        inv[5] = (526, 1)
        self.bus.publish("loc_u", 409, session=player, info={"id": 409, "obj": 526})
        self.assertIsNone(inv[4])
        self.cast(player, 182)
        for _ in range(4):
            self.tick(player)
        self.assertEqual(inv[5], (526, 1))

    def test_offering_login_clears_only_transient_bits_and_allows_a_fresh_cast(self):
        player = self.offering_player()
        player.varps.set_varp(2972, 1)
        self.cast(player, 182)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.offering_player()
        AccountLoader(repo).apply_varps(restored, repo.load(player.username))
        self.assertEqual(restored.varps.get_varp(2972), 2049)
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varp(2972), 1)
        self.assertEqual(restored.varps.get_varbit(VARBIT_SPELLBOOK), 3)
        self.cast(restored, 183)
        self.assertEqual(restored.varps.get_varp(2972), 2049)
        self.assertIsNone(_get_inv(restored)[4])

    def degrime_player(self):
        player = self.cure_player(severity=0)
        player.ui = InterfaceState()
        player.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        player.varps.flush_changed()
        player.stats[STAT_HERBLORE] = [1, xp_for_level(5) * 100]
        _get_inv(player)[:4] = [(557, 8), (561, 4), (199, 1), (203, 1)]
        return player

    def test_degrime_pays_once_then_rechecks_slots_after_both_delays(self):
        player = self.degrime_player()
        inv = _get_inv(player)
        magic = player.stats[STAT_MAGIC][1]
        herblore = player.stats[STAT_HERBLORE][1]
        player.follow_target = self.cure_player(index=2)
        set_route(player, player.cur_x + 2, player.cur_z)
        self.cast(player, 184)
        self.assertIsNone(player.follow_target)
        self.assertEqual((player.target_x, player.target_z), (-1, -1))
        self.assertEqual(inv[:2], [(557, 4), (561, 2)])
        self.assertEqual(player.player_info_state.pending_seq, (8981, 0))
        for _ in range(4):
            self.tick(player)
            self.assertEqual(player.player_info_state.pending_seq, (8981, 0))
        player.incoming_packets.append((47, bytes.fromhex("12 ab 85 23 81")))
        self.cast(player, 184)
        self.assertEqual((player.target_x, player.target_z), (-1, -1))
        self.tick(player)
        self.assertEqual(player.player_info_state.pending_seq, (8980, 0))
        self.assertEqual(inv[2], (199, 1))
        inv[2] = (526, 1)
        inv[6:9] = [item_stack(201, 2, {"source": 7}), (199, 1), (201, 1)]
        self.tick(player)
        self.assertTrue(is_delayed(player))
        self.assertEqual(player.stats[STAT_MAGIC][1], magic)
        self.assertEqual(player.stats[STAT_HERBLORE][1], herblore)
        self.tick(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(inv[:4], [(557, 4), (561, 2), (526, 1), (203, 1)])
        self.assertEqual(inv[6:9], [(251, 2), (249, 1), (251, 1)])
        self.assertEqual(item_meta(inv[6]), {"source": 7})
        self.tick(player)
        self.assertEqual(player.stats[STAT_MAGIC][1], magic + 8300)
        self.assertEqual(player.stats[STAT_HERBLORE], [1, herblore + 695])
        effects = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(effects.count(effect_codecs.player_spot(1, 1885, 0, 0, 0)), 1)
        self.assertEqual(effects.count(effect_codecs.synth_sound(5052)), 1)

    def test_degrime_cleans_each_existing_recipe_at_its_earned_level(self):
        for herb in CLEANING_HERBS:
            with self.subTest(grimy=herb.grimy):
                player = self.degrime_player()
                xp = xp_for_level(herb.level) * 100
                player.stats[STAT_HERBLORE] = [1, xp]
                inv = _get_inv(player)
                inv[2:4] = [(herb.grimy, 1), None]
                self.cast(player, 184)
                for _ in range(7):
                    self.tick(player)
                self.assertEqual(inv[2], (herb.clean, 1))
                self.assertEqual(player.stats[STAT_HERBLORE][1], xp + round(herb.xp * 50))

    def test_degrime_refuses_unsuitable_herbs_invalid_input_and_failed_payment(self):
        for case in ("empty", "boosted", "op", "slot", "delayed", "dead", "dying", "book", "magic", "runes"):
            with self.subTest(case=case):
                player = self.degrime_player()
                inv = _get_inv(player)
                if case == "empty":
                    inv[2:4] = [None, None]
                elif case == "boosted":
                    player.stats[STAT_HERBLORE] = [99, 0]
                elif case == "delayed":
                    delay(player, 1)
                elif case == "dead":
                    player.hp = 0
                elif case == "dying":
                    player.combat.dying_ticks = 0
                elif case == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
                elif case == "magic":
                    player.stats[STAT_MAGIC][0] = 69
                elif case == "runes":
                    inv[1] = (561, 1)
                before = list(inv), player.stats.copy()
                self.cast(player, 184, op=2 if case == "op" else 1, slot=0 if case == "slot" else -1)
                for _ in range(8):
                    self.tick(player)
                self.assertEqual((list(inv), player.stats), before)
                self.assertIsNone(player.player_info_state.pending_seq)

    def test_degrime_awards_only_magic_when_no_eligible_herbs_remain(self):
        player = self.degrime_player()
        magic = player.stats[STAT_MAGIC][1]
        self.cast(player, 184)
        player.stats[STAT_HERBLORE] = [10, 0]
        for _ in range(8):
            self.tick(player)
        self.assertEqual(_get_inv(player)[:4], [(557, 4), (561, 2), (199, 1), (203, 1)])
        self.assertEqual(player.stats[STAT_HERBLORE], [10, 0])
        self.assertEqual(player.stats[STAT_MAGIC][1], magic + 8300)

    def test_degrime_interrupted_in_either_stage_never_resumes(self):
        for ticks in (2, 6):
            for case in ("moved", "plane", "production", "close", "dead", "dying", "logout"):
                with self.subTest(ticks=ticks, case=case):
                    player = self.degrime_player()
                    before = player.stats.copy()
                    self.cast(player, 184)
                    for _ in range(ticks):
                        self.tick(player)
                    if case == "moved":
                        player.cur_x += 1
                    elif case == "plane":
                        player.cur_level += 1
                    elif case == "production":
                        production_task.start(player, "cooking_task", step=self.fail, cycle=1)
                    elif case == "close":
                        self.send_input(player, *client_encoders.close_modal())
                    elif case == "dead":
                        player.hp = 0
                    elif case == "dying":
                        player.combat.dying_ticks = 1
                    else:
                        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
                        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
                        logout.queue_logout(player)
                        logout.process()
                        player = self.degrime_player()
                        AccountLoader(repo).apply_entity(player, repo.load(player.username))
                    self.tick(player)
                    player.hp, player.combat.dying_ticks = 8, -1
                    for _ in range(7):
                        self.tick(player)
                    self.assertEqual(_get_inv(player)[:4], [(557, 4), (561, 2), (199, 1), (203, 1)])
                    self.assertEqual(player.stats, before)

    def veil_player(self, level=60):
        player = self.cure_player(severity=0)
        player.ui = InterfaceState()
        player.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        player.varps.flush_changed()
        player.stats[STAT_MAGIC] = [level, xp_for_level(level) * 100]
        _get_inv(player)[:4] = [(557, 10), (554, 10), (564, 10), None]
        return player

    def ward_player(self, level=80):
        player = self.veil_player(level)
        _get_inv(player)[:3] = [(566, 8), (561, 4), (564, 2)]
        return player

    def mark_player(self, level=85):
        player = self.veil_player(level)
        player.ui.open_overlay(218, 161, 82)
        player.varps.store.defs.update(self.dumps.varbit_defs)
        _get_inv(player)[:4] = [(566, 8), (554, 14), (564, 2), (562, 2)]
        return player

    def teleother_players(self, distance=12):
        player = self.mark_player(level=90)
        player.running = False
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        _get_inv(player)[:4] = [(563, 2), (566, 3), (557, 1), (555, 1)]
        target = self.cure_player(index=2, severity=0)
        target.ui = InterfaceState()
        target.varps.store.defs.update(self.dumps.varbit_defs)
        target.varps.set_varbit(4180, 1)
        target.varps.flush_changed()
        target.cur_x += distance
        collision = player._collision_ref = CollisionFlagMap()
        for x in range(player.cur_x - 4, target.cur_x + 2):
            collision.set(x, player.cur_z, 0, 0)

        def find_path(*args, **kwargs):
            return find_route(collision, *args, **kwargs)[0]

        loader = SimpleNamespace(collision=collision, find_path=find_path)
        return player, target, loader

    def approach_tick(self, player, loader):
        player.prev_x, player.prev_z = player.cur_x, player.cur_z
        PlayerRouteRequestProcess(loader, Mock()).process([player])
        main = PlayerMainProcess(self.bus, Mock(), loader, Mock(), players=self.server._players)
        asyncio.run(main.process(player, self.server.tick))
        self.server.tick += 1

    @patch("engine.game.varbits.time", return_value=1_800_000_000)
    def test_home_teleport_stages_and_free_landing_on_each_book(self, clock):
        stages = {0: (4847, 800, 193), 5: (4850, 801, 196), 8: (4853, 802, 194),
                  11: (4855, 803, 195), 14: (4857, 804, None), 16: (-1, -1, None)}
        for book, child, x, z in ((0, 6, 3221, 3218), (1, 108, 3087, 3504),
                                  (2, 109, 2113, 3915), (3, 153, 1700, 3882)):
            with self.subTest(book=book):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, book)
                player.varps.flush_changed()
                inv, xp = list(_get_inv(player)), player.stats[STAT_MAGIC][1]
                start = player.cur_x, player.cur_z, player.cur_level
                self.cast(player, child)
                for tick in range(17):
                    if tick:
                        self.tick(player)
                    self.assertEqual(player.varps.get_varp(892), 30_000_000 if tick == 16 else 0)
                    expected = (x, z, 0) if tick == 16 else start
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), expected)
                    packets = [player_codecs.reset_map_flag()] if tick == 16 else []
                    if tick in stages:
                        seq, spot, sound = stages[tick]
                        self.assertEqual(player.player_info_state.pending_seq, (seq, 0))
                        packets.append(effect_codecs.player_spot(1, spot, 0, 0, 0))
                        if sound is not None:
                            packets.append(effect_codecs.synth_sound(sound))
                    else:
                        self.assertIsNone(player.player_info_state.pending_seq)
                    self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], packets)
                    player.player_info_state.pending_seq = None
                    player.packet_writer.reset_mock()
                self.assertIsNone(player.magic_home_tele)
                self.assertEqual(list(_get_inv(player)), inv)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp)

    @patch("engine.game.varbits.time")
    def test_home_teleport_cooldown_uses_landing_minute_across_books_and_login(self, clock):
        minute = 30_000_000
        clock.return_value = minute * 60 - 1
        player, _, loader = self.teleother_players()
        self.approach_tick(player, loader)
        player._login_varp_baseline = dict(player.varps.varps)
        self.cast(player, 6)
        for _ in range(15):
            self.tick(player)
        clock.return_value = minute * 60
        self.approach_tick(player, loader)
        self.approach_tick(player, loader)
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        updates = [p for p in packets if p[0] == (90, 6)]
        self.assertEqual(updates, [encode_varp(3078, minute - 1, "")[:2], encode_varp(3078, minute, "")[:2],
                                   encode_varp(892, minute, "")[:2]])
        player.varps.set_varbit(VARBIT_SPELLBOOK, 1)
        player.varps.flush_changed()
        self.cast(player, 108)
        self.assertIsNone(player.magic_home_tele)
        self.assertEqual(player.packet_writer.send_raw.call_args.args, social_codecs.game_message(
            "You need to wait another 30 minutes to cast this spell."))

        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        save = repo.load(player.username)
        self.assertEqual(save["varps"][892], minute)
        self.assertNotIn(3078, save["varps"])
        save["varps"][3078] = minute - 100

        clock.return_value = (minute + 12) * 60
        restored = self.mark_player()
        restored._gameframe = SimpleNamespace(toplevel_id=161, overlays=[])
        restored.packet_writer.byte_offset = 0
        send_login_packets(restored, self.bus, write=restored.writer.write)
        AccountLoader(repo).apply_varps(restored, save)
        self.assertIn(encode_varp(3078, minute + 12, "")[:2],
                      [c.args for c in restored.packet_writer.send_raw.call_args_list])
        self.assertEqual(restored.varps.get_varp(3078), minute + 12)
        self.assertIn(encode_varp(892, minute, ""), restored.varps.flush_changed())
        self.bus.publish_unbound("session_engine_login", session=restored)
        for book, child, elapsed, wait in ((2, 109, 12, "18 minutes"), (3, 153, 29, "1 minute")):
            with self.subTest(book=book):
                clock.return_value = (minute + elapsed) * 60 + 59
                restored.varps.set_varbit(VARBIT_SPELLBOOK, book)
                restored.varps.flush_changed()
                self.cast(restored, child)
                self.assertEqual(restored.packet_writer.send_raw.call_args.args, social_codecs.game_message(
                    f"You need to wait another {wait} to cast this spell."))
                self.assertEqual(restored.action_delay, -1)
                self.assertEqual(restored.varps.get_varp(892), minute)
        self.approach_tick(restored, loader)
        self.assertEqual(restored.varps.get_varp(892), minute)
        restored.packet_writer.reset_mock()
        clock.return_value = (minute + 30) * 60
        self.approach_tick(restored, loader)
        self.approach_tick(restored, loader)
        self.assertEqual([c.args for c in restored.packet_writer.send_raw.call_args_list], [
            encode_varp(3078, minute + 30, "")[:2], encode_varp(892, 0, "")[:2],
        ])
        self.cast(restored, 153)
        self.assertEqual(restored.player_info_state.pending_seq, (4847, 0))
        for _ in range(16):
            self.tick(restored)
        self.assertEqual(restored.varps.get_varp(892), minute + 30)

    def test_home_teleport_walk_back_cancels_immediately_and_allows_recast(self):
        for recast in (False, True):
            with self.subTest(recast=recast):
                player, _, loader = self.teleother_players()
                x, z = player.cur_x, player.cur_z
                self.cast(player, 6)
                self.send_input(player, *encode_game_click(MoveGameClick(x + 1, z, 0)))
                self.assertIsNone(player.magic_home_tele)
                self.assertEqual(player.action_delay, -1)
                self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
                self.assertIn(effect_codecs.player_spot(1, -1, 0, 0, 0),
                              [c.args for c in player.packet_writer.send_raw.call_args_list])
                self.approach_tick(player, loader)
                self.assertEqual(player.cur_x, x + 1)
                self.send_input(player, *encode_game_click(MoveGameClick(x, z, 0)))
                self.approach_tick(player, loader)
                self.assertEqual(player.cur_x, x)
                player.packet_writer.reset_mock()
                if recast:
                    self.cast(player, 6)
                for _ in range(15):
                    self.tick(player)
                self.assertEqual(player.cur_x, x)
                if recast:
                    self.assertEqual(player.player_info_state.pending_seq, (4857, 0))
                    self.tick(player)
                    self.assertEqual(player.cur_x, 3221)
                else:
                    player.packet_writer.send_raw.assert_not_called()
                    self.assertEqual(player.player_info_state.pending_seq, (-1, 0))

    def test_home_teleport_interruption_before_landing(self):
        for reason in ("follow", "new_action", "death", "logout", "denied", "hit", "healed_hit"):
            with self.subTest(reason=reason):
                player, target, loader = self.teleother_players()
                x = player.cur_x
                self.cast(player, 6)
                for _ in range(15):
                    self.tick(player)
                self.assertEqual(player.player_info_state.pending_seq, (4857, 0))
                if reason == "follow":
                    self.send_input(player, *client_encoders.opplayer(3, target.player_index))
                    self.assertIsNone(player.magic_home_tele)
                    self.approach_tick(player, loader)
                    self.assertEqual(player.target_x, target.cur_x - 1)
                    self.assertIs(player.follow_target, target)
                elif reason == "new_action":
                    player.action_delay = self.server.tick + 10
                    player.player_info_state.set_sequence(714)
                    self.tick(player)
                    self.assertEqual(player.player_info_state.pending_seq, (714, 0))
                    self.assertEqual(player.action_delay, self.server.tick + 9)
                elif reason == "logout":
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(player)
                    logout.process()
                    self.assertIsNone(player.magic_home_tele)
                    self.tick(player)
                elif reason == "denied":
                    with patch.object(current_world(), "teleport_validators", [lambda *_: "Blocked"]):
                        self.tick(player)
                    self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
                else:
                    apply_typeless_hit(player, player.hp if reason == "death" else 1)
                    if reason == "healed_hit":
                        heal_hitpoints(player, 1)
                    self.tick(player)
                self.assertEqual(player.cur_x, x + 1 if reason == "follow" else x)
                self.assertIsNone(player.magic_home_tele)
                self.assertEqual(player.varps.get_varp(892), 0)
                if reason != "new_action":
                    self.assertEqual(player.action_delay, -1)

    def test_home_teleport_refuses_unavailable_player_without_taking_route(self):
        for reason in ("moving", "combat", "dying", "delayed"):
            with self.subTest(reason=reason):
                player, target, loader = self.teleother_players()
                if reason == "moving":
                    self.send_input(player, *encode_game_click(MoveGameClick(target.cur_x, target.cur_z, 0)))
                elif reason == "combat":
                    player.combat.last_combat = self.server.tick
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                else:
                    delay(player, 2)
                self.cast(player, 6)
                self.assertIsNone(getattr(player, "magic_home_tele", None))
                self.assertEqual(player.varps.get_varp(892), 0)
                self.assertEqual(player.action_delay, -1)
                if reason == "moving":
                    self.approach_tick(player, loader)
                    self.assertEqual(player.target_x, target.cur_x)

    def test_teleother_interrupted_approach_never_pays_or_reclaims_route(self):
        for reason in ("walk", "follow", "stale_click", "logout", "pending_logout", "reuse", "hidden", "loading",
                       "target_dead", "target_dying", "caster_dead", "caster_dying", "caster_logout",
                       "target_level", "caster_level"):
            with self.subTest(reason=reason):
                player, target, loader = self.teleother_players()
                before = list(_get_inv(player))
                self.cast(player, 67, target)
                self.approach_tick(player, loader)
                self.assertEqual(target.cur_x - player.cur_x, 11)
                start = player.cur_x
                target.cur_x -= 3
                if reason == "walk":
                    self.send_input(player, *encode_game_click(MoveGameClick(start - 1, player.cur_z, 0)))
                elif reason == "follow":
                    other = self.cure_player(index=3)
                    other.cur_x = start - 3
                    self.send_input(player, *client_encoders.opplayer(3, 3))
                elif reason == "stale_click":
                    self.send_input(player, *client_encoders.opplayert(218 << 16 | 73, -1, -1, 99))
                elif reason in ("logout", "pending_logout", "caster_logout"):
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(player if reason == "caster_logout" else target)
                    if reason != "pending_logout":
                        logout.process()
                elif reason == "reuse":
                    replacement = self.cure_player(index=2, severity=0)
                    replacement.cur_x = target.cur_x
                    replacement.varps = target.varps
                elif reason == "hidden":
                    player.player_info_state._high_res_set.remove(2)
                elif reason == "loading":
                    target.fully_ready = False
                elif reason.endswith("_dead"):
                    (player if reason == "caster_dead" else target).hp = 0
                elif reason.endswith("_dying"):
                    (player if reason == "caster_dying" else target).combat.dying_ticks = 0
                else:
                    (player if reason == "caster_level" else target).cur_level += 1
                self.approach_tick(player, loader)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(90) * 100)
                self.assertEqual(player.action_delay, -1)
                self.assertIsNone(player.interaction)
                self.assertEqual(player.cur_x, start - 1 if reason in ("walk", "follow") else start)
                self.assertEqual(player.target_x, start - 2 if reason == "follow" else -1)
                if reason == "follow":
                    self.assertIs(player.follow_target, other)
                self.assertFalse(getattr(target, "open_modal_ifaces", None))
                target.packet_writer.send_raw.assert_not_called()
                if reason == "reuse":
                    replacement.packet_writer.send_raw.assert_not_called()

    def test_teleother_replaced_offer_cannot_close_another_panel_or_block_recast(self):
        for packet in (client_encoders.resume_pause_button(326 << 16 | 97, -1),
                       client_encoders.if_buttonx(326 << 16 | 97, 1)):
            with self.subTest(opcode=packet[0]):
                player, target, loader = self.teleother_players(distance=8)
                start = target.cur_x, target.cur_z
                self.cast(player, 67, target)
                self.approach_tick(player, loader)
                self.assertEqual(target.open_modal_ifaces, [326])
                ui_api.if_open_main_modal(target, 212, data="room site")
                target.packet_writer.reset_mock()
                self.send_input(target, *packet)
                self.assertEqual(target.open_modal_ifaces, [212])
                self.assertEqual(target.main_modal_data, "room site")
                target.packet_writer.send_raw.assert_not_called()
                for _ in range(4):
                    self.tick(target)
                self.assertEqual((target.cur_x, target.cur_z), start)
                self.send_input(target, *client_encoders.close_modal())
                self.cast(player, 73, target)
                self.approach_tick(player, loader)
                self.assertEqual(target.open_modal_ifaces, [326])
                self.send_input(target, *client_encoders.if_buttonx(326 << 16 | 97, 1))
                for _ in range(4):
                    self.tick(target)
                self.assertEqual((target.cur_x, target.cur_z), (2964, 3378))

    def test_paid_teleother_offer_expires_on_recipient_walk_or_logout(self):
        for reason in ("walk", "logout"):
            with self.subTest(reason=reason):
                player, target, loader = self.teleother_players(distance=8)
                self.cast(player, 67, target)
                self.approach_tick(player, loader)
                self.assertEqual(target.main_modal_data.place, "Lumbridge")
                if reason == "walk":
                    self.send_input(target, *encode_game_click(MoveGameClick(target.cur_x - 1, target.cur_z, 0)))
                    self.assertFalse(target.open_modal_ifaces)
                    self.send_input(target, *client_encoders.resume_pause_button(326 << 16 | 97, -1))
                else:
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(target)
                    logout.process()
                self.assertIsNone(target.main_modal_data)
                self.assertEqual(target.action_delay, -1)
                self.assertEqual(_get_inv(player)[0], (563, 1))
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(90) + 84) * 100)

    def test_teleother_only_static_replies_can_consume_the_offer(self):
        player, target, loader = self.teleother_players(distance=8)
        self.cast(player, 67, target)
        self.approach_tick(player, loader)
        accept = 326 << 16 | 97
        decline = 326 << 16 | 99
        for child in (accept, decline):
            for packet in (client_encoders.if_buttonx(child, 2),
                           client_encoders.if_buttonx(child, 1, 0),
                           client_encoders.resume_pause_button(child, 0)):
                self.send_input(target, *packet)
                self.assertEqual(target.open_modal_ifaces, [326])
        delay(target, 1)
        self.send_input(target, *client_encoders.resume_pause_button(accept, -1))
        self.send_input(target, *client_encoders.if_buttonx(decline, 1))
        self.assertEqual(target.open_modal_ifaces, [326])
        delay(target, 0)
        self.send_input(target, *client_encoders.if_buttonx(decline, 1))
        self.assertFalse(target.open_modal_ifaces)
        self.send_input(target, *client_encoders.resume_pause_button(accept, -1))
        self.assertEqual(target.action_delay, -1)
        self.assertIsNone(target.main_modal_data)

    def test_teleother_rechecks_aid_busy_and_cast_requirements_on_arrival(self):
        from content.skills.magic.standard_defs import TELEOTHER

        for reason in ("aid", "busy", "runes", "cooldown", "sight"):
            with self.subTest(reason=reason):
                player, target, loader = self.teleother_players()
                self.cast(player, 67, target)
                self.approach_tick(player, loader)
                target.cur_x -= 2
                if reason == "aid":
                    target.varps.set_varbit(4180, 0)
                elif reason == "busy":
                    ui_api.if_open_main(target, 326, data=TELEOTHER[1])
                    target.packet_writer.reset_mock()
                elif reason == "runes":
                    _get_inv(player)[2] = None
                elif reason == "cooldown":
                    player.action_delay = self.server.tick + 1
                else:
                    loader.collision.set(player.cur_x + 3, player.cur_z, 0, WALL_EAST_PROJ_BLOCKER)
                    loader.find_path = Mock(return_value=[])
                before = list(_get_inv(player))
                self.approach_tick(player, loader)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(90) * 100)
                self.assertIsNone(player.interaction)
                self.assertEqual(player.target_x, -1)
                target.packet_writer.send_raw.assert_not_called()
                if reason == "busy":
                    self.assertIs(target.main_modal_data, TELEOTHER[1])
                if reason in ("aid", "busy"):
                    message = "The other player isn't accepting aid." if reason == "aid" else "The other player is busy."
                    packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                    self.assertIn(social_codecs.game_message(message), packets)

    def test_teleother_pays_once_at_ten_tiles_and_only_recipient_can_accept(self):
        for child, place, x, z, xp, answer in (
            (67, "Lumbridge", 3221, 3218, 84, "accept"),
            (73, "Falador", 2964, 3378, 92, "decline"),
            (78, "Camelot", 2757, 3479, 100, "close"),
        ):
            with self.subTest(place=place):
                player, target, loader = self.teleother_players()
                inv = _get_inv(player)
                before = list(inv)
                self.cast(player, child, target)
                self.approach_tick(player, loader)
                self.assertEqual(target.cur_x - player.cur_x, 11)
                self.assertEqual(list(inv), before)
                target.packet_writer.send_raw.assert_not_called()
                self.approach_tick(player, loader)
                self.assertEqual(target.cur_x - player.cur_x, 10)
                self.assertEqual(player.target_x, -1)
                self.assertIsNone(player.interaction)
                self.assertEqual(player.action_delay, self.server.tick + 2)
                self.assertEqual(target.open_modal_ifaces, [326])
                self.assertEqual([c.args for c in target.packet_writer.send_raw.call_args_list], [
                    encode_if_open_sub(326, 161, 16, 0),
                    interface_output.set_text(326, 89, player.username),
                    interface_output.set_text(326, 91, place),
                ])
                self.approach_tick(player, loader)
                self.assertEqual(inv[:4], [(563, 1), (566, 1 if child == 78 else 2),
                                           None if child == 67 else (557, 1), None if child == 73 else (555, 1)])
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(90) + xp) * 100)
                original = target.cur_x, target.cur_z
                target_inv = list(_get_inv(target))
                if answer == "close":
                    self.send_input(target, *client_encoders.close_modal())
                else:
                    button = 97 if answer == "accept" else 99
                    self.send_input(target, *client_encoders.resume_pause_button(326 << 16 | button, -1))
                self.assertIsNone(target.main_modal_data)
                packets = [c.args for c in target.packet_writer.send_raw.call_args_list]
                self.assertIn(interface_output.close_sub(161, 16), packets)
                target.packet_writer.reset_mock()
                self.send_input(target, *client_encoders.if_buttonx(326 << 16 | 97, 1))
                target.packet_writer.send_raw.assert_not_called()
                for _ in range(3):
                    self.tick(target)
                self.assertEqual((target.cur_x, target.cur_z), original)
                self.tick(target)
                self.server.map_loader.load_area.assert_not_called()
                self.assertEqual((target.cur_x, target.cur_z), (x, z) if answer == "accept" else original)
                self.assertEqual(list(_get_inv(target)), target_inv)
                self.assertEqual(target.stats[STAT_MAGIC][1], xp_for_level(79) * 100)

    def test_teleother_replacement_tracks_new_target_and_survives_caster_logout_after_payment(self):
        player, first, loader = self.teleother_players()
        self.cast(player, 67, first)
        self.approach_tick(player, loader)
        second = self.cure_player(index=3, severity=0)
        second.ui = InterfaceState()
        second.varps.store.defs.update(self.dumps.varbit_defs)
        second.varps.set_varbit(4180, 1)
        second.cur_x = player.cur_x + 11
        self.cast(player, 73, second)
        second.cur_x -= 2
        start = player.cur_x
        self.approach_tick(player, loader)
        self.assertEqual(player.cur_x, start)
        first.packet_writer.send_raw.assert_not_called()
        self.assertEqual(second.main_modal_data.place, "Falador")
        logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
        logout.queue_logout(player)
        logout.process()
        self.send_input(second, *client_encoders.if_buttonx(326 << 16 | 97, 1))
        self.send_input(second, *encode_game_click(MoveGameClick(start, second.cur_z, 0)))
        for _ in range(4):
            self.tick(second)
        self.assertEqual((second.cur_x, second.cur_z), (2964, 3378))

    def test_paid_teleport_checks_access_before_payment_and_interrupts_only_on_success(self):
        for reason in ("dying", "dead", "delayed", "busy", "invalid_op", "denied", "runes", "banana", "success"):
            with self.subTest(reason=reason):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                inv = _get_inv(player)
                inv[:5] = [(563, 2), (555, 2), (554, 2), (1963, 1), (1963, 1)]
                production_task.start(player, "magic_task", step=self.fail, cycle=1)
                task = player.magic_task
                if reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "dead":
                    player.hp = 0
                elif reason == "delayed":
                    delay(player, 2)
                elif reason == "busy":
                    player.action_delay = self.server.tick + 1
                elif reason == "runes":
                    inv[0] = (563, 1)
                elif reason == "banana":
                    inv[3:5] = [None, None]
                before = list(inv)
                player.combat.target_index = 9
                player.interaction = action = SimpleNamespace(pathing_target=object())
                set_route(player, player.cur_x + 1, player.cur_z)
                denial = "Blocked" if reason == "denied" else None
                with patch.object(current_world(), "teleport_validators", [lambda *_: denial]):
                    self.cast(player, 60, op=2 if reason == "invalid_op" else 1)
                if reason == "success":
                    self.assertEqual(inv[:5], [None, None, None, None, (1963, 1)])
                    self.assertIsNone(player.magic_task)
                    self.assertIsNone(player.combat.target_index)
                    self.assertIsNone(player.interaction)
                    self.assertEqual(player.target_x, -1)
                    for _ in range(4):
                        self.tick(player)
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2797, 2798, 1))
                else:
                    self.assertEqual(list(inv), before)
                    self.assertIs(player.magic_task, task)
                    self.assertIs(player.interaction, action)
                    self.assertEqual(player.combat.target_index, 9)
                    self.assertFalse(getattr(player, "_action_queue", None))
                    if reason == "banana":
                        self.assertIn(social_codecs.game_message("You need a banana to cast this spell."),
                                      [c.args for c in player.packet_writer.send_raw.call_args_list])

    def test_teleother_death_before_reply_or_landing_preserves_caster_payment(self):
        for when in ("before_reply", "before_landing"):
            with self.subTest(when=when):
                player, target, loader = self.teleother_players(distance=8)
                self.cast(player, 67, target)
                self.approach_tick(player, loader)
                self.assertIsNotNone(target.main_modal_data)
                start = target.cur_x, target.cur_z
                if when == "before_reply":
                    apply_typeless_hit(target, target.hp)
                self.send_input(target, *client_encoders.resume_pause_button(326 << 16 | 97, -1))
                self.assertIsNone(target.main_modal_data)
                if when == "before_landing":
                    self.assertEqual(target.player_info_state.pending_seq, (714, 0))
                    apply_typeless_hit(target, target.hp)
                else:
                    self.assertEqual(target.action_delay, -1)
                for _ in range(4):
                    self.tick(target)
                self.assertEqual((target.cur_x, target.cur_z), start)
                self.assertEqual(_get_inv(player)[:3], [(563, 1), (566, 2), None])
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(90) + 84) * 100)

    def enable_held_input(self):
        self.server.combat_system = Mock(inv_comp=(149, 0), worn_slot_comps={1: (387, 16)})
        self.server.combat_system.equip_ctx.server = self.server
        self.server.combat_system.equip_ctx.equipment = self.equipment
        PluginScan("api.inv_plugin").start(self.bus, self.server)

    def tablet_player(self, tablet=8007, *, inside=True):
        player = self.arceuus_buff_player()
        player.stats[STAT_MAGIC] = [1, 0]
        player.action_delay = 500
        if tablet == 8013:
            player.varps.store.defs.update(self.dumps.varbit_defs)
            self.load_house(player, inside)
        _get_inv(player)[:4] = [None, None, (tablet, 1), (tablet, 5)]
        return player

    def check_tablet_stages(self, player, tablet, op):
        inv = _get_inv(player)
        start = player.cur_x, player.cur_z, player.cur_level
        click = client_encoders.if_buttonx(149 << 16, op, 3, tablet)
        self.send_input(player, *click)
        self.assertEqual(player.player_info_state.pending_seq, (4069, 16))
        self.assertEqual(player.varps.get_varbit(12393), 1)
        for tick in range(1, 5):
            self.send_input(player, *click)
            self.send_input(player, *client_encoders.if_buttond(149 << 16, 3, 4, tablet, -1))
            self.tick(player)
            self.assertEqual(inv[2:5], [(tablet, 1), (tablet, 5 if tick == 1 else 4), None])
            self.assertEqual(is_delayed(player), tick < 4)
            self.assertEqual(player.varps.get_varbit(12393), int(tick < 4))
            if tick < 4:
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), start)
                self.assertIsNone(getattr(player, "poh_active", None))
            if tick == 2:
                self.assertEqual(player.player_info_state.pending_seq, (4071, 0))
        self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
        self.assertEqual(player.action_delay, 500)
        self.assertEqual(player.stats[STAT_MAGIC], [1, 0])
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(effect_codecs.synth_sound(965, 1, 15)), 1)
        self.assertEqual(packets.count(effect_codecs.player_spot(1, 678, 0, 0, 0)), 1)

    def test_tablets_pay_from_the_clicked_stack_on_tick_two_and_land_on_tick_four(self):
        self.enable_held_input()
        destinations = {
            8007: (3213, 3424, 0), 8008: (3221, 3218, 0), 8009: (2964, 3378, 0),
            8010: (2757, 3479, 0), 8011: (2662, 3305, 0), 8012: (2549, 3114, 2),
            28790: (1641, 3673, 0), 28824: (1681, 3136, 0),
        }
        for tablet, (x, z, level) in destinations.items():
            for op in (2, 3) if tablet in (8007, 8010, 8012) else (2,):
                with self.subTest(tablet=tablet, op=op):
                    player = self.tablet_player(tablet)
                    self.check_tablet_stages(player, tablet, op)
                    self.assertLessEqual(max(abs(player.cur_x - x), abs(player.cur_z - z)), 1)
                    self.assertEqual(player.cur_level, level)

    def test_tablet_uses_the_only_reachable_square_and_consumes_the_last_item(self):
        self.enable_held_input()
        player = self.tablet_player()
        collision = self.server.map_loader.collision
        for x, z in product(range(3212, 3215), range(3423, 3426)):
            collision.set(x, z, 0, 0 if (x, z) == (3214, 3424) else BLOCK_PLAYERS)
        self.send_input(player, *client_encoders.if_buttonx(149 << 16, 2, 2, 8007))
        for _ in range(4):
            self.tick(player)
        self.assertEqual((player.cur_x, player.cur_z), (3214, 3424))
        self.server.map_loader.load_area.assert_not_called()
        self.assertEqual(_get_inv(player)[2:4], [None, (8007, 5)])

    def test_tablet_logout_preserves_payment_and_clears_busy_on_login(self):
        self.enable_held_input()
        self.enable_houses()
        for tablet, tick in product((8007, 8013), (1, 3, 4)):
            with self.subTest(tablet=tablet, tick=tick):
                player = self.tablet_player(tablet)
                player.varps.set_varp(3077, 7)
                self.send_input(player, *client_encoders.if_buttonx(149 << 16, 2, 3, tablet))
                for _ in range(tick):
                    self.tick(player)
                logout = PlayerLogoutProcess(self.server._players, Mock(), self.saver, self.bus)
                logout.queue_logout(player)
                logout.process()
                restored = self.arceuus_buff_player()
                restored.varps.store.defs.update(self.dumps.varbit_defs)
                saved = self.repo.load(player.username)
                self.loader.apply_entity(restored, saved)
                self.loader.apply_varps(restored, saved)
                self.bus.publish_unbound("session_engine_login", session=restored)
                self.assertEqual(restored.varps.get_varp(3077), 7)
                self.assertEqual(_get_inv(restored)[3], (tablet, 5 if tick == 1 else 4))
                self.assertFalse(is_delayed(restored))
                self.assertEqual(self.regions.region_count, 0)
                if tablet == 8013:
                    self.assertEqual(restored.poh_house.location, "YANILLE")
                    expected = (2543, 3096, 0) if tick == 4 else (3222, 3218, 0)
                    self.assertEqual((restored.cur_x, restored.cur_z, restored.cur_level), expected)

    def test_tablet_denial_and_varrock_diary_refusal_leave_the_stack_alone(self):
        self.enable_held_input()
        for op, message in ((2, b"Blocked"), (4, b"Varrock achievement diary")):
            with self.subTest(op=op):
                player = self.tablet_player()
                with patch.object(current_world(), "teleport_validators", [lambda *_: "Blocked"]):
                    self.send_input(player, *client_encoders.if_buttonx(149 << 16, op, 3, 8007))
                self.assertTrue(any(message in c.args[1] for c in player.packet_writer.send_raw.call_args_list))
                self.assertFalse(is_delayed(player))
                self.assertEqual(player.varps.get_varbit(12393), 0)
                self.assertIsNone(player.player_info_state.pending_seq)
                self.assertEqual(_get_inv(player)[3], (8007, 5))

    def test_tablet_cancellation_cannot_charge_another_stack_or_land_later(self):
        self.enable_held_input()
        self.enable_houses()
        for tablet, tick in product((8007, 8013), (1, 3)):
            for cause in ("denial", "death", "logout", "moved", "replaced"):
                if tick == 3 and cause in ("moved", "replaced"):
                    continue
                with self.subTest(tablet=tablet, tick=tick, cause=cause):
                    player = self.tablet_player(tablet)
                    inv = _get_inv(player)
                    start = player.cur_x, player.cur_z
                    self.send_input(player, *client_encoders.if_buttonx(149 << 16, 2, 3, tablet))
                    for _ in range(tick):
                        self.tick(player)
                    if cause == "moved":
                        inv[4], inv[3] = inv[3], None
                    elif cause == "replaced":
                        inv[3] = (tablet, 2)
                    elif cause == "death":
                        apply_typeless_hit(player, player.hp)
                        player.player_info_state.set_sequence(836)
                    elif cause == "logout":
                        logout = PlayerLogoutProcess(self.server._players, Mock(), bus=self.bus)
                        logout.queue_logout(player)
                        logout.process()
                    snapshot = list(inv)
                    denial = "Blocked" if cause == "denial" else None
                    with patch.object(current_world(), "teleport_validators", [lambda *_: denial]):
                        self.tick(player)
                    self.assertEqual(player.varps.get_varbit(12393), 0)
                    self.assertFalse(is_delayed(player))
                    if cause == "death":
                        self.assertEqual(player.player_info_state.pending_seq, (836, 0))
                    elif cause != "logout":
                        self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
                    for _ in range(4):
                        self.tick(player)
                    self.assertEqual(list(inv), snapshot)
                    self.assertEqual((player.cur_x, player.cur_z), start)
                    self.assertEqual(self.regions.region_count, 0)

    def test_house_tablet_break_uses_preference_and_explicit_options_override_it(self):
        self.enable_held_input()
        self.enable_houses()
        for inside, build, op in product((False, True), (False, True), (2, 3, 4)):
            with self.subTest(inside=inside, build=build, op=op):
                player = self.tablet_player(8013, inside=inside)
                player.varps.set_varbit(14670, int(build))
                self.check_tablet_stages(player, 8013, op)
                self.assertEqual(player.varps.get_varbit(4744), int(not inside))
                if op == 3 or (op == 2 and inside):
                    active = player.poh_active
                    self.assertEqual(active.house.build_mode, build)
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level),
                                     (active.region.base_x + 50, active.region.base_z + 52, 1))
                    self.bus.publish("loc_op1", 4525, session=player, info={"id": 4525})
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2543, 3096, 0))
                self.assertEqual(self.regions.region_count, 0)

    def test_house_tablet_reentry_then_outside_releases_each_region(self):
        self.enable_held_input()
        self.enable_houses()
        player = self.tablet_player(8013)
        self.bus.publish("loc_op3", 15482, session=player, info={"id": 15482})
        for op in (3, 4):
            old = player.poh_active.region
            with patch.object(instance_region, "MAX_ROWS", 0):
                self.send_input(player, *client_encoders.if_buttonx(149 << 16, op, 3, 8013))
                for _ in range(4):
                    self.tick(player)
            self.assertFalse(self.regions.is_active(old))
            self.assertEqual(self.regions.region_count, int(op == 3))
        self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2543, 3096, 0))
        self.assertEqual(_get_inv(player)[3], (8013, 3))

    def test_house_tablet_checks_ownership_and_capacity_before_break_payment_and_landing(self):
        self.enable_held_input()
        self.enable_houses()
        for reason, tick in product(("missing", "full"), (0, 1, 3)):
            with self.subTest(reason=reason, tick=tick):
                player = self.tablet_player(8013)
                click = client_encoders.if_buttonx(149 << 16, 2, 3, 8013)
                if tick:
                    self.send_input(player, *click)
                    for _ in range(tick):
                        self.tick(player)
                if reason == "missing":
                    player.poh_house = None
                rows = 0 if reason == "full" else instance_region.MAX_ROWS
                with patch.object(instance_region, "MAX_ROWS", rows):
                    if not tick:
                        self.send_input(player, *click)
                        self.assertIsNone(player.player_info_state.pending_seq)
                        message = b"use this tablet" if reason == "missing" else b"Instancing is not available"
                        packets = player.packet_writer.send_raw.call_args_list
                        self.assertTrue(any(message in call.args[1] for call in packets))
                    for _ in range(5):
                        self.tick(player)
                self.assertEqual(_get_inv(player)[3], (8013, 4 if tick == 3 else 5))
                self.assertEqual(player.varps.get_varbit(12393), 0)
                self.assertEqual((player.cur_x, player.cur_z), (3222, 3218))
                self.assertEqual(self.regions.region_count, 0)
                if reason == "missing":
                    self.assertIsNone(player.poh_house)

    def test_house_tablet_group_does_not_break_and_outside_needs_no_instance(self):
        self.enable_held_input()
        self.enable_houses()
        player = self.tablet_player(8013)
        self.send_input(player, *client_encoders.if_buttonx(149 << 16, 6, 3, 8013))
        self.assertFalse(is_delayed(player))
        with patch.object(current_world(), "instance_regions", None):
            self.send_input(player, *client_encoders.if_buttonx(149 << 16, 4, 3, 8013))
            for _ in range(4):
                self.tick(player)
        self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2543, 3096, 0))
        self.assertEqual(_get_inv(player)[3], (8013, 4))

    def enable_houses(self):
        self.enterContext(patch.dict(COMMANDS))
        self.server.persistence_registry = PersistenceRegistry()
        self.server.map_loader.loc_angles = {}
        self.server.map_loader.static_locs = {}
        self.regions = instance_region.InstanceRegionManager(self.server.map_loader)
        self.enterContext(patch.object(current_world(), "instance_regions", self.regions))
        self.assertEqual(PluginScan("content.skills.construction").start(self.bus, self.server), 1)
        self.repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        self.saver = AccountSavingService(self.repo, self.server.persistence_registry)
        self.loader = AccountLoader(self.repo, persistence_registry=self.server.persistence_registry)

    def load_house(self, player, inside):
        saved = {"construction": {"location": "YANILLE", "tele_inside": inside, "build_mode": False},
                 "varps": {1047: (int(inside) << 23) | 7}}
        self.loader.apply_entity(player, saved)
        self.loader.apply_varps(player, saved)
        self.assertEqual(player.varps.get_varp(1047), (int(not inside) << 23) | 7)

    def house_player(self, *, owned=True, inside=True):
        player = self.mark_player(level=40)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        player.ui.open_overlay(116, 161, 87)
        if owned:
            self.load_house(player, inside)
        player.varps.flush_changed()
        _get_inv(player)[:4] = [(563, 1), (556, 1), (557, 1), None]
        return player

    def test_house_teleport_menu_payment_rebuild_and_logout(self):
        self.enable_houses()
        self.assertEqual(self.spells.get_by_component(218 << 16 | 34).obj, 8828)
        for browser, inside, op in product((False, True), (False, True), (1, 2, 3, 4, 5)):
            with self.subTest(browser=browser, inside=inside, op=op):
                player = self.house_player(inside=inside)
                player.browser_client = browser
                inv = _get_inv(player)
                before = list(inv)
                xp = player.stats[STAT_MAGIC][1]
                visible = op in (2, 1 if inside else 3)
                if browser:
                    self.browser_cast(player, 218 << 16 | 34, op, expected=visible)
                else:
                    self.cast(player, 34, op=op)
                if not visible:
                    self.assertEqual(list(inv), before)
                    self.assertEqual(player.action_delay, -1)
                    self.assertIsNone(player.player_info_state.pending_teleport)
                    continue
                self.assertEqual(inv[:3], [None] * 3)
                self.assertEqual(player.action_delay, self.server.tick + 5)
                self.assertEqual(player.player_info_state.pending_seq, (714, 0))
                inv[:3] = before[:3]
                self.cast(player, 34, op=op)
                for _ in range(3):
                    self.tick(player)
                self.assertEqual(self.regions.region_count, 0)
                self.assertIsNone(player.player_info_state.pending_teleport)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                self.tick(player)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp + 3000)
                self.assertEqual(player.player_info_state.pending_seq, (715, 0))
                self.assertEqual(list(inv), before)
                if op == 2:
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2543, 3096, 0))
                    self.assertEqual(self.regions.region_count, 0)
                    continue
                active = player.poh_active
                self.assertEqual(self.regions.region_count, 1)
                self.assertFalse(active.house.build_mode)
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level),
                                 (active.region.base_x + 50, active.region.base_z + 52, 1))
                self.assertTrue(active.pending_load)
                PlayerBuildAreaProcessor(self.server.map_loader).process(player)
                self.assertEqual(player.packet_writer.send_raw.call_args.kwargs["context"], "REBUILD_REGION_DYNAMIC")
                if browser:
                    self.tick(player)
                else:
                    self.send_input(player, ClientProt.MAP_BUILD_COMPLETE, b"")
                self.assertFalse(active.pending_load)
                logout = PlayerLogoutProcess(self.server._players, Mock(), self.saver, self.bus)
                logout.queue_logout(player)
                logout.process()
                self.assertEqual(self.regions.region_count, 0)
                saved = self.repo.load(player.username)
                self.assertEqual((saved["cur_x"], saved["cur_z"], saved["cur_level"]), (2543, 3096, 0))
                self.assertEqual(saved["construction"]["tele_inside"], inside)
                self.assertEqual(saved["construction"]["rooms"][0]["kind"], "GARDEN")

    def test_house_refusals_do_not_create_a_house_charge_or_interrupt(self):
        self.enable_houses()
        for reason in ("inside", "outside", "no manager", "runes", "level", "book", "blocked"):
            with self.subTest(reason=reason):
                missing = reason in ("inside", "outside")
                player = self.house_player(owned=not missing)
                if missing:
                    self.send_input(player, *client_encoders.if_buttonx(116 << 16 | 31, 1))
                    self.send_input(player, *client_encoders.if_buttonx(370 << 16 | 9, 1))
                if reason == "runes":
                    _get_inv(player)[2] = None
                if reason == "level":
                    player.stats[STAT_MAGIC] = [39, xp_for_level(39) * 100]
                if reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 1)
                player.combat.target_index = 9
                before = list(_get_inv(player))
                denial = "Blocked" if reason == "blocked" else None
                manager = None if reason == "no manager" else self.regions
                with patch.object(current_world(), "instance_regions", manager), patch.object(current_world(), "teleport_validators", [lambda *_: denial]):
                    self.cast(player, 34, op=2 if reason == "outside" else 1)
                if missing:
                    self.assertIsNone(getattr(player, "poh_house", None))
                    message = "teleport outside it" if reason == "outside" else "use this spell"
                    self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                     social_codecs.game_message(f"You need to purchase a house before you can {message}."))
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.combat.target_index, 9)
                self.assertEqual(player.action_delay, -1)
                self.assertEqual(self.regions.region_count, 0)

    def test_house_landing_rechecks_player_access_and_ownership_before_allocating(self):
        self.enable_houses()
        for reason in ("death", "logout", "blocked", "lost house", "no manager"):
            with self.subTest(reason=reason):
                player = self.house_player()
                xp = player.stats[STAT_MAGIC][1]
                self.cast(player, 34)
                for _ in range(3):
                    self.tick(player)
                if reason == "death":
                    apply_typeless_hit(player, player.hp)
                if reason == "logout":
                    logout = PlayerLogoutProcess(self.server._players, Mock(), self.saver, self.bus)
                    logout.queue_logout(player)
                    logout.process()
                if reason == "lost house":
                    player.poh_house = None
                denial = "Blocked" if reason == "blocked" else None
                manager = None if reason == "no manager" else self.regions
                with patch.object(current_world(), "instance_regions", manager), patch.object(current_world(), "teleport_validators", [lambda *_: denial]):
                    self.tick(player)
                self.assertEqual(self.regions.region_count, 0)
                self.assertEqual(_get_inv(player)[:3], [None] * 3)
                self.assertIsNone(player.player_info_state.pending_teleport)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp)

    def test_house_options_redraw_persist_and_control_teleport_build_mode(self):
        self.enable_houses()
        player = self.house_player()
        ui = BrowserWidgetActions()
        ui.open_overlay(116, 161, 87)

        def click(group, child, *, allowed=True):
            uid = group << 16 | child
            self.assertEqual(ui.allows_action(uid, 1, -1, self.bus, player), allowed)
            self.send_input(player, *client_encoders.if_buttonx(uid, 1))

        click(370, 9, allowed=False)
        self.assertTrue(player.poh_house.tele_inside)
        click(116, 31)
        ui.record("if_open_sub", player.packet_writer.send_raw.call_args_list[0].args[1])
        click(370, 9)
        self.assertFalse(player.poh_house.tele_inside)
        self.assertEqual(player.packet_writer.send_raw.call_args.args, encode_varp(1047, (1 << 23) | 7, "")[:2])
        click(370, 11)
        self.assertTrue(self.saver.save(player))
        saved = self.repo.load(player.username)
        saved["varps"][1047] = 7
        player = self.mark_player()
        self.loader.apply_entity(player, saved)
        player._gameframe = SimpleNamespace(toplevel_id=161, overlays=[(218, 82, "magic"), (116, 87, "settings")])
        player.packet_writer.byte_offset = 0
        send_login_packets(player, self.bus, write=player.writer.write)
        self.loader.apply_varps(player, saved)
        self.assertEqual(player.varps.get_varbit(14670), 1)
        self.assertEqual(player.varps.get_varp(1047), (1 << 23) | 7)
        self.cast(player, 34, op=3)
        for _ in range(4):
            self.tick(player)
        self.assertTrue(player.poh_active.house.build_mode)
        click(116, 31)
        click(370, 12)
        self.assertEqual(player.packet_writer.send_raw.call_args.args, encode_varp(1047, (1 << 23) | 7, "")[:2])
        self.assertEqual(player.varps.get_varbit(14670), 0)
        self.assertEqual(player.varps.get_varbit(4744), 1)
        click(370, 8)
        self.assertTrue(player.poh_house.tele_inside)
        click(370, 21)
        self.assertEqual(self.regions.region_count, 0)
        self.assertEqual((player.cur_x, player.cur_z), (2543, 3096))

    def test_house_capacity_at_cast_and_arrival_and_outside_without_instances(self):
        self.enable_houses()
        player = self.house_player()
        inv = _get_inv(player)
        cost = list(inv)
        xp = player.stats[STAT_MAGIC][1]
        with patch.object(instance_region, "MAX_ROWS", 0):
            self.cast(player, 34)
        self.assertEqual(list(inv), cost)
        self.cast(player, 34)
        with patch.object(instance_region, "MAX_ROWS", 0):
            for _ in range(5):
                self.tick(player)
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual(player.stats[STAT_MAGIC][1], xp)
        self.assertEqual(self.regions.region_count, 0)
        inv[:3] = cost[:3]
        with patch.object(current_world(), "instance_regions", None):
            self.cast(player, 34, op=2)
            for _ in range(4):
                self.tick(player)
        self.assertEqual((player.cur_x, player.cur_z), (2543, 3096))
        self.assertEqual(player.stats[STAT_MAGIC][1], xp + 3000)

    def test_cape_portal_releases_the_house_and_saves_the_actual_landing(self):
        self.enable_houses()
        self.enable_held_input()
        SkillcapePlugin().startup(self.bus, self.server)
        for worn in (False, True):
            with self.subTest(worn=worn):
                player = self.house_player()
                self.bus.publish("loc_op2", 15482, session=player, info={"id": 15482})
                region = player.poh_active.region
                if worn:
                    player.ui.open_overlay(387, 161, 80)
                    get_inv(player, INV_WORN)[1] = (13342, 1)
                    click = client_encoders.if_subop(387 << 16 | 16, 6, -1, -1, 10)
                else:
                    _get_inv(player)[2] = (13280, 1)
                    click = client_encoders.if_subop(149 << 16, 3, 2, 13280, 19)
                self.send_input(player, *click)
                for _ in range(3):
                    self.tick(player)
                self.assertIsNone(player.poh_active)
                self.assertFalse(self.regions.is_active(region))
                self.assertTrue(self.saver.save(player))
                saved = self.repo.load(player.username)
                self.assertEqual((saved["cur_x"], saved["cur_z"], saved["cur_level"]), (3239, 6076, 0))
                self.assertEqual(saved["construction"]["location"], "YANILLE")

    def test_house_reentry_outside_and_other_teleports_release_the_old_region(self):
        self.enable_houses()
        for exit_spell, op, tile in ((34, 2, (2543, 3096)), (26, 1, (3213, 3424))):
            with self.subTest(exit_spell=exit_spell):
                player = self.house_player()
                self.bus.publish("loc_op3", 15482, session=player, info={"id": 15482})
                original = player.poh_active
                self.cast(player, 34)
                for _ in range(5):
                    self.tick(player)
                self.assertFalse(self.regions.is_active(original.region))
                self.assertFalse(player.poh_active.house.build_mode)
                self.assertEqual(self.regions.region_count, 1)
                _get_inv(player)[:4] = [(563, 1), (556, 3), (557, 1), (554, 1)]
                self.cast(player, exit_spell, op=op)
                for _ in range(4):
                    self.tick(player)
                self.assertEqual((player.cur_x, player.cur_z), tile)
                self.assertIsNone(player.poh_active)
                self.assertEqual(self.regions.region_count, 0)
                self.assertEqual(player.varps.get_varbit(2176), 0)
                self.assertTrue(self.saver.save(player))
                saved = self.repo.load(player.username)
                self.assertEqual((saved["cur_x"], saved["cur_z"]), tile)

    def test_boat_spells_refuse_both_visible_options_without_charging_or_moving_a_saved_boat(self):
        for browser, child, op in product((False, True), (82, 83), (1, 2, 3)):
            with self.subTest(browser=browser, child=child, op=op):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                player.varps.set_varbit(boat_slot_varbit(1, 0), 1)
                sailing = get_sailing_state(player)
                sailing.record(1, "raft", BoatLocation("docked", "Port Sarim"))
                self.assertEqual(previous_boat_slot(player), 1)
                saved = sailing.to_save()
                player.varps.flush_changed()
                inv = _get_inv(player)
                inv[:3] = [(563, 2), (557, 2), (555, 2)]
                before = list(inv)
                if browser:
                    self.browser_cast(player, 218 << 16 | child, op, expected=op <= 2)
                else:
                    self.cast(player, child, op=op)
                if op == 3:
                    player.packet_writer.send_raw.assert_not_called()
                else:
                    subject = "Last boat" if op == 2 else "Boat"
                    self.assertEqual(player.packet_writer.send_raw.call_args.args, social_codecs.game_message(
                        f"{subject} teleports need boat-location support before they can be cast."))
                self.assertEqual(list(inv), before)
                self.assertEqual(player.action_delay, -1)
                self.assertEqual(sailing.to_save(), saved)
                self.assertIsNone(player.player_info_state.pending_teleport)

    def test_teleport_menu_casts_only_visible_destinations(self):
        cases = (
            (26, 4585, 3500, (3213, 3424, 0), (3165, 3479, 0)),
            (37, 4560, 5550, (2757, 3479, 0), (2726, 3487, 0)),
            (50, 4548, 6800, (2549, 3114, 2), (2584, 3097, 0)),
        )
        for child, toggle, reward, town, alternate in cases:
            for browser, default, op in product((False, True), (0, 1), (1, 2, 3, 10)):
                with self.subTest(child=child, browser=browser, default=default, op=op):
                    player = self.mark_player()
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                    player.varps.set_varbit(toggle, default)
                    uid = 218 << 16 | child
                    spell = self.spells.get_by_component(uid)
                    inv = _get_inv(player)
                    cost = [(req.obj, req.count) for req in spell.obj_reqs]
                    inv[:len(cost)] = cost
                    start = player.cur_x, player.cur_z, player.cur_level
                    xp = player.stats[STAT_MAGIC][1]
                    target = {3 if default else 1: town, 2: alternate}.get(op)
                    loader = self.server.map_loader
                    loader.load_area.reset_mock()
                    loader.collision = player._collision_ref = CollisionFlagMap()
                    if browser:
                        self.browser_cast(player, uid, op, expected=target is not None)
                    else:
                        self.cast(player, child, op=op)
                    self.assertEqual(inv[:len(cost)], [None] * len(cost) if target else cost)
                    self.assertEqual(player.action_delay, self.server.tick + 5 if target else -1)
                    if target is None:
                        self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                        self.assertIsNone(player.player_info_state.pending_teleport)
                        continue
                    player.varps.set_varbit(toggle, 1 - default)
                    for _ in range(3):
                        self.tick(player)
                    self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                    loader.load_area.assert_not_called()
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), start)
                    x, z, plane = target
                    for dx, dz in product(range(-2, 3), repeat=2):
                        loader.collision.set(x + dx, z + dz, plane, BLOCK_PLAYERS)
                    loader.collision.set(x + 1, z, plane, 0)
                    self.tick(player)
                    loader.load_area.assert_not_called()
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (x + 1, z, plane))
                    self.assertEqual(player.stats[STAT_MAGIC][1], xp + reward)

    def browser_cast(self, player, uid, op, *, expected):
        ui = BrowserWidgetActions()
        action = dict(type="widget_action", uid=uid, op=op, slot=-1)
        forwarded = []

        async def stream():
            yield json.dumps(action)
            ui.open_overlay(218, 161, 82)
            yield json.dumps(action | {"subOpId": 1})
            yield json.dumps(action | {"slot": 0})
            yield json.dumps(action)
            ui.close_overlay(218)
            yield json.dumps(action)

        async def forward(*args):
            forwarded.append(args)
            self.send_input(player, *client_encoders.if_buttonx(*args))

        asyncio.run(relay_input(stream(), SimpleNamespace(if_buttonx=forward), player, self.server, ui))
        self.assertEqual(forwarded, [(uid, op, -1, -1)] if expected else [])

    def test_teleport_requires_mounted_static_button(self):
        for slot, mounted in ((0, True), (-1, False)):
            with self.subTest(slot=slot, mounted=mounted):
                player = self.mark_player()
                if not mounted:
                    player.ui.close_overlay(218)
                player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                inv = _get_inv(player)
                inv[:3] = [(563, 1), (556, 3), (554, 1)]
                before = list(inv)
                self.cast(player, 26, op=2, slot=slot)
                self.assertEqual(list(inv), before)
                self.assertEqual(player.action_delay, -1)

    def test_paid_teleport_checks_current_collision_after_the_wait(self):
        for obstacle in (BLOCK_PLAYERS, BLOCK_WALK, GROUND_DECOR, LOC):
            with self.subTest(obstacle=obstacle):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                _get_inv(player)[:4] = [(563, 1), (556, 3), (554, 1), None]
                collision = self.server.map_loader.collision = player._collision_ref = CollisionFlagMap()
                for x, z in product(range(3211, 3216), range(3422, 3427)):
                    collision.set(x, z, 0, obstacle)
                collision.set(3213, 3424, 0, 0)
                self.server.map_loader.load_area.reset_mock()
                self.cast(player, 26)
                for _ in range(3):
                    self.tick(player)
                self.server.map_loader.load_area.assert_not_called()
                collision.set(3213, 3424, 0, obstacle)
                collision.set(3214, 3424, 0, 0)
                collision.set(3212, 3424, 0, WALL_EAST)
                start_x, start_z = player.cur_x, player.cur_z
                self.tick(player)
                self.assertEqual((player.cur_x, player.cur_z), (3214, 3424))
                self.server.map_loader.load_area.assert_not_called()
                self.assertEqual(player.player_info_state.pending_teleport, (True, 3214 - start_x, 3424 - start_z, 0))
                self.assertEqual(player.player_info_state.pending_temp_move_speed, 127)

    def test_teleport_landing_radius_and_plane_follow_the_selected_spell(self):
        cases = (
            (0, 26, 2, (3165, 3479, 0), 4, 2),
            (0, 50, 1, (2549, 3114, 2), 4, 2),
            (0, 50, 2, (2584, 3097, 0), 4, 2),
            (1, 100, 1, (3097, 9881, 0), 5, 2),
            (2, 116, 1, (2113, 3915, 0), 4, 0),
            (3, 159, 1, (3109, 3351, 0), 4, 2),
            (0, 6, 1, (3221, 3218, 0), 16, 1),
            (1, 108, 1, (3087, 3504, 0), 16, 0),
            (2, 109, 1, (2113, 3915, 0), 16, 0),
            (3, 153, 1, (1700, 3882, 0), 16, 0),
        )
        for book, child, op, (x, z, plane), ticks, radius in cases:
            with self.subTest(book=book, child=child, op=op):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, book)
                spell = self.spells.get_by_component(218 << 16 | child)
                for slot, req in enumerate(spell.obj_reqs):
                    _get_inv(player)[slot] = (req.obj, req.count)
                loader = self.server.map_loader
                loader.load_area.reset_mock()
                loader.collision = player._collision_ref = CollisionFlagMap()
                for dx, dz in product(range(-3, 4), repeat=2):
                    loader.collision.set(x + dx, z + dz, plane, 0)
                self.cast(player, child, op=op)
                start = player.cur_x, player.cur_z
                for _ in range(ticks - 1):
                    self.tick(player)
                self.assertEqual((player.cur_x, player.cur_z), start)
                with patch("random.shuffle", lambda tiles: tiles.sort(reverse=True)):
                    self.tick(player)
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (x + radius, z + radius, plane))
                loader.load_area.assert_not_called()

    def test_teleport_falls_back_to_centre_if_the_only_exit_is_walled(self):
        player = self.mark_player()
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        _get_inv(player)[:4] = [(563, 1), (556, 3), (554, 1), None]
        collision = self.server.map_loader.collision
        for x, z in product(range(3211, 3216), range(3422, 3427)):
            collision.set(x, z, 0, BLOCK_WALK)
        collision.set(3214, 3424, 0, WALL_WEST)
        collision.set(3215, 3424, 0, 0)
        self.cast(player, 26)
        for _ in range(4):
            self.tick(player)
        self.assertEqual((player.cur_x, player.cur_z), (3213, 3424))

    def test_varrock_teleport_spends_at_cast_and_awards_xp_only_on_valid_arrival(self):
        for outcome in ("success", "blocked", "death", "logout", "alternate"):
            with self.subTest(outcome=outcome):
                player = self.mark_player()
                player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                inv = _get_inv(player)
                inv[:4] = [(563, 1), (556, 3), (554, 1), None]
                start = player.cur_x, player.cur_z
                xp = player.stats[STAT_MAGIC][1]
                self.server.map_loader.load_area.reset_mock()
                self.cast(player, 26, op=2 if outcome == "alternate" else 1)
                self.send_input(player, *encode_game_click(MoveGameClick(player.cur_x + 1, player.cur_z, 0)))
                self.assertEqual(inv[:3], [None, None, None])
                for _ in range(3):
                    self.tick(player)
                self.assertEqual((player.cur_x, player.cur_z), start)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                if outcome == "death":
                    apply_typeless_hit(player, player.hp)
                elif outcome == "logout":
                    PlayerLogoutProcess(self.server._players, Mock()).queue_logout(player)
                denial = "Blocked" if outcome == "blocked" else None
                with patch.object(current_world(), "teleport_validators", [lambda *_: denial]):
                    self.tick(player)
                landed = outcome in ("success", "alternate")
                if outcome == "blocked":
                    self.assertEqual(player.player_info_state.pending_seq, (-1, 0))
                elif landed:
                    self.assertEqual(player.player_info_state.pending_seq, (715, 0))
                self.server.map_loader.load_area.assert_not_called()
                destination = (3165, 3479) if outcome == "alternate" else (3213, 3424)
                self.assertEqual((player.cur_x, player.cur_z), destination if landed else start)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp + 3500 if landed else xp)
                self.assertEqual(player.varps.get_varp(892), 0)

    def telegrab_player(self):
        self.zones = self.enterContext(patch.object(current_world(), "zone_updates", ZoneUpdateQueue()))
        player = self.mark_player()
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        player.build_center_x, player.build_center_z = player.cur_x, player.cur_z
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        inv = _get_inv(player)
        inv[:4] = [(563, 2), (556, 2), None, None]
        return player, inv

    def target_ground_item(self, player, obj):
        self.send_input(player, *client_encoders.opobjt(218 << 16 | 30, -1, -1, obj.obj_id, obj.x, obj.z))

    def test_telegrab_charges_on_cast_and_transfers_metadata_on_landing(self):
        player, inv = self.telegrab_player()
        ground = self.server.ground_objs
        obj = ground.add(27624, 1, player.cur_x + 1, player.cur_z, meta={"charges": 17})
        self.target_ground_item(player, obj)
        self.assertEqual(inv[:2], [(563, 2), (556, 2)])
        process_interaction(player, Mock(), self.bus, self.server.tick)
        self.assertTrue(is_delayed(player))
        self.assertEqual(inv[:3], [(563, 1), (556, 1), None])
        self.assertEqual(ground.find_at(*obj.coord_key), [obj])
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertIn(encode_inv_full(INV_INVENTORY, inv)[:2], packets)
        self.assertIn(player_codecs.update_stat(STAT_MAGIC, 85, xp_for_level(85) + 43), packets)
        self.assertIn(effect_codecs.map_anim(144, 55, 50, 0, 56), packets)
        self.zones.clear_pending()
        player.packet_writer.reset_mock()

        self.tick(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(inv[2], (27624, 1))
        self.assertEqual(item_meta(inv[2]), {"charges": 17})
        self.assertFalse(ground.find_at(*obj.coord_key))
        PlayerZoneUpdateProcessor(SimpleNamespace(world=current_world()))._send_transient(player, {zone_key(*obj.coord_key)}, self.server.tick)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            zone_codecs.obj_del(27624, 1, *obj.coord_key),
        ])

    def test_telegrab_full_inventory_checks_whole_stack_before_spending_runes(self):
        player, inv = self.telegrab_player()
        inv[2:] = [(4151, 1)] * 26
        ground = self.server.ground_objs
        for obj_id, count, slot in ((27624, 1, (4151, 1)), (4151, 2, None), (995, 2, (995, 2147483646))):
            with self.subTest(obj=obj_id):
                inv[2] = slot
                obj = ground.add(obj_id, count, player.cur_x + 1, player.cur_z)
                self.target_ground_item(player, obj)
                process_interaction(player, Mock(), self.bus, self.server.tick)
                self.tick(player)
                self.assertEqual(inv[:3], [(563, 2), (556, 2), slot])
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100)
                self.assertEqual(ground.find_at(*obj.coord_key), [obj])
                ground.delete(obj)

    def test_telegrab_merges_private_coins_in_full_inventory_leaving_public_stack(self):
        player, inv = self.telegrab_player()
        inv[2] = (995, 2147483645)
        inv[3:] = [(4151, 1)] * 25
        ground = self.server.ground_objs
        public = ground.add(995, 10, player.cur_x + 1, player.cur_z)
        private = ground.add(995, 2, *public.coord_key, receiver=player.username)
        self.target_ground_item(player, private)
        process_interaction(player, Mock(), self.bus, self.server.tick)
        self.tick(player)
        self.assertEqual(inv[2], (995, 2147483647))
        self.assertEqual(ground.find_at(*public.coord_key), [public])

    def test_telegrab_revalidates_original_stack_after_flight(self):
        for change in ("replace", "private", "fill", "death", "logout"):
            with self.subTest(change=change):
                player, inv = self.telegrab_player()
                ground = self.server.ground_objs
                obj = ground.add(27624, 1, player.cur_x + 1, player.cur_z)
                self.target_ground_item(player, obj)
                process_interaction(player, Mock(), self.bus, self.server.tick)
                if change == "replace":
                    ground.delete(obj)
                    obj = ground.add(27624, 1, *obj.coord_key)
                elif change == "private":
                    obj.receiver = "other"
                elif change == "fill":
                    inv[2:] = [(4151, 1)] * 26
                elif change == "death":
                    player.hp = 0
                    player.combat.dying_ticks = 0
                else:
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(player)
                    logout.process()
                player.packet_writer.reset_mock()
                self.zones.clear_pending()
                process_queues(player)
                self.assertFalse(self.zones.pending)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100 + 4300)
                self.assertEqual(inv[:2], [(563, 1), (556, 1)])
                self.assertNotIn((27624, 1), inv)
                self.assertNotIn(zone_codecs.obj_del(27624, 1, *obj.coord_key),
                                 [c.args for c in player.packet_writer.send_raw.call_args_list])
                self.assertFalse(ground.find_at(player.cur_x, player.cur_z))
                self.assertEqual(ground.find_at(*obj.coord_key), [obj])
                ground.delete(obj)

    def test_telegrab_approach_stops_at_ten_tiles_or_cancels_before_cast(self):
        for action in ("cast", "walk", "replace"):
            with self.subTest(action=action):
                player, inv = self.telegrab_player()
                player.running = False
                ground = self.server.ground_objs
                obj = ground.add(27624, 1, player.cur_x + 12, player.cur_z)
                collision = player._collision_ref = CollisionFlagMap()
                for x in range(player.cur_x, obj.x + 1):
                    collision.set(x, obj.z, 0, 0)
                loader = Mock(collision=collision, find_path=Mock(return_value=[(obj.x, obj.z)]))
                self.target_ground_item(player, obj)
                process_interaction(player, loader, self.bus, self.server.tick)
                self.assertEqual(obj.x - player.cur_x, 11)
                self.assertEqual(inv[:2], [(563, 2), (556, 2)])
                if action == "walk":
                    self.send_input(player, *encode_game_click(MoveGameClick(player.cur_x, player.cur_z, 0)))
                elif action == "replace":
                    ground.delete(obj)
                    obj = ground.add(27624, 1, *obj.coord_key)
                self.tick(player)
                process_interaction(player, loader, self.bus, self.server.tick)
                self.assertIsNone(player.interaction)
                self.assertEqual(player.target_x, -1)
                if action == "cast":
                    self.assertEqual(obj.x - player.cur_x, 10)
                    self.assertEqual(inv[:2], [(563, 1), (556, 1)])
                    for _ in range(3):
                        self.tick(player)
                    self.assertIsNone(inv[2])
                    self.tick(player)
                    self.assertEqual(inv[2], (27624, 1))
                else:
                    self.assertEqual(inv[:2], [(563, 2), (556, 2)])
                    self.assertEqual(ground.find_at(*obj.coord_key), [obj])
                    ground.delete(obj)

    def test_telegrab_refuses_hidden_stack_and_requires_sight_before_payment(self):
        player, inv = self.telegrab_player()
        ground = self.server.ground_objs
        obj = ground.add(995, 20, player.cur_x - 1, player.cur_z, receiver="other")
        self.target_ground_item(player, obj)
        self.assertIsNone(player.interaction)
        self.assertEqual(player.target_x, -1)

        obj.receiver = ""
        collision = player._collision_ref = CollisionFlagMap()
        collision.set(player.cur_x, player.cur_z, 0, 0)
        collision.set(obj.x, obj.z, 0, WALL_EAST_PROJ_BLOCKER)
        self.target_ground_item(player, obj)
        process_interaction(player, Mock(find_path=Mock(return_value=[])), self.bus, self.server.tick)
        self.assertEqual(inv[:2], [(563, 2), (556, 2)])
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100)
        self.assertEqual(ground.find_at(*obj.coord_key), [obj])

    def test_telegrab_cannot_bypass_unfermented_wine_take(self):
        WineCreationPlugin().startup(self.bus, self.server)
        player, inv = self.telegrab_player()
        obj = self.server.ground_objs.add(1995, 1, player.cur_x + 1, player.cur_z)
        self.target_ground_item(player, obj)
        process_interaction(player, Mock(), self.bus, self.server.tick)
        self.assertEqual(inv[:3], [(563, 2), (556, 2), None])
        self.assertFalse(getattr(player, "_action_queue", None))
        self.send_input(player, *client_encoders.opobj(3, obj.obj_id, obj.x, obj.z))
        process_interaction(player, Mock(), self.bus, self.server.tick)
        self.assertEqual(inv[2], (1995, 1))
        player.stats[STAT_COOKING] = [99, xp_for_level(99) * 100]
        player.cur_x += 1
        for _ in range(19):
            self.tick(player)
        self.assertEqual(inv[2], (1995, 1))
        self.tick(player)
        self.assertEqual(inv[2], (1993, 1))
        self.assertEqual(player.stats[STAT_COOKING][1], (xp_for_level(99) + 200) * 100)
        self.assertFalse(self.server.ground_objs.find_at(*obj.coord_key))

    def demon(self, player):
        definition = self.defs.npcs[2005]
        self.enterContext(patch.dict(definition.params, {"param_65432": "1"}))
        world = self.server.npc_world
        if previous := world.get(7):
            world.delete(previous)
        npc = Npc(7, 2005, definition, player.cur_x + 1, player.cur_z, 0, hp=79, max_hp=79)
        world._register(npc)
        return npc

    def target_spell(self, player, child, npc):
        packet = client_encoders.opnpct(218 << 16 | child, -1, -1, npc.index)
        self.send_input(player, *packet, npc_world=self.server.npc_world)

    def test_mark_refusals(self):
        self.check_buff_refusals(175, self.mark_player, 59)

    def test_mark_uses_earned_level_after_xp_and_staff_at_cast(self):
        for staff, duration in ((None, 180), (29594, 900), (33184, 180)):
            with self.subTest(staff=staff):
                player = self.mark_player()
                player.stats[STAT_MAGIC] = [65, (xp_for_level(60) - 70) * 100]
                player.worn[3] = (staff, 1) if staff else None
                self.cast(player, 175)
                self.cast(player, 175)
                player.worn[3] = None
                self.assertEqual(player.combat.mark_of_darkness_until, 100 + duration)
                self.assertEqual(player.action_delay, 103)
                self.assertEqual(player.stats[STAT_MAGIC], [65, xp_for_level(60) * 100])
                self.assertEqual(_get_inv(player)[:3], [(566, 7), (554, 14), (564, 1)])
                self.assertEqual(player.player_info_state.pending_seq, (8970, 0))
                packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                self.assertEqual(packets.count(effect_codecs.player_spot(1, 1852, 0, 0, 0)), 1)
                self.assertEqual(packets[-2:], [encode_varp(3079, 100, "")[:2],
                                                script_codecs.run_client_script(5931, 3120, duration)])

    def test_mark_recast_replaces_warning_and_expiry_failed_cast_keeps_both(self):
        player = self.mark_player(59)
        self.cast(player, 175)
        self.server.tick = 267
        self.cast(player, 175)
        self.assertEqual(player.combat.mark_of_darkness_until, 444)
        self.assertIsNone(_get_inv(player)[2])
        self.tick(player)
        self.server.tick = 277
        self.cast(player, 175)
        self.tick(player)
        self.assertEqual(player.combat.mark_of_darkness_until, 444)
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(59) + 140) * 100)
        warning = social_codecs.game_message("Your Mark of Darkness is about to run out.")
        faded = social_codecs.game_message("Your Mark of Darkness has faded away.")
        for tick in range(433, 446):
            self.server.tick = tick
            self.tick(player)
            packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
            self.assertEqual(packets.count(warning), int(tick >= 434))
            self.assertEqual(packets.count(faded), int(tick >= 444))
            self.assertEqual(packets.count(effect_codecs.player_spot(1, 1886, 0, 0, 0)), int(tick >= 444))
            self.assertEqual(player.combat.mark_of_darkness_until, 444 if tick < 444 else 0)

    def test_mark_logout_keeps_only_icon_preference(self):
        player = self.mark_player()
        player.varps.set_varbit(12406, 1)
        self.cast(player, 175)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.mark_player()
        saved = repo.load(player.username)
        AccountLoader(repo).apply_entity(restored, saved)
        AccountLoader(repo).apply_varps(restored, saved)
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varbit(12406), 1)
        self.assertEqual(restored.combat.mark_of_darkness_until, 0)
        self.demon(restored)
        self.assertEqual(self.cast_at_npc(restored, 172, npc_id=2005), 16)

    def test_mark_combat_rolls_ignore_icon_preference(self):
        manager = self.server.spell_attack_manager
        accuracy = PvNMagicAccuracy(None, self.equipment, manager.npc_combat,
                                    CombatMagicAttributeCollector(self.equipment), CombatNpcAttributeCollector())
        spell = self.spells.get_obj_spell(20398)
        for hidden in (0, 1):
            for staff in (False, True):
                with self.subTest(hidden=hidden, staff=staff):
                    player = self.mark_player()
                    npc = self.demon(player)
                    player.varps.set_varbit(12406, hidden)
                    if staff:
                        player.worn[3] = (29594, 1)

                    def roll(obj):
                        return accuracy.get_spell_hit_chance(player, npc, obj, spell.spellbook, False)

                    with patch("api.combat.combat_formulas.pvn_formulas.calculate_hit_chance",
                               side_effect=lambda attack, defence: attack):
                        base = roll(21826)
                        for marked in (False, True):
                            if marked:
                                self.cast(player, 175)
                            bonus = (40 if marked else 20) * (2 if staff else 1)
                            self.assertEqual(roll(spell.obj), base * (100 + bonus) // 100)
                            with patch.dict(npc.defn.params, {"param_65426": "1"}):
                                self.assertEqual(roll(spell.obj), base * (100 + bonus * 7 // 10) // 100)
                            with patch.dict(npc.defn.params, {"param_65432": "0"}):
                                self.assertEqual(roll(spell.obj), base)
                            self.assertEqual(roll(21826), base)
                            maximum = manager.max_hit.get_spell_max_hit(
                                player, npc, spell.obj, spell.spellbook, 16, 5, False)[1]
                            unmarked_max, marked_max = (17, 25) if staff else (16, 20)
                            self.assertEqual(maximum, marked_max if marked else unmarked_max)
                            with patch.dict(npc.defn.params, {"param_65432": "0"}):
                                self.assertEqual(manager.max_hit.get_spell_max_hit(
                                    player, npc, spell.obj, spell.spellbook, 16, 5, False)[1], unmarked_max)
                    self.assertEqual(player.varps.get_varbit(12406), hidden)

    def test_native_demonbane_cast_pays_once_and_lands_after_two_ticks(self):
        for child, damage, xp, launch, cost in (
            (172, 20, 2700, 1865, [(566, 7), (554, 11), (564, 1), (562, 1)]),
            (173, 28, 3600, 1867, [(566, 6), (554, 9), (564, 1), (562, 2)]),
            (174, 37, 4350, 1869, [(566, 5), (554, 7), (564, 1), (562, 2)]),
        ):
            with self.subTest(child=child):
                self.server.tick = 100
                player = self.mark_player()
                npc = self.demon(player)
                self.cast(player, 175)
                self.target_spell(player, child, npc)
                self.assertEqual(player.combat.cast_spell, child)
                with (patch("api.combat.attack_manager.random.randint", side_effect=lambda low, high: high),
                      patch("api.combat.attack_manager._broadcast_proj_anim") as projectile):
                    for tick in range(100, 104):
                        self.tick(player)
                        process_interaction(player, Mock(), self.bus, tick)
                    projectile.assert_not_called()
                self.assertIsNone(player.interaction)
                self.assertIsNone(player.combat.target_index)
                self.assertEqual(player.action_delay, 108)
                self.assertEqual(player.player_info_state.pending_seq, (8977, 0))
                self.assertEqual(_get_inv(player)[:4], cost)
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(85) + 70 + damage * 2) * 100 + xp)
                packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                self.assertIn(effect_codecs.player_spot(1, launch, 0, 0, 0), packets)
                self.assertIn(effect_codecs.npc_spot(7, launch + 1, 0, 56, 0), packets)
                for tick in (104, 105):
                    apply_pending_hits(self.server, self.server.combat_system.npc_combat, {}, player, player.combat, tick)
                    self.assertEqual(npc.hp, 79 if tick == 104 else 79 - damage)
                self.assertEqual(npc.hitsplats[0][1], damage)

    def test_demonbane_rejects_players_and_non_demons_before_payment(self):
        player = self.mark_player()
        target = self.lunar_player(index=2)
        npc = Npc(7, 3106, self.defs.npcs[3106], player.cur_x + 1, player.cur_z, 0, hp=100, max_hp=100)
        self.server.npc_world.npcs[npc.index] = npc
        before = list(_get_inv(player))
        self.cast(player, 172, target)
        self.target_spell(player, 172, npc)
        process_interaction(player, Mock(), self.bus, 100)
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(social_codecs.game_message("This spell only affects demons.")), 2)
        self.assertEqual(list(_get_inv(player)), before)
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.combat.target_index)
        self.assertFalse(player.combat.pending_hits)

    def test_stale_npc_spell_approach_clears_target_and_route_without_payment(self):
        for change in ("deleted", "replaced", "respawned", "dead", "level", "type", "unreachable"):
            with self.subTest(change=change):
                player = self.mark_player()
                npc = self.demon(player)
                npc.cur_x += 12
                self.target_spell(player, 172, npc)
                self.assertEqual(player.combat.target_index, npc.index)
                self.assertEqual(player.target_x, npc.cur_x)
                if change == "deleted":
                    self.server.npc_world.delete(npc)
                elif change == "replaced":
                    self.demon(player)
                elif change == "respawned":
                    npc.spawn_generation += 1
                elif change == "dead":
                    npc.dead = True
                elif change == "level":
                    npc.level += 1
                elif change == "type":
                    npc.type_id += 1
                player.prev_x, player.prev_z = player.cur_x, player.cur_z
                process_interaction(player, Mock(find_path=Mock(return_value=[])), self.bus, self.server.tick)
                self.assertIsNone(player.interaction)
                self.assertIsNone(player.combat.cast_spell)
                self.assertIsNone(player.combat.target_index)
                self.assertEqual((player.target_x, player.target_z), (-1, -1))
                self.assertEqual(_get_inv(player)[3], (562, 2))
                self.assertFalse(player.combat.pending_hits)

    def test_mark_cancels_pending_npc_cast_and_its_route(self):
        player = self.mark_player()
        npc = self.demon(player)
        npc.cur_x += 12
        self.target_spell(player, 172, npc)
        self.assertEqual(player.target_x, npc.cur_x)
        self.cast(player, 175)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.combat.cast_spell)
        self.assertIsNone(player.combat.target_index)
        self.assertEqual((player.target_x, player.target_z), (-1, -1))
        self.assertEqual(_get_inv(player)[3], (562, 2))

    def test_manual_spell_checks_requirements_before_single_combat(self):
        player = self.mark_player(59)
        npc = self.demon(player)
        npc.aggressive_player = 2
        npc.last_combat = 100
        with patch("api.combat.combat_scripts.combat_pvn.in_multiway", return_value=False):
            self.target_spell(player, 174, npc)
            self.assertEqual(player.packet_writer.send_raw.call_args.args,
                             social_codecs.game_message("Your Magic level is not high enough for this spell."))
            self.target_spell(player, 172, npc)
            self.assertEqual(player.packet_writer.send_raw.call_args.args,
                             social_codecs.game_message("Someone else is fighting that."))
        self.assertIsNone(player.interaction)
        self.assertEqual(_get_inv(player)[3], (562, 2))

    def test_manual_spell_preflight_and_recheck_on_swing(self):
        player = self.mark_player()
        npc = self.demon(player)
        self.target_spell(player, 175, npc)
        self.assertIsNone(player.interaction)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        self.target_spell(player, 172, npc)
        self.assertIsNone(player.interaction)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        self.target_spell(player, 172, npc)
        self.assertIsNotNone(player.interaction)
        _get_inv(player)[3] = None
        process_interaction(player, Mock(), self.bus, 100)
        self.assertIsNone(player.interaction)
        self.target_spell(player, 172, npc)
        self.assertIsNone(player.interaction)
        self.assertEqual(_get_inv(player)[1], (554, 14))
        self.assertFalse(player.combat.pending_hits)

    def test_demonbane_autocast_splash_and_expiry(self):
        player = self.mark_player()
        npc = self.demon(player)
        self.cast(player, 175)
        player.worn[3] = (29594, 1)
        player.varps.set_varbit(275, 1)
        player.varps.set_varbit(276, 53)
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        self.server.tick = 354
        with patch.object(self.server.spell_attack_manager, "roll_splash", return_value=True):
            self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, 354))
        self.assertEqual(player.combat.pending_hits[-1].damage, 0)
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(85) + 97) * 100)
        self.assertIn(effect_codecs.npc_spot(7, 85, 124, 56, 0),
                      [c.args for c in player.packet_writer.send_raw.call_args_list])
        self.server.tick = 355
        self.tick(player)
        self.assertEqual(player.combat.mark_of_darkness_until, 0)
        with patch("api.combat.attack_manager.random.randint", side_effect=lambda low, high: high):
            self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, 359))
        self.assertEqual(player.combat.pending_hits[-1].damage, 17)

    def prepare_lure(self):
        player = self.mark_player(50)
        _get_inv(player)[:4] = [(560, 2), (561, 2), None, None]
        world = self.server.npc_world
        world.collision = CollisionFlagMap()
        player.cur_x, player.cur_z = 3200, 3200
        world.collision.set(3200, 3200, 0, 0)
        npc = world.spawn(3106, 3204, 3200, 0, stationary=True)
        npc.hp = npc.max_hp = 7
        return player, npc

    def cast_lure(self, player, npc):
        self.target_spell(player, 187, npc)
        self.assertEqual(player.combat.cast_spell, 187)
        process_interaction(player, Mock(), self.bus, self.server.tick)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.combat.target_index)

    def advance_lure(self, player, tick):
        world = self.server.npc_world
        self.server.tick = tick
        world.process_world_main(tick)
        world.process_tick()
        if player.logged_in:
            self.tick(player)
        world.post_tick()

    def test_dark_lure_takes_one_payment_and_routes_to_the_impact_position_without_a_hit(self):
        player, npc = self.prepare_lure()
        with patch("api.combat.attack_manager._broadcast_proj_anim") as broadcast:
            self.cast_lure(player, npc)
        shot = broadcast.call_args.args[1]
        self.assertEqual((shot.spotanim, shot.start_time, shot.end_time, shot.start_height, shot.end_height,
                          shot.source_index, shot.target_index), (1883, 51, 86, 172, 124, -2, 2))
        self.assertEqual((shot.start_coord, shot.end_coord), ((0, 3200, 3200), (0, 3204, 3200)))
        self.assertEqual(player.player_info_state.pending_seq, (8974, 0))
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertIn(effect_codecs.player_spot(1, 1882, 0, 0, 0), packets)
        self.assertIn(effect_codecs.npc_spot(1, 1884, 124, 86, 0), packets)
        self.assertEqual(_get_inv(player)[:2], [(560, 1), (561, 1)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(50) + 60) * 100)
        self.assertEqual(player.varps.get_varbit(12289), 1)
        self.assertEqual(player.combat.pending_hits, [])
        self.assertFalse(player.combat.engaged_npcs)
        self.assertEqual(npc.retaliate_queue, [])
        self.assertEqual(npc.last_combat, 0)
        for tick in (101, 102):
            self.advance_lure(player, tick)
            self.assertEqual((npc.cur_x, npc.dark_lure_until), (3204, 0))
        player.cur_x = 3201
        self.advance_lure(player, 103)
        self.assertEqual((npc.cur_x, npc.dark_lure_until), (3203, 205))
        player.cur_x = 3200
        self.advance_lure(player, 104)
        self.advance_lure(player, 105)
        self.assertEqual((npc.cur_x, npc.hp), (3202, 7))
        self.assertIsNone(npc.route_destination)
        self.assertIsNone(npc.target_index)
        self.assertEqual(npc.hitsplats, [])

    def test_dark_lure_splash_retaliates_and_starts_full_cooldown(self):
        player, npc = self.prepare_lure()
        with patch.object(self.server.spell_attack_manager, "roll_splash", return_value=True):
            self.cast_lure(player, npc)
        self.assertEqual(npc.retaliate_queue, [(player.combat.identity, 101)])
        hit, = player.combat.pending_hits
        self.assertEqual((hit.damage, hit.delay), (0, 3))
        self.assertIn(effect_codecs.npc_spot(1, 85, 124, 86, 0),
                      [c.args for c in player.packet_writer.send_raw.call_args_list])
        for tick in range(101, 117):
            self.advance_lure(player, tick)
            self.assertEqual(player.varps.get_varbit(12289), 1)
        self.assertEqual(npc.dark_lure_until, 0)
        self.server.tick = 116
        self.cast_lure(player, npc)
        self.assertIn(social_codecs.game_message("You can only cast Dark Lure every 10 seconds."),
                      [c.args for c in player.packet_writer.send_raw.call_args_list])
        self.assertEqual(_get_inv(player)[:2], [(560, 1), (561, 1)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(50) + 60) * 100)
        self.advance_lure(player, 117)
        self.assertEqual(player.varps.get_varbit(12289), 0)

    def test_rejected_lure_only_interrupts_an_active_combat_approach(self):
        for attacking in (False, True):
            with self.subTest(attacking=attacking):
                player, npc = self.prepare_lure()
                other = self.lunar_player(index=2)
                pending = player.interaction = SimpleNamespace(kind="npc", pathing_target=npc)
                player.combat.target_index = npc.index if attacking else None
                dest = player.cur_x + 4
                set_route(player, dest, player.cur_z)
                self.cast(player, 187, other)
                self.assertIs(player.interaction, None if attacking else pending)
                self.assertEqual(player.target_x, -1 if attacking else dest)
                self.assertIsNone(player.combat.target_index)
                self.assertEqual(_get_inv(player)[:2], [(560, 2), (561, 2)])

    def test_dark_lure_rejects_players_and_active_lures_then_accepts_on_expiry(self):
        player, npc = self.prepare_lure()
        self.cast(player, 187, self.lunar_player(index=2))
        npc.dark_lure_until = 105
        self.cast_lure(player, npc)
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertIn(social_codecs.game_message("This spell can only be cast on monsters."), packets)
        self.assertIn(social_codecs.game_message("That creature is already under the effect of a Dark Lure."), packets)
        self.assertEqual(_get_inv(player)[:2], [(560, 2), (561, 2)])
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(50) * 100)
        self.assertEqual(player.varps.get_varbit(12289), 0)
        self.server.tick = 105
        self.cast_lure(player, npc)
        self.assertEqual(_get_inv(player)[:2], [(560, 1), (561, 1)])

    def test_dark_lure_failed_payment_and_login_leave_no_cooldown(self):
        player, npc = self.prepare_lure()
        self.target_spell(player, 187, npc)
        _get_inv(player)[1] = None
        process_interaction(player, Mock(), self.bus, 100)
        self.assertEqual(_get_inv(player)[0], (560, 2))
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(50) * 100)
        self.assertFalse(tick_action_deadline(player, varbits.arceuus_dark_lure_cooldown))
        player.varps.set_varbit(12289, 1)
        self.bus.publish_unbound("session_engine_login", session=player)
        self.assertEqual(player.varps.get_varbit(12289), 0)

    def test_dark_lure_cancels_if_either_slot_is_lost_in_flight(self):
        world = self.server.npc_world
        for case in ("killed", "despawned", "replaced", "respawned", "logout", "reassigned"):
            with self.subTest(case=case):
                self.server.tick = 100
                player, npc = self.prepare_lure()
                self.cast_lure(player, npc)
                self.advance_lure(player, 101)
                if case == "killed":
                    npc.dead = True
                    npc.hp = 0
                elif case == "despawned":
                    world.delete(npc)
                elif case == "replaced":
                    world.delete(npc)
                    world._register(Npc(npc.index, 3106, npc.defn, 3204, 3200, 0, hp=7))
                elif case == "respawned":
                    world.despawn(npc, 1)
                elif case == "logout":
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(player)
                    logout.process()
                else:
                    self.mark_player()
                self.advance_lure(player, 102)
                self.advance_lure(player, 103)
                self.assertEqual(npc.dark_lure_until, 0)
                self.assertIsNone(npc.route_destination)
                if world.get(npc.index):
                    self.assertEqual(world.get(npc.index).dark_lure_until, 0)

    def test_blocked_lure_route_can_be_replaced_by_normal_wandering(self):
        player, npc = self.prepare_lure()
        self.cast_lure(player, npc)
        world = self.server.npc_world
        world.collision.set(3203, 3200, 0, -1)
        for tick in (101, 102, 103):
            self.advance_lure(player, tick)
        self.assertEqual(npc.route_destination, (3201, 3200))
        npc.wander_radius = 2
        with patch("engine.game.npc_world.random.random", return_value=0), \
                patch("engine.game.npc_world.random.choice", return_value=(0, 1)):
            self.advance_lure(player, 104)
        self.assertEqual((npc.cur_x, npc.cur_z), (3204, 3201))
        self.assertIsNone(npc.route_destination)

    def test_dark_lure_obeys_collision_freeze_and_movement_lock_and_clears_on_respawn(self):
        world = self.server.npc_world
        for case in ("blocked", "frozen", "locked"):
            with self.subTest(case=case):
                self.server.tick = 100
                player, npc = self.prepare_lure()
                self.cast_lure(player, npc)
                if case == "blocked":
                    world.collision.set(3203, 3200, 0, -1)
                elif case == "frozen":
                    npc.frozen_until = 104
                else:
                    npc.movement_locked = True
                for tick in (101, 102, 103):
                    self.advance_lure(player, tick)
                self.assertEqual((npc.cur_x, npc.dark_lure_until), (3204, 205))
                world.collision.set(3203, 3200, 0, 0)
                npc.movement_locked = False
                self.advance_lure(player, 104)
                self.assertEqual(npc.cur_x, 3203 if case == "blocked" else 3204)
                world.despawn(npc, 1)
                self.advance_lure(player, 105)
                self.assertEqual((npc.dark_lure_until, npc.route_destination), (0, None))

    def prepare_hold(self, child=178):
        player = self.mark_player()
        spell = self.spells.get_by_component(218 << 16 | child)
        player.varps.set_varbit(VARBIT_SPELLBOOK, spell.spellbook.value)
        _get_inv(player)[:4] = [None] * 4
        for slot, req in enumerate(spell.obj_reqs):
            _get_inv(player)[slot] = (req.obj, req.count)
        return player, self.demon(player)

    def cast_hold(self, player, npc, child=178, roll=0):
        self.target_spell(player, child, npc)
        self.assertEqual(player.combat.cast_spell, child)
        with (patch("content.skills.magic.elemental_spells.randrange", return_value=roll),
              patch("api.combat.attack_manager.random.randint", side_effect=lambda low, high: high)):
            process_interaction(player, Mock(), self.bus, self.server.tick)

    def land_hold(self, player, tick=100):
        combat = self.server.combat_system
        for now in (tick + 1, tick + 2):
            apply_pending_hits(self.server, combat.npc_combat, combat.seq_durations, player, player.combat,
                               now, toxins=combat.npc_toxins)
        self.assertEqual(player.combat.pending_hits, [])

    def test_grasp_manual_cast_cost_damage_and_graphics(self):
        for child, runes, xp, damage, launch, ticks in (
            (176, [(562, 1), (556, 4)], 2250, 12, 1856, 2),
            (177, [(560, 1), (557, 8)], 3300, 17, 1859, 3),
            (178, [(565, 1), (554, 12)], 4650, 24, 1862, 4),
        ):
            with self.subTest(child=child), patch("api.combat.attack_manager._broadcast_proj_anim") as travel:
                player, npc = self.prepare_hold(child)
                self.assertEqual(_get_inv(player)[:2], runes)
                self.cast_hold(player, npc, child)
                travel.assert_not_called()
                self.assertIsNone(player.interaction)
                self.assertEqual(player.action_delay, 105)
                self.assertEqual(player.player_info_state.pending_seq, (8972, 0))
                self.assertEqual(_get_inv(player)[:2], [None, None])
                hit, = player.combat.pending_hits
                self.assertEqual((hit.damage, hit.delay), (damage, 2))
                packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                self.assertIn(effect_codecs.player_spot(1, launch, 0, 0, 0), packets)
                self.assertIn(effect_codecs.npc_spot(7, launch + 2, 0, 56, 0), packets)
                bind = effect_codecs.npc_spot(7, launch + 1, 0, 0, 1)
                for now in (101, 102):
                    apply_pending_hits(self.server, self.server.combat_system.npc_combat, {}, player, player.combat, now)
                    self.assertEqual(npc.hp, 79 if now == 101 else 79 - damage)
                    self.assertEqual(npc.frozen_until, 0 if now == 101 else 102 + ticks)
                    packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                    self.assertEqual(packets.count(bind), int(now == 102))
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100 + xp + damage * 200)

    def test_grasp_roll_uses_mark_at_cast_even_if_it_expires_in_flight(self):
        for child, base in ((176, 10), (177, 25), (178, 50)):
            for marked, chance in ((False, base), (True, 2 * base)):
                for roll in (chance - 1, chance):
                    if roll == 100:
                        continue
                    with self.subTest(child=child, marked=marked, roll=roll):
                        self.server.tick = 100
                        player, npc = self.prepare_hold(child)
                        player.varps.set_varbit(12406, int(not marked))
                        if marked:
                            _get_inv(player)[2:4] = [(566, 1), (564, 1)]
                            self.cast(player, 175)
                            self.assertEqual(player.combat.mark_of_darkness_until, 355)
                        self.server.tick = 354
                        self.cast_hold(player, npc, child, roll)
                        self.server.tick = 355
                        self.tick(player)
                        self.assertEqual(player.combat.mark_of_darkness_until, 0)
                        self.land_hold(player, 354)
                        self.assertLess(npc.hp, 79)
                        self.assertEqual(npc.frozen_until > 0, roll < chance)

    def test_grasp_autocast_splash_and_accurate_zero(self):
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        for child, slot in ((176, 56), (177, 57), (178, 58)):
            for splash in (False, True):
                with self.subTest(child=child, splash=splash):
                    player, npc = self.prepare_hold(child)
                    player.worn[3] = (29594, 1)
                    player.varps.set_varbit(275, 1)
                    player.varps.set_varbit(276, slot)
                    with (patch.object(self.server.spell_attack_manager, "roll_splash", return_value=splash),
                          patch.object(self.server.spell_attack_manager, "roll_max_hit", return_value=0),
                          patch("content.skills.magic.elemental_spells.randrange", return_value=0) as roll):
                        self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, 100))
                        self.assertEqual(roll.call_count, int(not splash))
                    self.land_hold(player)
                    self.assertEqual(npc.hp, 79)
                    self.assertEqual(npc.frozen_until > 0, not splash)
                    packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                    self.assertEqual(effect_codecs.npc_spot(7, 85, 124, 56, 0) in packets, splash)
                    self.assertEqual(_get_inv(player)[:2], [None, None])

    def test_grasp_rechecks_level_book_and_runes(self):
        for reason in ("level", "book", "runes"):
            with self.subTest(reason=reason):
                player, npc = self.prepare_hold()
                self.target_spell(player, 178, npc)
                self.assertEqual(player.combat.cast_spell, 178)
                if reason == "level":
                    player.stats[STAT_MAGIC][0] = 78
                elif reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                else:
                    _get_inv(player)[1] = (554, 11)
                before = list(_get_inv(player))
                process_interaction(player, Mock(), self.bus, 100)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100)
                self.assertEqual(player.combat.pending_hits, [])
                self.assertIsNone(player.interaction)

    def test_grasp_and_ice_check_immunity_and_resistance_on_impact_without_blocking_damage(self):
        spells = ((178, 24, 4), (84, 16, 8))
        cases = (
            (110, 0, 0, 0, False), (98, 0, 0, 0, False), (97, 0, 0, 0, True),
            (0, 103, 0, 0, False), (0, 0, 100, 99, False),
            (0, 0, 25, 24, False), (0, 0, 25, 25, True),
        )
        for (child, damage, duration), (frozen, immune, resistance, roll, held) in product(spells, cases):
            with self.subTest(child=child, frozen=frozen, immune=immune, resistance=resistance, roll=roll):
                player, npc = self.prepare_hold(child)
                self.cast_hold(player, npc, child)
                npc.frozen_until, npc.freeze_immune_until = frozen, immune
                npc.route_destination = (3200, 3200)
                self.server.combat_system.npc_combat[npc.type_id].freeze_resistance = resistance
                with patch("content.skills.magic.elemental_spells.randrange", return_value=roll):
                    self.land_hold(player)
                self.assertEqual(npc.hp, 79 - damage)
                self.assertEqual(npc.frozen_until, 102 + duration if held else frozen)
                self.assertEqual(npc.route_destination, None if held else (3200, 3200))
                packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
                self.assertEqual(effect_codecs.npc_spot(7, 1863, 0, 0, 1) in packets, child == 178 and held)

    def test_freeze_resistance_is_loaded_for_crab_and_moon_bosses(self):
        path = Path(__file__).resolve().parents[1] / "data/rsmod_npcs.toml"
        defs = NpcCombatDefs(self.defs, path, {}, sym_resolve.load_sym_names(self.dumps.path, "obj.sym"))
        for npc_id in (14779, 13016, 13017, 13018):
            self.assertEqual(defs.get(npc_id).freeze_resistance, 100)
        self.assertEqual(defs.get(2005).freeze_resistance, 0)

    def test_grasp_and_ancient_effects_require_the_original_spawn_and_caster(self):
        cases = ("dead", "lethal", "despawn", "replacement", "respawn", "disconnect", "logout", "reassigned")
        for child, case in product((178, 84, 88, 92, 96), cases):
            with self.subTest(child=child, case=case):
                player, npc = self.prepare_hold(child)
                player.hp = 5
                self.server.combat_system.npc_combat[npc.type_id].attack = 100
                self.cast_hold(player, npc, child)
                if case == "dead":
                    npc.dead = True
                elif case == "lethal":
                    npc.hp = 1
                elif case == "despawn":
                    self.server.npc_world.delete(npc)
                elif case == "replacement":
                    npc = self.demon(player)
                elif case == "respawn":
                    npc.spawn_generation += 1
                elif case in ("disconnect", "logout"):
                    logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
                    logout.queue_logout(player)
                    if case == "logout":
                        logout.process()
                else:
                    self.mark_player()
                with patch("content.skills.magic.ancient_spells.randrange", return_value=0) as roll:
                    self.land_hold(player)
                    roll.assert_not_called()
                self.assertFalse(self.server.combat_system.npc_toxins._active)
                self.assertEqual(player.hp, 8 if child == 88 and case == "lethal" else 5)
                if case == "lethal":
                    self.assertTrue(npc.dead)
                elif case not in ("disconnect", "logout", "reassigned"):
                    self.assertEqual(npc.hp, 79)
                self.assertEqual(npc.frozen_until, 0)
                self.assertIsNone(npc.levels)
                self.assertNotIn(effect_codecs.npc_spot(7, 1863, 0, 0, 1),
                                 [c.args for c in player.packet_writer.send_raw.call_args_list])

    def test_standard_holds_keep_their_projectile_and_reject_immune_targets_before_payment(self):
        for child, damage, duration in ((23, 2, 8), (42, 3, 16), (69, 5, 24)):
            with self.subTest(child=child), patch("api.combat.attack_manager._broadcast_proj_anim") as flight:
                player, npc = self.prepare_hold(child)
                npc.freeze_immune_until = 101
                before = list(_get_inv(player))
                self.cast_hold(player, npc, child)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(85) * 100)
                self.assertEqual(player.combat.pending_hits, [])
                flight.assert_not_called()
                player, npc = self.prepare_hold(child)
                self.cast_hold(player, npc, child)
                self.assertEqual(flight.call_args.args[1].spotanim, 178)
                self.land_hold(player)
                self.assertEqual((npc.hp, npc.frozen_until), (79 - damage, 102 + duration))

    def test_ice_accurate_zero_freezes_with_cast_time_weapon_but_splash_does_not(self):
        spells = ((84, 8, 8, 3400), (86, 16, 17, 4000), (85, 24, 26, 4600), (87, 32, 35, 5200))
        for (child, base, boosted, xp), sceptre, splash in product(spells, (False, True), (False, True)):
            with self.subTest(child=child, sceptre=sceptre, splash=splash):
                player, npc = self.prepare_hold(child)
                player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
                player.worn[3] = (27624, 1) if sceptre else None
                manager = self.server.spell_attack_manager
                with (patch.object(manager, "roll_splash", return_value=splash),
                      patch.object(manager, "roll_max_hit", return_value=0)):
                    self.cast_hold(player, npc, child)
                player.worn[3] = None if sceptre else (27624, 1)
                hit, = player.combat.pending_hits
                self.assertEqual(hit.target_life, (npc, npc.spawn_generation))
                self.assertEqual(hit.delay, 2)
                self.assertEqual(npc.frozen_until, 0)
                self.land_hold(player)
                self.assertEqual(npc.hp, 79)
                duration = boosted if sceptre else base
                self.assertEqual(npc.frozen_until, 0 if splash else 102 + duration)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + xp)
                self.assertEqual(_get_inv(player)[:3], [None] * 3)

    def test_ice_blitz_autocast_sceptres_and_ordinary_ancient_staff(self):
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        for weapon in (27624, 27626, 28260, 28262, 28264, 28266, 28473, 28474, 28475, 28476, 4675):
            with self.subTest(weapon=weapon):
                player, npc = self.prepare_hold(85)
                player.worn[3] = (weapon, 1)
                player.varps.set_varbit(275, 1)
                player.varps.set_varbit(276, 42)
                self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, 100))
                player.worn[3] = None
                self.land_hold(player)
                self.assertEqual(npc.frozen_until, 126 if weapon == 4675 else 128)

    def prepare_ancient_area(self, child):
        self.enterContext(patch.object(current_world(), "multiway_areas", init_multiway_areas()))
        player, target = self.prepare_hold(child)
        player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
        player.cur_x, player.cur_z = 3101, 3143
        self.server.npc_world.teleport_in_view(target, 3101, 3144)
        self.server.combat_system.npc_combat[3106].hitpoints = 40
        return player, target, self.server.npc_world

    def test_ice_barrage_pays_once_then_resolves_each_victim_on_the_same_tick(self):
        player, target, world = self.prepare_ancient_area(87)
        player.worn[3] = (28262, 1)
        for npc_id in (3106, 3106, 3106, 8062, 3106):
            world.spawn(npc_id, 3102, 3144, 0)
        damage, zero, splash, resistant, replaced = (world.get(i) for i in range(1, 6))
        defs = self.server.combat_system.npc_combat
        defs[8062].hitpoints = 30
        inv = _get_inv(player)
        inv[:3] = [(560, 8), (565, 4), (555, 12)]
        hp_xp = player.stats[STAT_HITPOINTS][1]
        manager = self.server.spell_attack_manager
        with (patch.object(manager, "roll_splash", side_effect=lambda _, npc, *_args: npc is splash),
              patch.object(manager, "roll_max_hit", side_effect=[11, 9, 0, 8, 5])):
            self.cast_hold(player, target, 87)
        self.assertEqual(inv[:3], [(560, 4), (565, 2), (555, 6)])
        self.assertEqual(player.action_delay, 105)
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + 5200 + 33 * 200)
        self.assertEqual(player.stats[STAT_HITPOINTS][1], hp_xp + 33 * 133)
        self.assertEqual([h.delay for h in player.combat.pending_hits], [2] * 6)
        player.worn[3] = None
        defs[8062].freeze_resistance = 100
        replaced.spawn_generation += 1
        apply_pending_hits(self.server, defs, {}, player, player.combat, 101)
        victims = (target, damage, zero, splash, resistant, replaced)
        self.assertEqual([n.hp for n in victims], [79, 40, 40, 40, 30, 40])
        self.assertFalse(any(n.frozen_until for n in victims))
        apply_pending_hits(self.server, defs, {}, player, player.combat, 102)
        self.assertEqual([n.hp for n in victims], [68, 31, 40, 40, 22, 40])
        self.assertEqual([n.frozen_until for n in victims], [137, 137, 137, 0, 0, 0])
        self.assertEqual(player.combat.pending_hits, [])

    def test_ice_burst_spreads_only_to_visible_attackable_multiway_npcs(self):
        player, target, world = self.prepare_ancient_area(86)
        world.collision = CollisionFlagMap()
        world.collision.set(3100, 3144, 0, WALL_EAST_PROJ_BLOCKER)
        world.spawn(3106, 3100, 3144, 0)
        world.spawn(3106, 3101, 3143, 0)
        world.spawn(0, 3102, 3144, 0)
        world.spawn(3106, 3103, 3144, 0)
        world.spawn(3106, 3102, 3144, 0)
        self.cast_hold(player, target, 86)
        self.assertEqual([h.target_index for h in player.combat.pending_hits], [target.index, 5])
        self.land_hold(player)
        self.assertEqual((world.get(5).hp, world.get(5).frozen_until), (18, 118))
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + 4000 + 44 * 200)

    def test_ice_burst_caps_the_cast_at_nine_including_the_primary(self):
        player, target, world = self.prepare_ancient_area(86)
        world._next_index = target.index + 1
        for _ in range(10):
            world.spawn(3106, 3102, 3144, 0)
        self.cast_hold(player, target, 86)
        self.land_hold(player)
        self.assertEqual([npc.frozen_until for npc in world.npcs.values()], [118] * 9 + [0, 0])

    def test_smoke_rolls_on_accurate_zero_and_uses_the_cast_time_sceptre(self):
        spells = ((92, 10, 3000), (94, 10, 3600), (93, 20, 4200), (95, 20, 4800))
        combat = self.server.combat_system
        for (child, base, xp), sceptre in product(spells, (False, True)):
            with self.subTest(child=child, sceptre=sceptre):
                player, npc = self.prepare_hold(child)
                player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
                player.worn[3] = (28264, 1) if sceptre else None
                with (patch.object(self.server.spell_attack_manager, "roll_max_hit", return_value=0),
                      patch("content.skills.magic.ancient_spells.randrange", return_value=0) as roll):
                    self.cast_hold(player, npc, child)
                    player.worn[3] = None if sceptre else (28264, 1)
                    roll.assert_not_called()
                    self.land_hold(player)
                    roll.assert_called_once_with(8)
                self.assertEqual(npc.hp, 79)
                self.assertEqual(_get_inv(player)[:4], [None] * 4)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + xp)
                status = combat.npc_toxins._active[npc.index]
                self.assertIs(status.npc, npc)
                self.assertEqual((status.severity, status.next_tick), (base + int(sceptre), 132))

    def test_smoke_barrage_rolls_per_living_victim_and_pays_once(self):
        player, primary, world = self.prepare_ancient_area(95)
        player.worn[3] = (27624, 1)
        for npc_id in (3106, 3106, 3106, 8062, 3106):
            world.spawn(npc_id, 3102, 3144, 0)
        missed, splash, zero, immune, stale = (world.get(i) for i in range(1, 6))
        combat = self.server.combat_system
        combat.npc_combat[8062].hitpoints = 30
        inv = _get_inv(player)
        inv[:4] = [(560, 8), (565, 4), (556, 8), (554, 8)]
        hp_xp = player.stats[STAT_HITPOINTS][1]
        manager = self.server.spell_attack_manager
        with (patch.object(manager, "roll_splash", side_effect=lambda _, npc, *_args: npc is splash),
              patch.object(manager, "roll_max_hit", side_effect=[9, 6, 0, 4, 1])):
            self.cast_hold(player, primary, 95)
        self.assertEqual(inv[:4], [(560, 4), (565, 2), (556, 4), (554, 4)])
        self.assertEqual(player.action_delay, 105)
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + 4800 + 20 * 200)
        self.assertEqual(player.stats[STAT_HITPOINTS][1], hp_xp + 20 * 133)
        player.worn[3] = None
        stale.spawn_generation += 1
        with patch("content.skills.magic.ancient_spells.randrange", side_effect=[0, 1, 0, 0]) as roll:
            apply_pending_hits(self.server, combat.npc_combat, {}, player, player.combat, 101)
            roll.assert_not_called()
            apply_pending_hits(self.server, combat.npc_combat, {}, player, player.combat, 102)
            self.assertEqual(roll.call_args_list, [call(8)] * 4)
        victims = (primary, missed, splash, zero, immune, stale)
        self.assertEqual([n.hp for n in victims], [70, 34, 40, 40, 26, 40])
        self.assertEqual(set(combat.npc_toxins._active), {primary.index, zero.index})
        combat.npc_toxins.process(self.server, combat.npc_combat, {}, [player], 132)
        self.assertEqual([n.hp for n in victims], [65, 34, 40, 35, 26, 40])
        self.assertEqual(player.combat.pending_hits, [])

    def test_smoke_poison_continues_after_logout_and_expires(self):
        player, npc = self.prepare_hold(92)
        combat = self.server.combat_system
        self.cast_hold(player, npc, 92)
        with patch("content.skills.magic.ancient_spells.randrange", return_value=0):
            self.land_hold(player)
        self.assertEqual(npc.hp, 66)
        logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
        logout.queue_logout(player)
        logout.process()
        self.assertFalse(self.server._players)
        hits = []
        for tick in range(103, 433):
            before = npc.hp
            combat.npc_toxins.process(self.server, combat.npc_combat, {}, [], tick)
            if npc.hp != before:
                hits.append((tick, npc.hitsplats[-1]))
        damage = [2] * 5 + [1] * 5
        self.assertEqual(hits, [(132 + i * 30, (NPC_GREEN_HITMARK, d, 0)) for i, d in enumerate(damage)])
        self.assertEqual(npc.hp, 51)
        self.assertFalse(combat.npc_toxins._active)

    def test_smoke_preserves_venom_and_stronger_poison_and_upgrades_without_restarting(self):
        player, primary, world = self.prepare_ancient_area(94)
        for _ in range(2):
            world.spawn(3106, 3102, 3144, 0)
        stronger, venomed = world.get(1), world.get(2)
        combat = self.server.combat_system
        toxins = combat.npc_toxins
        toxins.apply(primary, player, 80, 5)
        toxins.apply(stronger, player, 80, 20)
        toxins.apply(venomed, player, 80, 6, venom=True)
        self.cast_hold(player, primary, 94)
        with patch("content.skills.magic.ancient_spells.randrange", return_value=0):
            self.land_hold(player)
        toxins.process(self.server, combat.npc_combat, {}, [player], 110)
        self.assertEqual([n.hitsplats[-1][1] for n in (primary, stronger, venomed)], [2, 4, 6])

    def test_shadow_drains_current_attack_only_at_or_above_base(self):
        for child, base, current, weapon, damage, expected in (
            (96, 100, 100, None, 0, 90),
            (96, 100, 100, 27624, 1, 89),
            (96, 100, 95, None, 1, 95),
            (96, 100, 110, None, 1, 100),
            (98, 99, 99, 28266, 1, 89),
            (98, 100, 100, None, 1, 90),
            (97, 100, 100, None, 1, 85),
            (97, 99, 99, 27624, 0, 83),
            (99, 100, 100, 4675, 1, 85),
            (99, 6, 6, 27624, 1, 6),
        ):
            with self.subTest(child=child, current=current, weapon=weapon):
                player, npc = self.prepare_hold(child)
                player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
                player.worn[3] = (weapon, 1) if weapon else None
                defs = self.server.combat_system.npc_combat[npc.type_id]
                defs.attack = base
                with patch.object(self.server.spell_attack_manager, "roll_max_hit", return_value=damage):
                    self.cast_hold(player, npc, child)
                player.worn[3] = None if weapon else (27624, 1)
                if current != base:
                    npc.levels = {"attack": current}
                self.land_hold(player)
                self.assertEqual(npc.hp, 79 - damage)
                self.assertEqual(npc_effective_level(npc, defs, "attack"), expected)
                self.assertEqual(defs.attack, base)

    def test_shadow_barrage_pays_once_and_checks_each_victim_at_impact(self):
        player, primary, world = self.prepare_ancient_area(99)
        player.worn[3] = (27624, 1)
        for _ in range(4):
            world.spawn(3106, 3102, 3144, 0)
        zero, splash, drained, stale = (world.get(i) for i in range(1, 5))
        defs = self.server.combat_system.npc_combat
        defs[2005].attack = 100
        defs[3106].attack = 80
        inv = _get_inv(player)
        inv[:4] = [(560, 8), (565, 4), (566, 6), (556, 8)]
        hp_xp = player.stats[STAT_HITPOINTS][1]
        manager = self.server.spell_attack_manager
        with (patch.object(manager, "roll_splash", side_effect=lambda _, npc, *_args: npc is splash),
              patch.object(manager, "roll_max_hit", side_effect=[9, 0, 4, 1])):
            self.cast_hold(player, primary, 99)
        self.assertEqual(inv[:4], [(560, 4), (565, 2), (566, 3), (556, 4)])
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + 4800 + 14 * 200)
        self.assertEqual(player.stats[STAT_HITPOINTS][1], hp_xp + 14 * 133)
        self.assertEqual([h.delay for h in player.combat.pending_hits], [2] * 5)
        player.worn[3] = None
        victims = (primary, zero, splash, drained, stale)
        apply_pending_hits(self.server, defs, {}, player, player.combat, 101)
        self.assertFalse(any(n.levels for n in victims))
        drained.levels = {"attack": 79}
        stale.spawn_generation += 1
        apply_pending_hits(self.server, defs, {}, player, player.combat, 102)
        self.assertEqual([n.hp for n in victims], [70, 40, 40, 36, 40])
        self.assertEqual([npc_effective_level(n, defs[n.type_id], "attack") for n in victims],
                         [84, 67, 80, 79, 80])
        self.assertEqual(player.combat.pending_hits, [])

    def test_repeated_shadow_autocast_reduces_ordinary_and_scripted_melee_rolls(self):
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        player, npc = self.prepare_hold(96)
        defs = self.server.combat_system.npc_combat[npc.type_id]
        defs.attack = 100
        player.worn[3] = (27624, 1)
        player.varps.set_varbit(275, 1)
        player.varps.set_varbit(276, 32)
        inv = _get_inv(player)
        inv[:4] = [(560, 4), (562, 4), (566, 2), (556, 2)]
        for tick in (100, 105):
            self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, tick))
            self.land_hold(player, tick)
            self.assertEqual(npc.levels["attack"], 89)
        self.assertEqual(inv[:4], [None] * 4)
        effect = EffectInterpreter(self.equipment, player, player.combat, npc, defs, None,
                                   SimpleNamespace(last_ability_name="melee"), 108)
        with (patch.object(current_world().encounters, "lookup", return_value=None),
              patch("api.combat.combat_scripts.combat_nvp.hit_chance", return_value=0) as ordinary,
              patch("api.bosses.runtime.effect_interpreter.hit_chance", return_value=0) as scripted):
            _npc_swing(self.equipment, player, player.combat, npc, defs, 108)
            effect.run(Hit(NpcRoll(), "melee"))
        self.assertEqual(ordinary.call_args.args[0], (89 + 9) * 64)
        self.assertEqual(scripted.call_args, ordinary.call_args)

    def test_shadow_recovers_on_the_npc_clock_after_logout_and_resets_on_respawn(self):
        player, npc = self.prepare_hold(96)
        world = self.server.npc_world
        defs = self.server.combat_system.npc_combat[npc.type_id]
        defs.attack = 100
        self.cast_hold(player, npc, 96)
        self.land_hold(player)
        logout = PlayerLogoutProcess(self.server._players, Mock(), None, self.bus)
        logout.queue_logout(player)
        logout.process()
        self.assertFalse(self.server._players)
        npc.levels["strength"] = defs.strength + 1
        npc.regen_clock = 1
        world.process_tick()
        self.assertEqual(npc.levels["attack"], 90)
        world.process_tick()
        self.assertEqual(npc.levels, {"attack": 91})
        for _ in range(100):
            world.process_tick()
        self.assertEqual(npc.levels["attack"], 91)
        world.process_tick()
        self.assertEqual(npc.levels["attack"], 92)
        world.despawn(npc, 1)
        world.process_world_main(world.tick + 1)
        world.process_tick()
        self.assertIs(world.get(npc.index), npc)
        self.assertIsNone(npc.levels)
        self.assertEqual(npc_effective_level(npc, defs, "attack"), 100)

    def test_blood_heals_on_impact_with_the_weapon_used_to_cast(self):
        for child, sceptre in product((88, 90, 89, 91), (False, True)):
            with self.subTest(child=child, sceptre=sceptre):
                player, npc = self.prepare_hold(child)
                player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
                player.hp = 5
                player.worn[3] = (27624, 1) if sceptre else None
                with patch.object(self.server.spell_attack_manager, "roll_max_hit", return_value=11):
                    self.cast_hold(player, npc, child)
                player.worn[3] = None if sceptre else (27624, 1)
                self.assertEqual((player.hp, npc.hp), (5, 79))
                self.land_hold(player)
                self.assertEqual((player.hp, npc.hp), (8 if sceptre else 7, 68))

    def test_blood_autocast_uses_the_roll_even_on_a_kill_and_caps_healing(self):
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        for child, slot, weapon, hp, target_hp, expected in (
            (88, 33, 27624, 5, 11, 8),
            (90, 37, 28260, 5, 1, 8),
            (89, 41, 4675, 5, 79, 7),
            (91, 45, 28473, 9, 79, 10),
            (91, 45, 27624, 10, 79, 10),
        ):
            with self.subTest(child=child, weapon=weapon):
                player, npc = self.prepare_hold(child)
                player.stats[STAT_MAGIC] = [99, xp_for_level(99) * 100]
                player.hp, npc.hp = hp, target_hp
                hp_xp = player.stats[STAT_HITPOINTS][1]
                player.worn[3] = (weapon, 1)
                player.varps.set_varbit(275, 1)
                player.varps.set_varbit(276, slot)
                with patch.object(self.server.spell_attack_manager, "roll_max_hit", return_value=11):
                    self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, 100))
                player.worn[3] = None
                player.packet_writer.reset_mock()
                self.land_hold(player)
                self.assertEqual((player.hp, npc.hp, npc.dead), (expected, max(0, target_hp - 11), target_hp <= 11))
                self.assertEqual(player.stats[STAT_HITPOINTS][1], hp_xp + min(11, target_hp) * 133)
                if hp == expected:
                    player.packet_writer.send_raw.assert_not_called()

    def test_blood_cannot_heal_from_an_invulnerable_target(self):
        player, npc = self.prepare_hold(88)
        player.hp = 5
        self.cast_hold(player, npc, 88)
        with patch.object(current_world().encounters, "current",
                   return_value=SimpleNamespace(invulnerable=True)):
            self.land_hold(player)
        self.assertEqual((npc.hp, player.hp), (79, 5))

    def test_blood_barrage_pays_once_and_rounds_each_heal_separately(self):
        player, primary, world = self.prepare_ancient_area(91)
        player.hp = 5
        player.worn[3] = (27624, 1)
        for _ in range(5):
            world.spawn(3106, 3102, 3144, 0)
        second, small, zero, splash, stale = (world.get(i) for i in range(1, 6))
        inv = _get_inv(player)
        inv[:3] = [(560, 8), (565, 8), (566, 2)]
        hp_xp = player.stats[STAT_HITPOINTS][1]
        manager = self.server.spell_attack_manager
        with (patch.object(manager, "roll_splash", side_effect=lambda _, npc, *_args: npc is splash),
              patch.object(manager, "roll_max_hit", side_effect=[11, 7, 3, 0, 11])):
            self.cast_hold(player, primary, 91)
        self.assertEqual(inv[:3], [(560, 4), (565, 4), (566, 1)])
        self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(99) * 100 + 5100 + 32 * 200)
        self.assertEqual(player.stats[STAT_HITPOINTS][1], hp_xp + 32 * 133)
        self.assertEqual([h.delay for h in player.combat.pending_hits], [2] * 6)
        player.worn[3] = None
        player.packet_writer.reset_mock()
        stale.spawn_generation += 1
        apply_pending_hits(self.server, manager.npc_combat, {}, player, player.combat, 101)
        self.assertEqual(player.hp, 5)
        player.packet_writer.send_raw.assert_not_called()
        apply_pending_hits(self.server, manager.npc_combat, {}, player, player.combat, 102)
        self.assertEqual([n.hp for n in (primary, second, small, zero, splash, stale)], [68, 33, 37, 40, 40, 40])
        self.assertEqual(player.hp, 9)
        self.assertEqual(player.combat.pending_hits, [])
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_HITPOINTS, hp, player.stats[STAT_HITPOINTS][1] // 100)
            for hp in (8, 9)
        ])

    def test_blood_and_shadow_rush_effects_remain_separate_from_ice_and_smoke(self):
        for child, damage in ((88, 15), (96, 14)):
            with self.subTest(child=child):
                player, npc = self.prepare_hold(child)
                self.server.combat_system.npc_combat[npc.type_id].attack = 80
                player.hp = 5
                self.cast_hold(player, npc, child)
                self.land_hold(player)
                self.assertEqual((npc.hp, npc.frozen_until), (79 - damage, 0))
                self.assertFalse(self.server.combat_system.npc_toxins._active)
                self.assertEqual(player.hp, 8 if child == 88 else 5)
                self.assertEqual(npc.levels["attack"] if npc.levels else 80, 72 if child == 96 else 80)

    def charge_player(self):
        player = self.cure_player(severity=0)
        player.varps.set_varbit(VARBIT_SPELLBOOK, 0)
        player.stats[STAT_MAGIC] = [80, xp_for_level(80) * 100]
        _get_inv(player)[:4] = [(565, 30), (556, 30), (554, 30), None]
        return player

    def test_lunar_production_rechecks_target_before_spending_runes(self):
        for sym, raw, product, ticks, runes, changes in (
            ("65_bake_pie", 2321, 2325, 3, [(9075, 1), (555, 4), (554, 5)], ("none", "removed", "drained")),
            ("80_string_jewelry", 1673, 1692, 4, [(9075, 2), (555, 5), (557, 10)], ("none", "removed")),
        ):
            spell = self.spells.get_obj_spell(self.defs.objs_by_sym[sym].id)
            for change in changes:
                with self.subTest(spell=sym, change=change):
                    player = self.cure_player(severity=0)
                    player.stats[STAT_MAGIC] = [80, xp_for_level(80) * 100]
                    player.stats[STAT_COOKING] = [10, xp_for_level(10) * 100]
                    inv = _get_inv(player)
                    inv[:4] = [*runes, (raw, 1)]
                    xp = player.stats[STAT_MAGIC][1]
                    self.cast(player, spell.component & 0xffff)
                    for _ in range(ticks - 1):
                        self.tick(player)
                    self.assertIsNotNone(player.magic_task)
                    self.assertEqual(inv[:4], [*runes, (raw, 1)])
                    if change == "removed":
                        inv[3] = None
                    elif change == "drained":
                        player.stats[STAT_COOKING][0] = 9
                    before = inv[:]
                    self.tick(player)
                    if change == "none":
                        self.assertEqual(inv[:4], [None, None, None, (product, 1)])
                        self.assertGreater(player.stats[STAT_MAGIC][1], xp)
                        self.tick(player)
                    else:
                        self.assertEqual(inv[:], before)
                        self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                    self.assertIsNone(player.magic_task)

    def test_enchant_bolts_recounts_partial_sets_before_spending_runes(self):
        from content.skills.magic.standard_defs import BOLT_ENCHANTS
        from engine.game.inv import inv_count

        player = self.charge_player()
        player.ui = InterfaceState(self.bus)
        player.varps.store.defs[10670] = self.dumps.varbit_defs[10670]
        inv = _get_inv(player)
        objects = self.defs.objs_by_sym
        bolt = objects[BOLT_ENCHANTS[0].bolt_sym].id
        product = objects[BOLT_ENCHANTS[0].product_sym].id
        inv[:4] = [(bolt, 21), (564, 3), (556, 6), None]
        spell = self.spells.get_obj_spell(objects["50_slayer_dart"].id)
        self.cast(player, spell.component & 0xffff)
        self.assertEqual(player.pending_skill_menu.max_quantity, 3)
        inv[0] = (bolt, 11)
        uid = 270 << 16 | components.skillmulti_a.child
        self.send_input(player, *client_encoders.resume_pause_button(uid, 28))
        self.assertEqual(player.magic_task.count, 2)
        for _ in range(6):
            self.tick(player)
        self.assertIsNone(player.magic_task)
        self.assertEqual(inv_count(inv, product), 11)
        self.assertEqual(inv_count(inv, 564), 1)
        self.assertEqual(inv_count(inv, 556), 2)

    def test_charge_orb_cannot_start_after_losing_the_last_orb(self):
        player = self.charge_player()
        player.ui = InterfaceState(self.bus)
        player.varps.store.defs[10670] = self.dumps.varbit_defs[10670]
        player.cur_x = player.prev_x = player.cur_z = player.prev_z = 3200
        inv = _get_inv(player)
        inv[:4] = [(567, 1), (567, 1), (564, 6), (555, 60)]
        spell = self.spells.get_obj_spell(self.defs.objs_by_sym["56_charge_water_orb"].id)
        loc = sym_resolve.resolve_sym("loc", "obelisk_water")
        self.send_input(player, *client_encoders.oploct(spell.component, -1, -1, loc, 3201, 3200))
        process_interaction(player, None, self.bus, self.server.tick)
        self.assertEqual(player.pending_skill_menu.max_quantity, 2)
        inv[:2] = [None, None]
        uid = 270 << 16 | components.skillmulti_a.child
        self.send_input(player, *client_encoders.resume_pause_button(uid, 28))
        self.assertIsNone(player.pending_skill_menu)
        self.assertIsNone(getattr(player, "magic_task", None))
        self.assertEqual(inv[2:4], [(564, 6), (555, 60)])

    def test_bolt_menu_enchants_one_selected_batch_after_three_ticks(self):
        from content.skills.magic.standard_defs import BOLT_ENCHANTS
        from engine.game.inv import inv_count

        player = self.charge_player()
        player.ui = InterfaceState(self.bus)
        player.varps.store.defs[10670] = self.dumps.varbit_defs[10670]
        inv = _get_inv(player)
        objects = self.defs.objs_by_sym
        bolt = objects[BOLT_ENCHANTS[0].bolt_sym].id
        product = objects[BOLT_ENCHANTS[0].product_sym].id
        inv[:4] = [(bolt, 20), (564, 2), (556, 4), None]
        spell = self.spells.get_obj_spell(objects["50_slayer_dart"].id)
        self.cast(player, spell.component & 0xffff)
        uid = 270 << 16 | components.skillmulti_a.child
        self.send_input(player, *client_encoders.resume_pause_button(uid, 1))
        self.tick(player)
        self.tick(player)
        self.assertEqual(inv_count(inv, bolt), 20)
        self.tick(player)
        self.assertEqual(inv_count(inv, product), 10)
        self.assertEqual(inv_count(inv, bolt), 10)
        self.assertEqual(inv_count(inv, 564), 1)
        self.assertEqual(inv_count(inv, 556), 2)
        self.assertIsNone(player.magic_task)

    def cast_at_npc(self, player, child, npc_id=3106):
        npc = Npc(7, npc_id, self.defs.npcs[npc_id], player.cur_x + 1, player.cur_z, 0, hp=100, max_hp=100)
        combat = player.combat
        combat.cast_spell = child
        before = len(combat.pending_hits)
        with patch("api.combat.attack_manager.random.randint", side_effect=lambda low, high: high):
            self.assertFalse(magic_attack(self.server, self.equipment, player, combat, npc, self.server.tick))
        self.assertIsNone(combat.cast_spell)
        self.assertEqual(len(combat.pending_hits), before + 1)
        self.assertEqual(player.action_delay, self.server.tick + 5)
        return combat.pending_hits[-1].damage

    def test_charge_depends_on_cast_and_matching_cape_never_icon_preference(self):
        for child, staff, cape, air, fire in (
            (54, 2415, 2412, 4, 2), (55, 2416, 2413, 4, 1), (56, 2417, 2414, 1, 4),
        ):
            for hidden in (1, 0):
                with self.subTest(child=child, hidden=hidden):
                    player = self.charge_player()
                    player.varps.set_varbit(12356, hidden)
                    player.worn[3] = (staff, 1)
                    player.worn[1] = (cape, 1)
                    self.assertEqual(self.cast_at_npc(player, child), 20)
                    self.assertEqual(_get_inv(player)[:3], [(565, 28), (556, 30 - air), (554, 30 - fire)])
                    self.server.tick += 5
                    self.cast(player, 71)
                    self.server.tick += 2
                    self.assertEqual(self.cast_at_npc(player, child), 30)
                    self.server.tick += 5
                    player.worn[1] = (2413 if cape == 2412 else 2412, 1)
                    self.assertEqual(self.cast_at_npc(player, child), 20)
                    self.server.tick += 5
                    player.worn[1] = None
                    self.assertEqual(self.cast_at_npc(player, child), 20)
                    self.assertEqual(player.varps.get_varbit(12356), hidden)

    def test_charge_pays_once_and_refreshes_only_on_tick_100(self):
        player = self.charge_player()
        inv = _get_inv(player)
        self.assertEqual(self.spells.get_obj_spell(3323).component, 218 << 16 | 71)
        self.cast(player, 71)
        self.cast(player, 71)
        self.assertEqual(player.action_delay, 102)
        self.assertEqual(player.player_info_state.pending_seq, (811, 0))
        self.assertEqual(player.combat.charge_until, 700)
        self.assertEqual(player.varps.get_varp(272), 300)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(effect_codecs.player_spot(1, 111, 100, 0, 0)), 1)
        self.assertEqual(packets[-3:], [encode_varp(272, 300, "")[:2], encode_varp(3079, 100, "")[:2],
                                       script_codecs.run_client_script(5931, 3080, 100)])
        self.server.tick = 199
        action = player.interaction = object()
        self.cast(player, 71)
        self.assertIs(player.interaction, action)
        self.assertEqual(inv[:3], [(565, 27), (556, 27), (554, 27)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(80) + 180) * 100)
        self.server.tick = 200
        self.cast(player, 71)
        self.assertEqual(inv[:3], [(565, 24), (556, 24), (554, 24)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(80) + 360) * 100)
        self.assertEqual(player.combat.charge_until, 800)
        self.server.tick = 700
        self.tick(player)
        self.assertEqual(player.varps.get_varp(272), 50)

    def test_charge_failed_refresh_keeps_original_countdown_then_expires_before_combat(self):
        player = self.charge_player()
        self.cast(player, 71)
        for elapsed in range(600):
            if elapsed == 100:
                inv = _get_inv(player)
                inv[2] = (554, 2)
                self.cast(player, 71)
                self.assertEqual(inv[:3], [(565, 27), (556, 27), (554, 2)])
            self.tick(player)
            self.assertEqual(player.combat.charge_until, 700)
            self.assertEqual(player.varps.get_varp(272), 300 - elapsed // 2)
        self.tick(player)
        self.assertEqual(player.combat.charge_until, 0)
        self.assertEqual(player.varps.get_varp(272), 0)
        self.assertEqual(player.packet_writer.send_raw.call_args.args, script_codecs.run_client_script(5931, 3080, 0))
        player.worn[3], player.worn[1] = (2415, 1), (2412, 1)
        self.assertEqual(self.cast_at_npc(player, 54), 20)

    def test_charge_refusals(self):
        self.check_buff_refusals(71, self.charge_player, 80)

    def test_charge_does_not_survive_logout_or_change_the_icon_setting(self):
        player = self.charge_player()
        player.varps.set_varbit(12356, 1)
        self.cast(player, 71)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.charge_player()
        AccountLoader(repo).apply_varps(restored, repo.load(player.username))
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varp(272), 0)
        self.assertEqual(restored.combat.charge_until, 0)
        self.assertEqual(restored.varps.get_varbit(12356), 1)
        self.cast(restored, 71)
        self.assertEqual(restored.varps.get_varp(272), 300)

    def test_charge_leaves_other_spell_damage_and_projectiles_unchanged(self):
        player = self.charge_player()
        self.cast(player, 71)
        self.server.tick += 2
        player.worn[1] = (2412, 1)
        _get_inv(player)[3:6] = [(558, 1), (560, 2), (562, 4)]
        with patch("api.combat.attack_manager._broadcast_proj_anim") as projectile:
            self.assertEqual(self.cast_at_npc(player, 11), 8)
            self.assertEqual(projectile.call_args.args[1].spotanim, 91)
            self.server.tick += 5
            player.varps.set_varbit(VARBIT_SPELLBOOK, 1)
            self.assertEqual(self.cast_at_npc(player, 90), 21)
            projectile.assert_called_once()
        self.assertEqual([hit.delay for hit in player.combat.pending_hits], [2, 2])

    def test_splash_keeps_charge_and_uses_the_failure_graphic(self):
        player = self.charge_player()
        self.cast(player, 71)
        player.worn[3], player.worn[1] = (2415, 1), (2412, 1)
        self.server.tick += 2
        with patch.object(self.server.spell_attack_manager, "roll_splash", return_value=True):
            self.assertEqual(self.cast_at_npc(player, 54), 0)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertIn(effect_codecs.npc_spot(7, 85, 124, 56, 0), packets)
        self.assertEqual(player.combat.charge_until, 700)

    def test_crumble_undead_still_kills_the_spawn_while_charged(self):
        player = self.charge_player()
        self.cast(player, 71)
        self.server.tick += 2
        _get_inv(player)[3:5] = [(562, 1), (557, 2)]
        self.assertEqual(self.cast_at_npc(player, 33, npc_id=8062), 100)

    def test_god_spell_checks_staff_and_queue_timing_for_autocast(self):
        player = self.charge_player()
        self.cast(player, 71)
        self.server.tick += 2
        player.worn[1] = (21793, 1)
        player.worn[3] = (2415, 1)
        inv = _get_inv(player)
        before = list(inv)
        npc = Npc(7, 3106, self.defs.npcs[3106], player.cur_x + 1, player.cur_z, 0, hp=100, max_hp=100)
        player.combat.cast_spell = 55
        self.assertFalse(magic_attack(self.server, self.equipment, player, player.combat, npc, self.server.tick))
        self.assertEqual(list(inv), before)
        self.assertFalse(player.combat.pending_hits)
        self.server.tick += 5
        self.server.autocast_weapons = init_autocast_weapons(self.spells, self.equipment, self.defs)
        player.worn[3] = (8841, 1)
        player.varps.set_varbit(275, 1)
        player.varps.set_varbit(276, 19)
        with (patch("api.combat.attack_manager.random.randint", side_effect=lambda low, high: high),
              patch("api.combat.attack_manager._broadcast_proj_anim") as projectile):
            self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, npc, self.server.tick))
            projectile.assert_not_called()
        hit, = player.combat.pending_hits
        self.assertEqual((hit.damage, hit.delay), (30, 2))
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertIn(effect_codecs.npc_spot(7, 77, 0, 56, 0), packets)

    def arceuus_buff_player(self, index=1):
        player = self.cure_player(index, severity=0)
        player.ui = InterfaceState()
        player.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        player.varps.flush_changed()
        player.stats[STAT_MAGIC] = [85, xp_for_level(85) * 100]
        _get_inv(player)[:4] = [(560, 2), (565, 2), (566, 6), None]
        return player

    def finish_kill(self, killer, *, dx=1, dz=1, plane=0):
        npc = SimpleNamespace(index=1, type_id=42, cur_x=killer.cur_x + dx, cur_z=killer.cur_z + dz,
                              level=plane, size=3, killer_ref=lambda: killer, drops_loot=False)
        self.server.npc_world.npcs[npc.index] = npc
        process_deaths(self.server, {42: SimpleNamespace(respawn_ticks=5)}, self.server._players.values(), [npc])
        self.assertIsNone(npc.killer_ref)

    def test_death_charge_only_rewards_the_credited_session_and_keeps_cooldown(self):
        player, other = self.arceuus_buff_player(), self.arceuus_buff_player(2)
        player.varps.set_varp(300, 800)
        self.cast(player, 188)
        self.finish_kill(other)
        self.assertEqual(player.varps.get_varp(300), 800)
        self.assertEqual(other.varps.get_varp(300), 0)
        self.server.tick = 199
        self.finish_kill(player)
        self.finish_kill(player)
        self.cast(player, 188)
        self.assertEqual(player.varps.get_varp(300), 950)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        self.assertEqual(player.varps.get_varbit(12138), 1)
        self.server.tick = 200
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12138), 0)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertIn(social_codecs.game_message("Death Charge is still on cooldown."), packets)
        self.assertEqual(packets.count(script_codecs.run_client_script(5931, 3124, 0)), 1)
        self.assertEqual(packets.count(effect_codecs.player_spot(1, 1855, 0, 0, 0)), 1)
        self.assertNotIn(effect_codecs.synth_sound(5056), packets)
        self.assertNotIn(social_codecs.game_message("<col=a53fff>Your Death Charge has faded away.</col>"), packets)

    def test_upgraded_death_charge_checks_pvp_plane_and_origin_then_ends_on_second_kill(self):
        player = self.arceuus_buff_player()
        player.varps.set_varbit(16269, 1)
        player.varps.set_varp(300, 800)
        self.cast(player, 188)
        player.last_combat_pvp = 90
        self.finish_kill(player)
        self.server.tick = 101
        self.finish_kill(player, plane=1)
        self.finish_kill(player, dx=17)
        self.finish_kill(player, dz=-17)
        self.assertEqual(player.varps.get_varp(300), 800)
        self.finish_kill(player, dx=16, dz=-16)
        self.assertEqual(player.varps.get_varp(300), 950)
        self.assertEqual(player.varps.get_varbit(12411), 1)
        end = effect_codecs.player_spot(1, 3289, 0, 0, 0)
        self.assertNotIn(end, [call.args for call in player.packet_writer.send_raw.call_args_list])
        self.finish_kill(player)
        self.assertEqual(player.varps.get_varp(300), 1000)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        self.assertEqual(player.varps.get_varbit(12138), 1)
        self.server.tick = 200
        self.tick(player)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(end), 1)
        self.assertNotIn(effect_codecs.synth_sound(5056), packets)

    def test_kill_after_boundary_recast_spends_new_charge_even_at_full_energy(self):
        player = self.arceuus_buff_player()
        player.varps.set_varp(300, 1000)
        self.cast(player, 188)
        self.server.tick = 200
        self.cast(player, 188)
        self.finish_kill(player)
        self.tick(player)
        self.assertEqual(player.varps.get_varp(300), 1000)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        self.assertEqual(player.varps.get_varbit(12138), 1)
        player.varps.set_varp(300, 500)
        self.finish_kill(player)
        self.assertEqual(player.varps.get_varp(300), 500)

    def test_expired_charge_cannot_restore_before_player_tick(self):
        player = self.arceuus_buff_player()
        self.cast(player, 188)
        self.server.tick = 200
        self.finish_kill(player)
        self.tick(player)
        self.assertEqual(player.varps.get_varp(300), 0)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        self.assertEqual(player.varps.get_varbit(12138), 0)
        self.assertIn(effect_codecs.synth_sound(5056),
                      [call.args for call in player.packet_writer.send_raw.call_args_list])

    def test_death_charge_cast_and_recast_on_expiry(self):
        player = self.arceuus_buff_player()
        self.assertEqual(self.spells.get_obj_spell(15309).component, 218 << 16 | 188)
        self.cast(player, 188)
        self.cast(player, 188)
        inv = _get_inv(player)
        self.assertEqual(inv[:3], [(560, 1), (565, 1), (566, 5)])
        self.assertEqual(player.action_delay, 103)
        self.assertEqual(player.player_info_state.pending_seq, (8970, 0))
        self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_MAGIC, 85, xp_for_level(85) + 90),
            effect_codecs.player_spot(1, 1854, 0, 0, 0),
            effect_codecs.synth_sound(5034),
            social_codecs.game_message("<col=a53fff>Upon the death of your next foe, "
                                       "some of your special attack energy will be restored.</col>"),
            encode_varp(1042, 1 << 23, "")[:2],
            encode_varp(2972, 1 << 6, "")[:2],
            encode_varp(3079, 100, "")[:2],
            script_codecs.run_client_script(5931, 3124, 100),
            script_codecs.run_client_script(5931, 3123, 100),
        ])
        self.server.tick = 199
        action = player.interaction = object()
        self.cast(player, 188)
        self.assertIs(player.interaction, action)
        self.assertEqual(player.packet_writer.send_raw.call_args.args,
                         social_codecs.game_message("You already have a Death Charge pending on you."))
        self.tick(player)
        self.cast(player, 188)
        self.tick(player)
        self.assertEqual(inv[:3], [None, None, (566, 4)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(85) + 180) * 100)
        self.assertEqual(player.varps.get_varbit(12138), 1)
        self.assertEqual(player.varps.get_varbit(12411), 1)
        self.server.tick = 300
        self.tick(player)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12138), 0)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual(packets.count(effect_codecs.player_spot(1, 1855, 0, 0, 0)), 1)
        self.assertEqual(packets.count(effect_codecs.synth_sound(5056)), 1)
        self.assertEqual(packets.count(social_codecs.game_message(
            "<col=a53fff>Your Death Charge has faded away.</col>")), 1)

    def test_failed_death_charge_recast_does_not_extend_or_spend(self):
        player = self.arceuus_buff_player()
        player.varps.set_varbit(16269, 1)
        self.cast(player, 188)
        self.finish_kill(player)
        self.server.tick = 200
        _get_inv(player)[1] = None
        self.cast(player, 188)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12138), 0)
        self.assertEqual(player.varps.get_varbit(12411), 0)
        self.assertEqual(_get_inv(player)[:3], [(560, 1), None, (566, 5)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(85) + 90) * 100)
        spots = [call.args for call in player.packet_writer.send_raw.call_args_list]
        for graphic in (3288, 3289):
            self.assertEqual(spots.count(effect_codecs.player_spot(1, graphic, 0, 0, 0)), 1)

    def test_death_charge_rite_consumes_only_clicked_scroll_and_persists_without_timers(self):
        self.assertEqual(self.early_scroll_id, 30806)
        self.assertEqual(sym_resolve.resolve_sym("obj", "death_charge_scroll"), self.early_scroll_id)
        self.assertTrue(self.bus.contains("held_op1", self.early_scroll_id))
        self.enable_held_input()
        player = self.arceuus_buff_player()
        inv = _get_inv(player)
        inv[4] = inv[5] = (30806, 1)
        read = client_encoders.if_buttonx(149 << 16, 2, 5, 30806)
        self.send_input(player, *client_encoders.if_buttonx(149 << 16, 2, 4, 526))
        delay(player, 1)
        self.send_input(player, *read)
        self.assertEqual(inv[4:6], [(30806, 1), (30806, 1)])
        self.assertEqual(player.varps.get_varbit(16269), 0)
        self.tick(player)
        self.send_input(player, *read)
        self.send_input(player, *read)
        self.send_input(player, *client_encoders.if_buttonx(149 << 16, 2, 4, 30806))
        self.assertEqual(inv[4:6], [(30806, 1), None])
        self.assertEqual(player.varps.get_varbit(16269), 1)
        player.varps.set_varp(1042, 2)
        player.varps.set_varbit(12136, 2)
        self.cast(player, 188)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.arceuus_buff_player()
        AccountLoader(repo).apply_varps(restored, repo.load(player.username))
        self.assertEqual(restored.varps.get_varp(1042), 2 | (1 << 23))
        self.assertEqual(restored.varps.get_varp(2972), 2 | (1 << 6))
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varp(1042), 2)
        self.assertEqual(restored.varps.get_varp(2972), 2)
        self.assertEqual(restored.varps.get_varbit(16269), 1)
        self.finish_kill(restored)
        self.assertEqual(restored.varps.get_varp(300), 0)
        self.cast(restored, 188)
        self.finish_kill(restored)
        self.assertEqual(restored.varps.get_varp(300), 150)
        self.assertEqual(restored.varps.get_varbit(12411), 1)
        self.assertEqual(restored.varps.get_varbit(12138), 1)

    def test_corruption_pays_once_and_starts_the_primed_icon_and_shared_countdown(self):
        for child, obj, primed, xp, spot, sound, buff, remaining in (
            (180, 10511, 1, 75, 1877, 5037, 3118, [(560, 1), (565, 2), (566, 4)]),
            (181, 20762, 2, 95, 1878, 5045, 4156, [(560, 2), (565, 1), (566, 3)]),
        ):
            with self.subTest(child=child):
                player = self.arceuus_buff_player()
                self.assertEqual(self.spells.get_obj_spell(obj).component, 218 << 16 | child)
                self.cast(player, child)
                self.cast(player, child)
                inv = _get_inv(player)
                self.assertEqual(inv[:3], remaining)
                self.assertEqual(player.action_delay, 103)
                self.assertEqual(player.player_info_state.pending_seq, (8977, 0))
                self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
                    encode_inv_full(INV_INVENTORY, inv)[:2],
                    player_codecs.update_stat(STAT_MAGIC, 85, xp_for_level(85) + xp),
                    effect_codecs.player_spot(1, spot, 0, 0, 0),
                    effect_codecs.synth_sound(sound),
                    encode_varp(2972, 16 | primed, "")[:2],
                    encode_varp(3079, 100, "")[:2],
                    script_codecs.run_client_script(5931, buff, 100),
                    script_codecs.run_client_script(5931, 3119, 100),
                ])

    def test_corruption_replaces_either_tier_on_tick_fifty_before_expiry(self):
        for first, second, primed in ((180, 181, 2), (181, 180, 1)):
            with self.subTest(first=first):
                player = self.arceuus_buff_player()
                self.cast(player, first)
                self.server.tick += 49
                player.interaction = action = object()
                self.cast(player, second)
                self.assertIs(player.interaction, action)
                self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                 social_codecs.game_message("You can only cast corruption spells every 30 seconds."))
                self.tick(player)
                self.cast(player, second)
                self.tick(player)
                self.assertEqual(player.varps.get_varp(2972), 16 | primed)
                self.assertEqual(_get_inv(player)[:3], [(560, 1), (565, 1), (566, 1)])
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(85) + 170) * 100)
                self.server.tick += 48
                self.tick(player)
                self.assertEqual(player.varps.get_varbit(12288), 1)
                self.tick(player)
                self.assertEqual(player.varps.flush_changed(), [encode_varp(2972, primed, "")])
                self.tick(player)
                self.assertEqual(player.varps.flush_changed(), [])

    def test_failed_corruption_replacement_keeps_the_first_spell_and_other_players_cooldown(self):
        first, second = self.arceuus_buff_player(), self.arceuus_buff_player(2)
        self.cast(first, 180)
        self.server.tick += 10
        self.cast(second, 181)
        self.server.tick += 40
        _get_inv(first)[2] = (566, 2)
        self.cast(first, 181)
        self.tick(first)
        self.assertEqual(first.varps.get_varp(2972), 1)
        self.assertEqual(_get_inv(first)[:3], [(560, 1), (565, 2), (566, 2)])
        self.assertEqual(first.stats[STAT_MAGIC][1], (xp_for_level(85) + 75) * 100)
        self.assertEqual(second.varps.get_varp(2972), 18)
        self.server.tick += 9
        self.tick(second)
        self.assertEqual(second.varps.get_varp(2972), 2)

    def test_corruption_and_ward_keep_incoming_and_outgoing_effects_separate(self):
        player = self.arceuus_buff_player()
        incoming = (3 << 18) | (1 << 4) | 2
        player.varps.set_varp(2974, incoming)
        self.cast(player, 181)
        self.assertEqual(player.varps.get_varp(2974), incoming)
        self.server.tick += 3
        _get_inv(player)[:3] = [(566, 4), (561, 2), (564, 1)]
        self.cast(player, 179)
        self.assertEqual(player.varps.get_varp(2974), 0)
        self.assertEqual(player.varps.get_varp(2972), (1 << 10) | 18)
        self.server.tick += 47
        self.tick(player)
        self.assertEqual(player.varps.get_varp(2972), (1 << 10) | 2)

    def test_ward_cleanses_incoming_corruption_and_keeps_the_primed_spell(self):
        player = self.ward_player()
        self.assertEqual(self.spells.get_obj_spell(20763).component, 218 << 16 | 179)
        player.varps.set_varbit(12136, 2)
        player.varps.set_varp(2974, (3 << 18) | (1 << 4) | 2)
        player.varps.flush_changed()
        self.cast(player, 179)
        self.cast(player, 179)
        inv = _get_inv(player)
        self.assertEqual(inv[:3], [(566, 4), (561, 2), (564, 1)])
        self.assertEqual(player.action_delay, 103)
        self.assertEqual(player.player_info_state.pending_seq, (8970, 0))
        self.assertEqual(player.varps.get_varp(2974), 0)
        self.assertEqual(player.varps.get_varbit(12136), 2)
        self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_MAGIC, 80, xp_for_level(80) + 83),
            effect_codecs.player_spot(1, 1851, 0, 0, 0),
            effect_codecs.synth_sound(5044),
            social_codecs.game_message("<col=3366ff>Your defence against Arceuus magic has been strengthened.</col>"),
            social_codecs.game_message("Your ward cleanses you of corruption."),
            encode_varp(2974, 0, "")[:2],
            encode_varp(2972, 1026, "")[:2],
            encode_varp(3079, 100, "")[:2],
            script_codecs.run_client_script(5931, 3126, 100),
            script_codecs.run_client_script(5931, 3125, 100),
        ])

    def test_ward_refresh_replaces_expiry_only_after_payment(self):
        for paid in (False, True):
            with self.subTest(paid=paid):
                player = self.ward_player()
                start = self.server.tick
                self.cast(player, 179)
                self.server.tick += 49
                action = player.interaction = object()
                self.cast(player, 179)
                self.assertIs(player.interaction, action)
                self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                 social_codecs.game_message("You can only cast Ward of Arceuus every 30 seconds."))
                self.tick(player)
                if not paid:
                    _get_inv(player)[2] = None
                self.cast(player, 179)
                self.tick(player)
                self.assertEqual(player.varps.get_varbit(12293), int(paid))
                self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(80) + (166 if paid else 83)) * 100)
                self.assertEqual(_get_inv(player)[0], None if paid else (566, 4))
                fade = social_codecs.game_message("<col=3366ff>Your Ward of Arceuus has expired.</col>")
                self.server.tick = start + 80
                self.tick(player)
                if paid:
                    self.assertNotEqual(player.packet_writer.send_raw.call_args.args, fade)
                else:
                    self.assertEqual(player.packet_writer.send_raw.call_args.args, fade)
                self.server.tick = start + 100
                self.tick(player)
                self.assertEqual(player.varps.get_varbit(12293), 0)
                self.server.tick = start + 130
                self.tick(player)
                self.tick(player)
                self.assertEqual(sum(c.args == fade for c in player.packet_writer.send_raw.call_args_list), 1)

    def test_ward_uses_current_magic_after_xp_for_protection_and_display(self):
        for base, current, advance in ((73, 80, 0), (80, 73, 0), (73, 73, 1)):
            with self.subTest(base=base, current=current):
                player = self.ward_player(base)
                player.stats[STAT_MAGIC][0] = current
                if advance:
                    player.stats[STAT_MAGIC][1] = xp_for_level(base + 1) * 100 - 1
                start = self.server.tick
                self.cast(player, 179)
                self.assertIn(script_codecs.run_client_script(5931, 3126, start + current - base),
                              [c.args for c in player.packet_writer.send_raw.call_args_list])
                player.stats[STAT_MAGIC][0] = 1
                self.server.tick = start + current + advance - 1
                self.tick(player)
                player.packet_writer.reset_mock()
                self.tick(player)
                self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
                    script_codecs.run_client_script(5931, 3126, 0),
                    social_codecs.game_message("<col=3366ff>Your Ward of Arceuus has expired.</col>"),
                ])

    def test_ward_drained_at_startup_sends_positive_client_start_times(self):
        self.server.tick = 1
        player = self.ward_player(80)
        player.stats[STAT_MAGIC][0] = 73
        self.cast(player, 179)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list[-3:]], [
            encode_varp(3079, 8, "")[:2],
            script_codecs.run_client_script(5931, 3126, 1),
            script_codecs.run_client_script(5931, 3125, 8),
        ])

    def test_ward_reduces_only_demon_max_hits_at_attack_time(self):
        player = self.ward_player()
        self.cast(player, 179)
        player.varps.store.defs.update({
            4104: (83, 0, 0), 4107: (83, 3, 3), 4113: (83, 9, 9), 4123: (83, 19, 19),
            4125: (83, 21, 21), 4127: (83, 23, 23), 5464: (83, 24, 24), 4128: (83, 25, 25),
            4129: (83, 26, 26), 5465: (83, 27, 27),
        })
        equipment = Mock()
        equipment.stance_type_style.return_value = (None, "accurate")
        npc = Npc(1, 2005, self.defs.npcs[2005], player.cur_x + 1, player.cur_z, player.cur_level)
        stats = SimpleNamespace(attackrate=4, attack_anim=64, attack_sound=None, attack_type="slash",
                                attack=81, strength=181, magic=181, ranged=181, anim_source="npcs.toml",
                                attack_melee=0, attack_magic=0, attack_ranged=0,
                                melee_strength=0, magic_strength=0, ranged_strength=0)
        with (
            patch.object(current_world().encounters, "lookup", return_value=None),
            patch("random.random", return_value=0),
            patch("random.randint", return_value=12) as roll,
        ):
            for style in ("melee", "ranged", "magic"):
                stats.attack_style = style
                for tick, demon, expected in ((100, 1, 18), (179, 1, 18), (180, 1, 19), (110, 0, 19)):
                    with self.subTest(style=style, tick=tick, demon=demon), patch.dict(
                            npc.defn.params, {"param_65432": str(demon)}):
                        effect = EffectInterpreter(equipment, player, player.combat, npc, stats, None,
                                                   SimpleNamespace(last_ability_name=style), tick)
                        effect.run(Hit(NpcRoll(), style))
                        roll.assert_called_with(0, expected)
                        self.assertEqual(player.combat.incoming_hits.pop().damage, 12)
                        _npc_swing(equipment, player, player.combat, npc, stats, tick)
                        roll.assert_called_with(0, expected)
                        self.assertEqual(player.combat.incoming_hits.pop().damage, 12)

    def test_shadow_veil_pays_once_and_refreshes_on_the_cooldown_boundary(self):
        player = self.veil_player()
        self.assertEqual(self.spells.get_obj_spell(15344).component, 218 << 16 | 185)
        self.cast(player, 185)
        self.cast(player, 185)
        inv = _get_inv(player)
        self.assertEqual(inv[:3], [(557, 5), (554, 5), (564, 5)])
        self.assertEqual(player.action_delay, 103)
        self.assertEqual(player.player_info_state.pending_seq, (8979, 0))
        self.assertEqual([call.args for call in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_MAGIC, 60, xp_for_level(60) + 58),
            effect_codecs.player_spot(1, 1881, 0, 0, 0),
            effect_codecs.synth_sound(5032),
            social_codecs.game_message("<col=a53fff>Your thieving abilities have been enhanced.</col>"),
            encode_varp(1042, 1 << 22, "")[:2],
            encode_varp(2972, 1 << 8, "")[:2],
            encode_varp(3079, 100, "")[:2],
            script_codecs.run_client_script(5931, 3122, 100),
            script_codecs.run_client_script(5931, 3121, 100),
        ])
        while self.server.tick < 149:
            self.tick(player)
        action = player.interaction = object()
        self.cast(player, 185)
        self.assertIs(player.interaction, action)
        self.assertEqual(player.packet_writer.send_raw.call_args.args,
                         social_codecs.game_message("You can only cast Shadow Veil every 30 seconds."))
        self.tick(player)
        self.cast(player, 185)
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(60) + 116) * 100)
        while self.server.tick < 200:
            self.tick(player)
        self.assertEqual(player.varps.get_varbit(12291), 1)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12291), 0)
        self.server.tick = 209
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12414), 1)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12414), 0)
        self.tick(player)
        fade = social_codecs.game_message("<col=a53fff>Your Shadow Veil has faded away.</col>")
        self.assertEqual(sum(c.args == fade for c in player.packet_writer.send_raw.call_args_list), 1)

    def test_shadow_veil_duration_uses_earned_magic_after_xp(self):
        for base, current, advance in ((47, 60, 0), (60, 47, 0), (47, 47, 1)):
            with self.subTest(base=base, current=current, advance=advance):
                player = self.veil_player(base)
                player.stats[STAT_MAGIC][0] = current
                if advance:
                    player.stats[STAT_MAGIC][1] = xp_for_level(base + 1) * 100 - 1
                start = self.server.tick
                self.cast(player, 185)
                player.stats[STAT_MAGIC][0] = 1
                self.server.tick = start + base + advance - 1
                self.tick(player)
                self.assertEqual(player.varps.get_varbit(12414), 1)
                self.tick(player)
                self.assertEqual(player.varps.get_varbit(12414), 0)
                self.assertEqual(player.varps.get_varbit(12291), int(base + advance < 50))

    def test_shadow_veil_failed_refresh_preserves_original_expiry(self):
        player = self.veil_player()
        self.cast(player, 185)
        _get_inv(player)[2] = (564, 4)
        self.server.tick = 150
        self.cast(player, 185)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12291), 0)
        self.assertEqual(player.varps.get_varbit(12414), 1)
        self.assertEqual(_get_inv(player)[:3], [(557, 5), (554, 5), (564, 4)])
        self.assertEqual(player.stats[STAT_MAGIC][1], (xp_for_level(60) + 58) * 100)
        self.server.tick = 160
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12414), 0)

    def test_arceuus_buff_refusals_leave_timers_off(self):
        for child, make_player, minimum in (
            (179, self.ward_player, 73), (180, self.arceuus_buff_player, 64),
            (181, self.arceuus_buff_player, 85), (185, self.veil_player, 47),
            (188, self.arceuus_buff_player, 80),
        ):
            with self.subTest(child=child):
                self.check_buff_refusals(child, make_player, minimum)

    def check_buff_refusals(self, child, make_player, minimum):
        for reason in ("op", "slot", "book", "level", "runes", "delay", "busy", "dying", "dead"):
            with self.subTest(reason=reason):
                player = make_player()
                if reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
                elif reason == "level":
                    player.stats[STAT_MAGIC][0] = minimum - 1
                elif reason == "runes":
                    _get_inv(player)[2] = None
                elif reason == "delay":
                    delay(player, 1)
                elif reason == "busy":
                    player.action_delay = 101
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "dead":
                    player.hp = 0
                xp = player.stats[STAT_MAGIC][1]
                before = list(_get_inv(player))
                self.cast(player, child, op=2 if reason == "op" else 1, slot=0 if reason == "slot" else -1)
                self.assertEqual(list(_get_inv(player)), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp)
                self.assertEqual(player.varps.get_varbit(12414), 0)
                self.assertEqual(player.varps.get_varp(2972), 0)
                self.assertEqual(player.combat.ward_of_arceuus_until, 0)
                self.assertEqual(player.combat.mark_of_darkness_until, 0)
                self.assertEqual(player.combat.charge_until, 0)
                self.assertEqual(player.varps.get_varp(272), 0)

    def test_arceuus_buff_login_preserves_primed_corruption_and_clears_only_transient_bits(self):
        player = self.arceuus_buff_player()
        player.varps.set_varp(1042, 2)
        self.cast(player, 180)
        self.server.tick += 3
        _get_inv(player)[:3] = [(557, 5), (554, 5), (564, 5)]
        self.cast(player, 185)
        self.server.tick += 3
        _get_inv(player)[:3] = [(566, 4), (561, 2), (564, 1)]
        player.stats[STAT_MAGIC][0] = 73
        self.cast(player, 179)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(player)
        logout.process()
        restored = self.arceuus_buff_player()
        AccountLoader(repo).apply_varps(restored, repo.load(player.username))
        self.assertEqual(restored.varps.get_varp(1042), 2 | (1 << 22))
        self.assertEqual(restored.varps.get_varp(2972), (1 << 10) | (1 << 8) | 17)
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varp(1042), 2)
        self.assertEqual(restored.varps.get_varp(2972), 1)
        self.assertEqual(restored.varps.get_varp(3079), 0)
        self.cast(restored, 181)
        self.assertEqual(restored.varps.get_varp(2972), 18)
        self.server.tick += 3
        _get_inv(restored)[:3] = [(557, 10), (554, 10), (564, 10)]
        self.cast(restored, 185)
        self.assertEqual(_get_inv(restored)[2], (564, 5))

    def pickpocket_with_veil(self, player, *, success, roll, remaining):
        self.cast(player, 185)
        self.server.tick += player.stats[STAT_MAGIC][0] - remaining - 1
        npc = Npc(1, 3106, self.defs.npcs[3106], player.cur_x + 1, player.cur_z, player.cur_level)
        self.send_input(player, *client_encoders.opnpc(3, 1), npc_world={1: npc})
        plugin, = self.server.skill_registry.verbs()["npc", 3, "pickpocket"]
        plugin.rng = Mock()
        plugin.rng.random.return_value = 0.1 if success else 0.99
        plugin.rng.randrange.return_value = roll
        plugin.rng.choice.side_effect = lambda options: options[0]
        plugin.rng.randint.side_effect = lambda low, high: high
        for _ in range(2):
            tick = self.server.tick
            self.tick(player)
            process_interaction(player, Mock(find_path=lambda *args, **kw: ()), self.bus, tick)
        self.assertIsNone(player.interaction)
        if success or not remaining:
            plugin.rng.randrange.assert_not_called()
        else:
            plugin.rng.randrange.assert_called_once_with(100)
        return npc

    def test_shadow_veil_only_spares_failed_pickpockets_below_fifteen_percent_while_active(self):
        self.server.skill_registry = SkillRegistry()
        PluginScan("content.skills.thieving").start(self.bus, self.server)
        for roll, remaining, spared in ((14, 1, True), (15, 1, False), (0, 0, False)):
            with self.subTest(roll=roll, remaining=remaining):
                player = self.veil_player()
                npc = self.pickpocket_with_veil(player, success=False, roll=roll, remaining=remaining)
                self.assertEqual(len(player.combat.incoming_hits), int(not spared))
                self.assertEqual(npc.anim_id, None if spared else 422)
                self.assertEqual(bool(getattr(player.combat, "thief_stun_until", 0)), not spared)
                self.assertEqual(player.stats[STAT_THIEVING][1], 0)
                if spared:
                    self.assertEqual(player.packet_writer.send_raw.call_args.args,
                                     social_codecs.game_message("Your attempt to steal goes unnoticed."))

    def test_shadow_veil_does_not_change_successful_pickpocket_rewards(self):
        self.server.skill_registry = SkillRegistry()
        PluginScan("content.skills.thieving").start(self.bus, self.server)
        player = self.veil_player()
        self.pickpocket_with_veil(player, success=True, roll=0, remaining=1)
        self.assertEqual(player.stats[STAT_THIEVING][1], 800)
        self.assertEqual(_get_inv(player)[3], (22521, 1))
        self.assertFalse(player.combat.incoming_hits)

    def test_vile_vigour_spends_current_prayer_once_and_clears_after_17_ticks(self):
        player = self.arceuus_player()
        xp = player.stats[STAT_PRAYER][1]
        self.cast(player, 186)
        self.cast(player, 186)
        inv = _get_inv(player)
        self.assertEqual(inv[:2], [(566, 1), (556, 3)])
        self.assertEqual(player.stats[STAT_PRAYER], [0, xp])
        self.assertEqual(player.run_energy, 97.25)
        self.assertEqual(player.player_info_state.pending_seq, (8978, 0))
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_PRAYER, 0, xp // 100),
            player_codecs.run_energy(9725),
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 76),
            effect_codecs.player_spot(1, 1876, 0, 0, 0),
            effect_codecs.synth_sound(5049),
        ])
        player.stats[STAT_PRAYER][0] = 10
        while self.server.tick < 117:
            self.tick(player)
        self.assertEqual(player.varps.get_varbit(12292), 1)
        self.cast(player, 186)
        self.assertEqual(player.run_energy, 97.25)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12292), 0)
        self.cast(player, 186)
        self.assertEqual(player.stats[STAT_PRAYER], [7, xp])
        self.assertEqual(player.run_energy, 100)
        self.assertEqual(inv[:2], [None, None])

    def test_vile_vigour_rejects_invalid_casts_without_spending_resources(self):
        for reason in ("full", "prayer", "runes", "level", "book", "delay", "dying", "dead"):
            with self.subTest(reason=reason):
                player = self.arceuus_player()
                inv = _get_inv(player)
                if reason == "full":
                    player.run_energy = 100
                elif reason == "prayer":
                    player.stats[STAT_PRAYER][0] = 0
                elif reason == "runes":
                    inv[1] = (556, 2)
                elif reason == "level":
                    player.stats[STAT_MAGIC][0] = 65
                elif reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
                elif reason == "delay":
                    delay(player, 1)
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "dead":
                    player.hp = 0
                before = (player.run_energy, player.stats[STAT_PRAYER][:], player.stats[STAT_MAGIC][:], list(inv))
                self.cast(player, 186)
                self.assertEqual((player.run_energy, player.stats[STAT_PRAYER], player.stats[STAT_MAGIC], list(inv)), before)
                self.assertEqual(player.varps.get_varbit(12292), 0)

    def test_login_clears_saved_vile_vigour_bit_without_a_running_timer(self):
        player = self.arceuus_player()
        player.varps.set_varbit(12292, 1)
        self.bus.publish_unbound("session_engine_login", session=player, players={1: player})
        self.assertEqual(player.varps.get_varbit(12292), 0)

    def test_energy_transfer_sends_run_energy_only_to_target_after_paying_costs(self):
        caster = self.lunar_player(20)
        caster.stats[STAT_MAGIC] = [91, xp_for_level(91) * 100]
        caster.stats[STAT_DEFENCE] = [40, xp_for_level(40) * 100]
        caster.run_energy = 35
        target = self.lunar_player(index=2)
        target.run_energy = 27
        caster.varps.get_varp.return_value = 999
        target.varps.get_varp.return_value = 500
        inv = _get_inv(caster)
        inv[:3] = [(9075, 3), (563, 2), (561, 1)]
        self.cast(caster, 144, target)
        self.assertEqual((caster.hp, target.run_energy), (20, 27))
        self.assertEqual(inv[:3], [(9075, 3), (563, 2), (561, 1)])
        target.packet_writer.send_raw.assert_not_called()
        caster.varps.get_varp.return_value = 1000
        self.cast(caster, 144, target)
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual((caster.hp, caster.run_energy, target.run_energy), (10, 35, 100))
        self.assertEqual(caster.stats[STAT_HITPOINTS], [10, 115499])
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(91) + 100) * 100)
        caster.varps.set_varp.assert_any_call(300, 0)
        target.varps.set_varp.assert_called_once_with(300, 1000)
        energy = player_codecs.run_energy(10000)
        for player, count in ((caster, 0), (target, 1)):
            packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
            self.assertEqual(packets.count(energy), count)

    def test_dream_consumes_once_and_heals_current_hp_without_changing_xp(self):
        player = self.lunar_player()
        hp_row = player.stats[STAT_HITPOINTS].copy()
        self.cast(player, 130)
        self.cast(player, 130)
        inv = _get_inv(player)
        self.assertEqual(inv[:3], [(9075, 2), (564, 1), (559, 5)])
        self.assertEqual(player.player_info_state.pending_seq, (7627, 0))
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 82),
        ])
        player.packet_writer.reset_mock()
        for _ in range(33):
            self.tick(player)
        self.assertEqual(player.hp, 8)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list],
                         [effect_codecs.player_spot(1, 277, 0, 0, 0)] * 8)
        self.tick(player)
        self.assertEqual(player.hp, 9)
        self.assertEqual(player.packet_writer.send_raw.call_args.args,
                         player_codecs.update_stat(STAT_HITPOINTS, 9, hp_row[1] // 100))
        for _ in range(34):
            self.tick(player)
        self.assertEqual(player.hp, 10)
        self.assertEqual(player.stats[STAT_HITPOINTS], hp_row)
        self.assertEqual(player.player_info_state.pending_seq, (7628, 0))
        self.assertIsNone(player.dream_state)
        self.assertEqual(player.action_delay, 169)
        player.packet_writer.reset_mock()
        self.tick(player)
        player.packet_writer.send_raw.assert_not_called()

    def test_dream_refusals_spend_nothing(self):
        for reason in ("full", "boosted", "missing", "level", "book", "delay", "locked", "dying", "dead"):
            with self.subTest(reason=reason):
                player = self.lunar_player({"full": 10, "boosted": 12, "dead": 0}.get(reason, 8))
                inv = _get_inv(player)
                if reason == "missing":
                    inv[2] = (559, 4)
                if reason == "level":
                    player.stats[STAT_MAGIC][0] = 78
                if reason == "locked":
                    delay(player, 1)
                if reason == "book":
                    player.varps.get_varbit = lambda _: 0
                if reason == "dying":
                    player.combat.dying_ticks = 0
                if reason == "delay":
                    player.action_delay = 101
                before = list(inv)
                self.cast(player, 130)
                self.assertIsNone(getattr(player, "dream_state", None))
                self.assertEqual(list(inv), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(79) * 100)
                if reason in ("full", "boosted"):
                    self.assertIn(b"already full", player.packet_writer.send_raw.call_args.args[1])

    def test_dream_wakes_on_movement_before_first_tick_or_on_heal_tick(self):
        for ticks, field in ((0, "cur_x"), (33, "cur_z"), (33, "cur_level")):
            with self.subTest(ticks=ticks, field=field):
                player = self.lunar_player()
                self.cast(player, 130)
                for _ in range(ticks):
                    self.tick(player)
                setattr(player, field, getattr(player, field) + 1)
                player.packet_writer.reset_mock()
                self.tick(player)
                self.assertEqual(player.hp, 8)
                self.assertEqual(player.player_info_state.pending_seq, (7628, 0))
                self.assertIsNone(player.dream_state)
                self.assertEqual(player.action_delay, self.server.tick + 1)
                player.packet_writer.send_raw.assert_not_called()

    def test_death_on_heal_tick_cancels_dream_without_overwriting_death_sequence(self):
        player = self.lunar_player()
        self.cast(player, 130)
        for _ in range(33):
            self.tick(player)
        player.combat.dying_ticks = 1
        player.hp = 0
        player.player_info_state.set_sequence(836)
        player.packet_writer.reset_mock()
        self.tick(player)
        self.assertIsNone(player.dream_state)
        self.assertEqual(player.hp, 0)
        self.assertEqual(player.player_info_state.pending_seq, (836, 0))
        player.packet_writer.send_raw.assert_not_called()

    def healer(self, hp=10):
        caster = self.lunar_player(hp)
        caster.stats[STAT_MAGIC] = [95, xp_for_level(95) * 100]
        caster.stats[STAT_DEFENCE] = [40, xp_for_level(40) * 100]
        _get_inv(caster)[:3] = [(9075, 7), (563, 9), (565, 4)]
        return caster

    def test_lunar_heals_transfer_hp_once_per_cast_and_preserve_hitpoints_xp(self):
        caster = self.healer()
        inv = _get_inv(caster)
        target = self.lunar_player(7, index=2)
        target.cur_x += 4
        self.cast(caster, 145, target)
        self.cast(caster, 145, target)
        self.assertEqual((caster.hp, target.hp), (7, 10))
        self.assertEqual(inv[:3], [(9075, 4), (563, 6), (565, 3)])
        self.assertEqual(caster.action_delay, 105)
        self.assertEqual(caster.player_info_state.pending_seq, (4411, 0))
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_HITPOINTS, 7, 1154),
            effect_codecs.synth_sound(2895),
            player_codecs.update_stat(STAT_MAGIC, 95, xp_for_level(95) + 101),
            social_codecs.game_message("You transfer some of your health to player2."),
        ])
        self.assertEqual([c.args for c in target.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_HITPOINTS, 10, 1154),
            effect_codecs.player_spot(2, 736, 92, 0, 0),
            effect_codecs.synth_sound(2892),
            social_codecs.game_message("player1 has transferred some of their health to you."),
        ])

        target.cur_x = caster.cur_x + 1
        target.cur_z += 1
        target.hp = 6
        other = self.lunar_player(8, index=3)
        caster.packet_writer.reset_mock()
        target.packet_writer.reset_mock()
        self.server.tick = 104
        self.cast(caster, 148)
        caster.packet_writer.send_raw.assert_not_called()
        self.server.tick = 105
        self.cast(caster, 148)
        self.cast(caster, 148)
        self.assertEqual((caster.hp, target.hp, other.hp), (2, 9, 10))
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual(caster.action_delay, 112)
        self.assertEqual(caster.player_info_state.pending_seq, (4409, 0))
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_HITPOINTS, 2, 1154),
            effect_codecs.synth_sound(2894),
            player_codecs.update_stat(STAT_MAGIC, 95, xp_for_level(95) + 225),
            social_codecs.game_message("The spell affected 2 nearby people."),
        ])
        for player in (target, other):
            self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
                player_codecs.update_stat(STAT_HITPOINTS, player.hp, 1154),
                effect_codecs.player_spot(player.player_index, 745, 90, 0, 0),
                effect_codecs.synth_sound(2892),
                social_codecs.game_message("player1 has transferred some of their health to you."),
            ])
        for player in (caster, target, other):
            self.assertEqual(player.stats[STAT_HITPOINTS], [10, 115499])

    def test_group_heal_redistributes_capped_shares_and_only_counts_actual_recipients(self):
        for hp, before, after in (
            (10, [9, 4], [10, 10]),
            (10, [4, 9], [10, 10]),
            (10, [9, 9], [10, 10]),
            (10, [4, 4, 4], [7, 6, 6]),
            (3, [5, 5, 5], [6, 6, 5]),
        ):
            with self.subTest(hp=hp, before=before):
                caster = self.healer(hp)
                targets = [self.lunar_player(value, index=i) for i, value in enumerate(before, 2)]
                self.cast(caster, 148)
                self.assertEqual([p.hp for p in targets], after)
                self.assertEqual(hp - caster.hp, sum(after) - sum(before))
                count = sum(a > b for a, b in zip(after, before))
                message = social_codecs.game_message(f"The spell affected {count} nearby people.")
                self.assertEqual(caster.packet_writer.send_raw.call_args.args, message)
                for player, initial in zip(targets, before):
                    if player.hp == initial:
                        player.packet_writer.send_raw.assert_not_called()

    def test_heal_group_excludes_unavailable_and_uninjured_players(self):
        caster = self.healer(8)
        self.lunar_player(8, index=2).cur_level += 1
        self.lunar_player(8, index=3).cur_x += 2
        self.lunar_player(8, index=4).logged_in = False
        self.lunar_player(8, index=5).fully_ready = False
        self.lunar_player(8, index=6).combat.dying_ticks = 0
        self.lunar_player(0, index=7)
        self.lunar_player(11, index=8)
        caster.interaction = action = object()
        self.cast(caster, 148)
        self.assertIs(caster.interaction, action)
        self.assertEqual(caster.hp, 8)
        self.assertEqual(caster.action_delay, -1)
        self.assertEqual(_get_inv(caster)[:3], [(9075, 7), (563, 9), (565, 4)])
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            social_codecs.game_message("There are no players around you with whom you can share health."),
        ])

    def test_healing_rejections_preserve_hp_runes_and_xp(self):
        for child in (145, 148):
            for reason in ("dead", "dying", "delay", "low_hp", "defence", "magic", "book",
                           "runes", "dead_target", "dying_target", "full"):
                with self.subTest(child=child, reason=reason):
                    caster = self.healer()
                    target = self.lunar_player(4, index=2)
                    if reason == "dead":
                        caster.hp = 0
                    elif reason == "dying":
                        caster.combat.dying_ticks = 0
                    elif reason == "delay":
                        delay(caster, 1)
                    elif reason == "low_hp":
                        caster.hp = 2
                    elif reason == "defence":
                        caster.stats[STAT_DEFENCE][0] = 39
                    elif reason == "magic":
                        caster.stats[STAT_MAGIC][0] = 91
                    elif reason == "book":
                        caster.varps.get_varbit = lambda bit: 0
                    elif reason == "runes":
                        _get_inv(caster)[2] = None
                    elif reason == "dead_target":
                        target.hp = 0
                    elif reason == "dying_target":
                        target.combat.dying_ticks = 0
                    elif reason == "full":
                        target.hp = 10
                    before = caster.hp, target.hp, list(_get_inv(caster))
                    self.cast(caster, child, target if child == 145 else None)
                    self.assertEqual((caster.hp, target.hp, list(_get_inv(caster))), before)
                    self.assertEqual(caster.action_delay, -1)
                    self.assertEqual(caster.stats[STAT_MAGIC][1], xp_for_level(95) * 100)
                    target.packet_writer.send_raw.assert_not_called()

    def test_heal_other_caps_at_three_quarters_and_interrupts_previous_action(self):
        caster = self.healer(7)
        target = self.lunar_player(1, index=2)
        caster.interaction = object()
        caster.combat.target_index = 9
        production_task.start(caster, "magic_task", step=self.fail, cycle=1)
        self.cast(caster, 145, target)
        self.assertEqual((caster.hp, target.hp), (2, 6))
        self.assertIsNone(caster.interaction)
        self.assertIsNone(caster.combat.target_index)
        self.assertIsNone(caster.magic_task)

    def imbue_player(self):
        player = self.cure_player(severity=0)
        player.stats[STAT_MAGIC] = [82, xp_for_level(82) * 100]
        _get_inv(player)[:4] = [(9075, 4), (555, 14), (554, 14), None]
        return player

    def test_imbue_pays_once_and_recast_on_expiry_replaces_the_deadline(self):
        caster = self.imbue_player()
        self.assertEqual(self.spells.get_obj_spell(9124).component, 218 << 16 | 133)
        self.cast(caster, 133)
        self.cast(caster, 133)
        inv = _get_inv(caster)
        self.assertEqual(inv[:3], [(9075, 2), (555, 7), (554, 7)])
        self.assertEqual(caster.action_delay, 103)
        self.assertEqual(caster.player_info_state.pending_seq, (722, 0))
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            effect_codecs.player_spot(1, 141, 92, 0, 0),
            effect_codecs.synth_sound(2888),
            player_codecs.update_stat(STAT_MAGIC, 82, xp_for_level(82) + 86),
            social_codecs.game_message("You are charged to combine runes!"),
            encode_varp(439, 6, "")[:2],
        ])
        self.server.tick = 119
        action = caster.interaction = object()
        self.cast(caster, 133)
        self.assertIs(caster.interaction, action)
        self.assertEqual(caster.packet_writer.send_raw.call_args.args,
                         social_codecs.game_message("You've already cast a magic imbue!"))
        self.tick(caster)
        self.assertEqual(caster.varps.get_varbit(5438), 1)
        self.cast(caster, 133)
        self.tick(caster)
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(82) + 172) * 100)
        self.assertEqual(caster.varps.get_varp(439), 6)
        self.assertEqual(caster.varps.flush_changed(), [])
        self.server.tick = 139
        self.tick(caster)
        self.assertEqual(caster.varps.get_varbit(5438), 1)
        self.tick(caster)
        self.assertEqual(caster.varps.flush_changed(), [encode_varp(439, 2, "")])
        self.tick(caster)
        self.assertEqual(caster.varps.flush_changed(), [])

    def test_failed_imbue_recast_expires_on_time_after_switching_spellbooks(self):
        caster = self.imbue_player()
        self.cast(caster, 133)
        caster.varps.set_varbit(VARBIT_SPELLBOOK, 3)
        self.server.tick = 120
        self.cast(caster, 133)
        self.tick(caster)
        self.assertEqual(caster.varps.get_varp(439), 3)
        self.assertEqual(_get_inv(caster)[:3], [(9075, 2), (555, 7), (554, 7)])
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(82) + 86) * 100)

    def test_imbue_refusals_do_not_pay_or_activate(self):
        for reason in ("delay", "dying", "dead", "action", "magic", "book", "runes", "op", "slot"):
            with self.subTest(reason=reason):
                caster = self.imbue_player()
                if reason == "delay":
                    delay(caster, 2)
                elif reason == "dying":
                    caster.combat.dying_ticks = 0
                elif reason == "dead":
                    caster.hp = 0
                elif reason == "action":
                    caster.action_delay = 101
                elif reason == "magic":
                    caster.stats[STAT_MAGIC][0] = 81
                elif reason == "book":
                    caster.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                elif reason == "runes":
                    _get_inv(caster)[2] = (554, 6)
                before = list(_get_inv(caster))
                self.cast(caster, 133, op=2 if reason == "op" else 1, slot=0 if reason == "slot" else -1)
                self.assertEqual(list(_get_inv(caster)), before)
                self.assertEqual(caster.stats[STAT_MAGIC][1], xp_for_level(82) * 100)
                self.assertEqual(caster.varps.get_varbit(5438), 0)
                self.assertEqual(caster.action_delay, 101 if reason == "action" else -1)

    def test_imbue_expiry_preserves_vengeance_and_spellbook(self):
        caster = self.vengeance_player()
        _get_inv(caster)[3:5] = [(555, 7), (554, 7)]
        self.cast(caster, 147)
        self.server.tick = 103
        self.cast(caster, 133)
        self.assertEqual(caster.varps.get_varp(439), 194 | 4)
        self.server.tick = 123
        self.tick(caster)
        self.assertEqual(caster.varps.get_varp(439), 194)
        self.server.tick = 150
        self.tick(caster)
        self.assertEqual(caster.varps.get_varp(439), 66)

    def vengeance_player(self, index=1):
        player = self.cure_player(index, severity=0)
        player.stats[STAT_MAGIC] = [94, xp_for_level(94) * 100]
        _get_inv(player)[:4] = [(9075, 7), (560, 4), (557, 20), None]
        return player

    def test_vengeance_expires_without_spending_the_rebound(self):
        caster = self.vengeance_player()
        self.cast(caster, 147)
        self.cast(caster, 147)
        inv = _get_inv(caster)
        self.assertEqual(inv[:3], [(9075, 3), (560, 2), (557, 10)])
        self.assertEqual(caster.action_delay, 103)
        self.assertEqual(caster.player_info_state.pending_seq, (8316, 0))
        self.assertEqual(caster.varps.get_varbit(2451), 1)
        self.server.tick = 149
        self.tick(caster)
        self.assertEqual(caster.varps.get_varbit(2451), 1)
        self.tick(caster)
        self.assertEqual(caster.varps.get_varbit(2451), 0)
        self.assertEqual(caster.varps.get_varbit(2450), 1)
        self.assertEqual(caster.varps.flush_changed(), [encode_varp(439, 66, "")])
        self.assertEqual([c.args for c in caster.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            effect_codecs.player_spot(1, 725, 92, 0, 0),
            effect_codecs.synth_sound(2907),
            player_codecs.update_stat(STAT_MAGIC, 94, xp_for_level(94) + 112),
            encode_varp(439, 194, "")[:2],
        ])

    def test_vengeance_other_interrupts_and_shares_only_the_casters_cooldown(self):
        caster = self.vengeance_player()
        target = self.vengeance_player(2)
        caster.interaction = object()
        production_task.start(caster, "magic_task", step=self.fail, cycle=1)
        caster.combat.target_index = 9
        self.cast(caster, 146, target)
        self.cast(caster, 146, target)
        self.assertIsNone(caster.magic_task)
        self.assertIsNone(caster.interaction)
        self.assertIsNone(caster.combat.target_index)
        self.assertEqual(caster.action_delay, 105)
        self.assertEqual(caster.player_info_state.pending_seq, (4411, 0))
        self.assertEqual(caster.varps.get_varp(439), 130)
        self.assertEqual(target.varps.get_varp(439), 66)
        self.assertEqual([c.args for c in target.packet_writer.send_raw.call_args_list], [
            effect_codecs.player_spot(2, 726, 92, 0, 0),
            effect_codecs.synth_sound(2908),
            social_codecs.game_message("You have the power of vengeance!"),
        ])
        self.server.tick = 149
        self.cast(caster, 147)
        self.assertIn(social_codecs.game_message("You need to wait another 1 second to cast a vengeance."),
                      [c.args for c in caster.packet_writer.send_raw.call_args_list])
        self.assertEqual(_get_inv(caster)[:3], [(9075, 4), (560, 2), (557, 10)])
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(94) + 108) * 100)
        self.server.tick = 150
        self.cast(caster, 147)
        self.tick(caster)
        self.assertEqual(_get_inv(caster)[:3], [None] * 3)
        self.assertEqual(caster.varps.get_varp(439), 194)
        self.assertEqual(target.varps.get_varp(439), 66)
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(94) + 220) * 100)

    def test_vengeance_refusals_spend_nothing(self):
        for reason in ("delay", "dying", "dead", "defence", "magic", "runes", "book", "slot", "op",
                       "dying_target", "dead_target", "offline", "self", "plane"):
            with self.subTest(reason=reason):
                caster = self.vengeance_player()
                target = self.vengeance_player(2)
                if reason == "delay":
                    delay(caster, 2)
                elif reason == "dying":
                    caster.combat.dying_ticks = 0
                elif reason == "dead":
                    caster.hp = 0
                elif reason == "defence":
                    caster.stats[STAT_DEFENCE][0] = 39
                elif reason == "magic":
                    caster.stats[STAT_MAGIC][0] = 93
                elif reason == "runes":
                    _get_inv(caster)[2] = (557, 9)
                elif reason == "book":
                    caster.varps.set_varbit(VARBIT_SPELLBOOK, 0)
                elif reason == "dying_target":
                    target.combat.dying_ticks = 0
                elif reason == "dead_target":
                    target.hp = 0
                elif reason == "offline":
                    target.logged_in = False
                elif reason == "plane":
                    target.cur_level += 1
                before = list(_get_inv(caster))
                if reason in ("dying_target", "dead_target", "offline", "plane", "self"):
                    self.cast(caster, 146, caster if reason == "self" else target)
                else:
                    self.cast(caster, 147, op=9 if reason == "op" else 1, slot=0 if reason == "slot" else -1)
                self.assertEqual(list(_get_inv(caster)), before)
                self.assertEqual(caster.stats[STAT_MAGIC][1], xp_for_level(94) * 100)
                self.assertEqual(caster.action_delay, -1)
                self.assertEqual(caster.varps.get_varbit(2451), 0)
                self.assertEqual(target.varps.get_varbit(2450), 0)

    def test_login_clears_saved_vengeance_and_imbue_without_changing_spellbook_or_other_bits(self):
        caster = self.vengeance_player()
        caster.varps.set_varp(439, 2 | 256)
        _get_inv(caster)[3:5] = [(555, 7), (554, 7)]
        self.cast(caster, 147)
        self.server.tick = 103
        self.cast(caster, 133)
        repo = CharacterRepository(self.enterContext(TemporaryDirectory()))
        logout = PlayerLogoutProcess(self.server._players, Mock(), AccountSavingService(repo), self.bus)
        logout.queue_logout(caster)
        logout.process()
        self.assertFalse(self.server._players)
        restored = self.vengeance_player()
        AccountLoader(repo).apply_varps(restored, repo.load(caster.username))
        self.assertEqual(restored.varps.get_varp(439), 2 | 256 | 64 | 128 | 4)
        self.bus.publish_unbound("session_engine_login", session=restored)
        self.assertEqual(restored.varps.get_varp(439), 2 | 256)
        self.cast(restored, 147)
        self.assertEqual(restored.varps.get_varbit(2450), 1)
        apply_typeless_hit(restored, restored.hp)
        self.assertEqual(restored.varps.get_varp(439), 2 | 256 | 128)
