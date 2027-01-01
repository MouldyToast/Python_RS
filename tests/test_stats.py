import json
from random import Random
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.cheat.commands import cmd_heal, cmd_lvl
from api.combat.combat import CombatSystem
from api.combat.combat_commons.combat_effects import stat_drain
from api.combat.combat_commons.types import CombatState, IncomingHit
from api.combat.death.player_death import process_dying
from api.combat.hit.player_hit_processor import apply_incoming_hits
from api.combat.combat_formulas.combat_formulas import combat_level
from api.mechanics.toxins.player_poison import HITMARK_POISON, try_poison
from api.player_output.dialogs import register_dialog_packets
from api.player_output.interfaces import InterfaceState
from api.skills.skill_xp import stat_advance
from api.stats.player_regen import regenerate_hitpoints
from api.stats.stats import (
    STAT_ATTACK, STAT_HITPOINTS, STAT_PRAYER, STAT_SLAYER, base_level, init_stats,
    send_stat, set_current_level, xp_for_level,
)
from content.skills.slayer.slayer import SlayerScript, SlayerState
from content.skills.slayer.slayer_defs import BLOCK_COST, CANCEL_COST, MASTERS
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.npc_world import NpcWorld
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from net.player_session import PlayerSession
from net import client_encoders, player_codecs, social_codecs
from net.player_info import PlayerInfoState


class PlayerStatsTests(unittest.TestCase):
    def setUp(self):
        self.player = PlayerSession(
            "tester", 1, None, None, None, Mock(), fully_ready=True, packet_writer=Mock(),
            player_info_state=PlayerInfoState(1),
        )
        self.player.stats = init_stats()

    def test_drain_clamps_once_and_explicit_resend_keeps_fractional_xp(self):
        player = self.player
        xp = xp_for_level(50) * 100 + 93
        player.stats[STAT_ATTACK] = [4, xp]
        player.hp = 3
        stat_drain(player, [STAT_ATTACK, STAT_ATTACK, STAT_HITPOINTS], 5)
        set_current_level(player, STAT_HITPOINTS, 0)
        self.assertEqual(player.stats[STAT_ATTACK], [0, xp])
        self.assertEqual(player.hp, 0)
        self.assertEqual(player.stats[STAT_HITPOINTS], [10, 115400])
        send_stat(player, STAT_ATTACK)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_ATTACK, 0, xp // 100),
            player_codecs.update_stat(STAT_HITPOINTS, 0, 1154),
            player_codecs.update_stat(STAT_ATTACK, 0, xp // 100),
        ])

    def test_debug_level_set_resets_xp_and_hp_even_at_same_current_level(self):
        self.player.stats[STAT_HITPOINTS][1] += 99
        cmd_lvl(self.player, None, ["hitpoints", "10"])
        self.assertEqual(self.player.stats[STAT_HITPOINTS], [10, 115400])
        self.assertTrue(self.player.player_info_state.needs_appearance)
        cmd_lvl(self.player, None, ["hitpoints", "70"])
        self.assertEqual((self.player.hp, self.player.max_hp), (70, 70))
        self.assertEqual(self.player.stats[STAT_HITPOINTS], [70, xp_for_level(70) * 100])

    def test_login_starts_independent_recovery_clocks_without_item_scripts(self):
        bus = EventBus()
        PluginScan("api.stats").start(bus, None)
        first = self.player
        second = PlayerSession("second", 2, None, None, None, Mock(), packet_writer=Mock())
        second.stats = init_stats()
        for player in (first, second):
            player.stats[STAT_ATTACK][0] = 3
            player.stats[STAT_PRAYER][0] = 6
            player.hp = 9
            player.combat = CombatState()
            player.varps = Mock(get_varp=lambda _: 0, get_varbit=lambda _: 0)
        combat = Mock()
        bus.publish_unbound("player_login", session=first)
        bus.publish_unbound("player_tick", session=first, tick=1)
        CombatSystem.process_tick(combat, first, 1)
        bus.publish_unbound("player_login", session=second)
        for tick in range(2, 101):
            for player in (first, second):
                bus.publish_unbound("player_tick", session=player, tick=tick)
                CombatSystem.process_tick(combat, player, tick)
        self.assertEqual(first.stats[STAT_ATTACK], [2, 0])
        self.assertEqual(first.stats[STAT_PRAYER], [6, 0])
        self.assertEqual(first.hp, 10)
        self.assertEqual([c.args for c in first.packet_writer.send_raw.call_args_list], [
            player_codecs.update_stat(STAT_ATTACK, 2, 0),
            player_codecs.update_stat(STAT_HITPOINTS, 10, 1154),
        ])
        second.packet_writer.send_raw.assert_not_called()
        self.assertEqual((second.boost_restore_clock, second.regen_clock), (1, 1))
        bus.publish_unbound("player_login", session=second)
        self.assertEqual((second.boost_restore_clock, second.regen_clock), (100, 100))
        self.assertEqual((second.stats[STAT_ATTACK][0], second.hp), (3, 9))

    def test_death_pauses_late_healing_but_stat_recovery_still_runs(self):
        player = self.player
        bus = EventBus()
        PluginScan("api.stats").start(bus, None)
        bus.publish_unbound("player_login", session=player)
        player.varps = Mock(get_varp=lambda _: 0)
        player.combat = CombatState(dying_ticks=0)
        player.hp = 0
        player.stats[STAT_ATTACK][0] = 0
        player.boost_restore_clock = player.regen_clock = 1
        bus.publish_unbound("player_tick", session=player, tick=100)
        CombatSystem.process_tick(Mock(), player, 100)
        self.assertEqual((player.hp, player.regen_clock, player.combat.dying_ticks), (0, 1, 1))
        self.assertEqual(player.stats[STAT_ATTACK], [1, 0])
        player.packet_writer.send_raw.assert_called_once()
        self.assertEqual(player.packet_writer.send_raw.call_args.args, player_codecs.update_stat(STAT_ATTACK, 1, 0))

    def test_hitpoints_cape_halves_the_next_health_interval_only(self):
        player = self.player
        player.worn = [None] * 14
        player.worn[1] = (9768, 1)
        player.hp = 7
        player.regen_clock = 1
        player.varps = Mock(get_varbit=lambda _: 0)
        regenerate_hitpoints(player)
        self.assertEqual((player.hp, player.regen_clock), (8, 50))
        player.varps.get_varbit = lambda bit: bit == 4111
        for _ in range(50):
            regenerate_hitpoints(player)
        self.assertEqual((player.hp, player.regen_clock), (9, 25))

    def test_regeneration_leaves_overheal_and_preserves_rapid_heal_interval(self):
        self.player.varps = Mock(get_varbit=lambda bit: bit == 4111)
        self.player.hp = 12
        self.player.regen_clock = 1
        regenerate_hitpoints(self.player)
        self.assertEqual(self.player.hp, 12)
        self.assertEqual(self.player.regen_clock, 50)
        self.player.hp = 9
        for _ in range(49):
            regenerate_hitpoints(self.player)
        self.player.packet_writer.send_raw.assert_not_called()
        regenerate_hitpoints(self.player)
        self.assertEqual(self.player.hp, 10)
        self.assertEqual(self.player.packet_writer.send_raw.call_args.args,
                         player_codecs.update_stat(STAT_HITPOINTS, 10, 1154))

    def test_lethal_poison_caps_damage_and_starts_death(self):
        self.player.varps = Mock(get_varp=lambda _: 0)
        self.player.combat = CombatState()
        self.player.hp = 3
        try_poison(self.player, initial_damage=6, tick=1)
        self.assertEqual(self.player.hp, 0)
        self.assertEqual(self.player.combat.dying_ticks, 0)
        self.assertEqual(self.player.player_info_state.pending_hitsplats, [(HITMARK_POISON, 3, 0)])
        self.assertEqual(self.player.player_info_state.pending_headbar[1], 0)
        self.assertEqual(self.player.packet_writer.send_raw.call_args_list[0].args,
                         player_codecs.update_stat(STAT_HITPOINTS, 0, 1154))

    def test_trap_death_resends_all_stats_once_including_restored_health(self):
        from content.bosses.toa.crondis_hazards import CrondisHazards

        player = self.player
        player.combat = CombatState()
        player.hp = 2
        player.run_energy = 1.15
        player.varps = Mock()
        player.stats[STAT_PRAYER] = [2, xp_for_level(45) * 100 + 90]
        with patch("random.randint", return_value=10):
            CrondisHazards(0).hit(player, 1, base=4, cooldown=3)
        self.assertEqual(player.player_info_state.pending_hitsplats, [(16, 2, 0)])
        self.assertEqual(player.combat.dying_ticks, 0)
        player.packet_writer.reset_mock()
        server = Mock()
        for _ in range(6):
            process_dying(server, player, player.combat)
        self.assertEqual(player.combat.dying_ticks, -1)
        self.assertEqual(player.hp, 10)
        self.assertEqual(player.stats[STAT_PRAYER], [2, xp_for_level(45) * 100 + 90])
        expected = [player_codecs.update_stat(stat, level, xp // 100)
                    for stat, (level, xp) in player.stats.items()]
        packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
        self.assertEqual([pkt for pkt in packets if pkt[0] == expected[0][0]], expected)
        self.assertEqual(player.run_energy_units, 10000)
        self.assertEqual(packets.count(player_codecs.run_energy(10000)), 1)

    def test_blocked_hit_still_shows_zero_splat_without_repeating_hp(self):
        self.player.varps = Mock(get_varbit=lambda _: 1)
        server = Mock()
        npc = server.npc_world.get.return_value = Mock(index=1, dead=False, hp=10, private_area=None)
        state = CombatState(incoming_hits=[IncomingHit(npc, 4, 10)])
        apply_incoming_hits(server, self.player, state, 10)
        self.assertEqual(self.player.hp, 10)
        self.assertEqual(self.player.player_info_state.pending_hitsplats, [(12, 0, 0)])
        self.player.packet_writer.send_raw.assert_called_once()

    def test_login_restores_visible_stats_but_combat_uses_earned_levels(self):
        stats = self.player.stats
        stats[STAT_ATTACK] = [99, xp_for_level(99) * 100 + 63]
        stats[STAT_PRAYER] = [70, xp_for_level(70) * 100]
        expected = combat_level(stats)
        stats[STAT_ATTACK][0] = 115
        stats[STAT_PRAYER][0] = 0
        saved = json.loads(json.dumps(self.player.to_save_dict()))
        self.player.stats = init_stats()
        CharacterApplier().apply(self.player, saved)
        self.assertEqual(self.player.stats, stats)
        self.assertEqual(self.player.player_info_state.combat_level, expected)

    def test_hp_gain_preserves_damage_and_sends_current_hp(self):
        threshold = xp_for_level(12) * 100
        self.player.hp = 4
        stat_advance(self.player, STAT_HITPOINTS, threshold / 100 - xp_for_level(10))
        self.assertEqual(self.player.stats[STAT_HITPOINTS], [12, threshold])
        self.assertEqual((self.player.hp, self.player.max_hp), (6, 12))
        first = self.player.packet_writer.send_raw.call_args_list[0]
        self.assertEqual(first.args, player_codecs.update_stat(STAT_HITPOINTS, 6, threshold // 100))

    def test_heal_restores_prayer_without_losing_fractional_xp(self):
        xp = xp_for_level(70) * 100 - 1
        self.player.stats[STAT_PRAYER] = [2, xp]
        self.player.hp = 1
        self.player.varps = Mock()
        cmd_heal(self.player, None, [])
        self.assertEqual(self.player.stats[STAT_PRAYER], [69, xp])
        self.assertEqual(self.player.hp, 10)

    def test_level_thresholds_include_exact_centi_xp_and_stop_at_99(self):
        stats = self.player.stats
        self.assertEqual(base_level(stats, STAT_ATTACK), 1)
        for level in range(2, 100):
            with self.subTest(level=level):
                xp = xp_for_level(level) * 100
                stats[STAT_ATTACK] = [0, xp - 1]
                self.assertEqual(base_level(stats, STAT_ATTACK), level - 1)
                stats[STAT_ATTACK] = [120, xp]
                self.assertEqual(base_level(stats, STAT_ATTACK), level)
        stats[STAT_ATTACK] = [99, 200_000_000 * 100]
        self.assertEqual(base_level(stats, STAT_ATTACK), 99)

    def test_fractional_award_crosses_threshold_while_drained(self):
        xp = xp_for_level(99) * 100
        self.player.stats[STAT_ATTACK] = [90, xp - 1]
        stat_advance(self.player, STAT_ATTACK, 0.01)
        self.assertEqual(self.player.stats[STAT_ATTACK], [90, xp])
        self.assertEqual(self.player.player_info_state.combat_level, 35)
        self.player.packet_writer.reset_mock()
        stat_advance(self.player, STAT_ATTACK, 0.01)
        self.assertEqual(self.player.stats[STAT_ATTACK], [90, xp + 1])
        self.player.packet_writer.send_raw.assert_called_once()

    def test_redemption_uses_earned_prayer_then_depletes_current_points(self):
        xp = xp_for_level(80) * 100 - 1
        self.player.stats[STAT_PRAYER] = [2, xp]
        self.player.hp, self.player.max_hp = 10, 80
        self.player.worn = [None] * 14
        store = VarbitStore()
        store.defs = {
            2450: (439, 6, 6), 4103: (375, 0, 0), 4111: (83, 7, 7),
            4118: (83, 14, 14), 4120: (83, 16, 16),
        }
        self.player.varps = PlayerVarps(store)
        self.player.varps.set_varbit(4111, 1)
        self.player.varps.set_varbit(4120, 1)
        self.player.varps.set_varbit(4103, 1)
        self.player.regen_clock = 1
        server = Mock()
        server.npc_world = NpcWorld()
        npc = server.npc_world.spawn(3031, 3222, 3218, 0, stationary=True)
        npc.hp = npc.max_hp = 10
        server.npc_world.process_tick()
        server.npc_world.post_tick()
        server.combat_system.npc_combat.file_cards = {}
        server.combat_system.npc_combat.get.return_value.defend_sound = None
        self.player.varps.set_varbit(2450, 1)
        state = CombatState(incoming_hits=[IncomingHit(npc, 4, 10)])
        apply_incoming_hits(server, self.player, state, 10)
        self.assertEqual(npc.hp, 7)
        self.assertEqual(npc.hitsplats, [(16, 3, 0)])
        server.npc_world.post_tick()
        self.assertFalse(npc.hitsplats)
        server.npc_world.process_tick()
        self.assertIn(npc.index, server.npc_world._active_npcs)
        self.assertEqual(self.player.varps.get_varbit(2450), 0)
        self.assertEqual([c.args for c in self.player.packet_writer.send_raw.call_args_list[1:]], [
            player_codecs.update_stat(STAT_HITPOINTS, 6, 1154),
            social_codecs.game_message("Taste vengeance!"),
            player_codecs.update_stat(STAT_PRAYER, 0, xp // 100),
            player_codecs.update_stat(STAT_HITPOINTS, 25, 1154),
            social_codecs.game_message("Your Redemption prayer heals you."),
        ])
        self.assertEqual(self.player.hp, 6 + 79 // 4)
        self.assertEqual(self.player.stats[STAT_PRAYER], [0, xp])
        self.assertEqual(self.player.regen_clock, 100)
        self.assertEqual(self.player.varps.get_varp(83), 0)
        self.assertEqual(self.player.varps.get_varbit(4103), 0)
        self.assertFalse(state.incoming_hits)

    def start_slayer(self, master="duradel"):
        self.bus = EventBus()
        self.player.ui = InterfaceState(self.bus)
        self.player.varps = Mock(flush_changed=lambda: ())
        self.player.combat = CombatState()
        self.player.slayer = SlayerState()
        profile = MASTERS[master]
        self.master = SimpleNamespace(
            type_id=profile["npc_ids"][0], name=profile["display"], index=1, size=1, dead=False,
            level=self.player.cur_level, cur_x=self.player.cur_x + 1, cur_z=self.player.cur_z, spawn_generation=0,
            defn=SimpleNamespace(ops={1: "Talk-to", 3: "Assignment"}),
        )
        self.world = {1: self.master}
        server = SimpleNamespace(npc_world=self.world, persistence_registry=Mock(),
                                 packet_registry=PacketHandlerRegistry())
        script = SlayerScript()
        script.startup(self.bus, server)
        script.rng = Random(1)
        register_dialog_packets(self.bus, server.packet_registry)
        dispatcher = InteractionDispatcher(None, self.world)
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess({}, dispatcher, self.bus, None, Mock(),
                                         packet_registry=server.packet_registry)
        return self.player.slayer

    def click_master(self, op):
        (opcode, _), payload = client_encoders.opnpc(op, 1)
        self.inputs._handle_client_packet(self.player, opcode, payload)
        process_interaction(self.player, None, self.bus, 1)

    def choose(self, option):
        self.assertTrue(self.player.ui.contains_modal(219))
        (opcode, _), payload = client_encoders.resume_pause_button(219 << 16 | 1, option)
        self.inputs._handle_client_packet(self.player, opcode, payload)

    def test_slayer_master_rechecks_npc_and_task_before_charging_points(self):
        state = self.start_slayer()
        state.points = BLOCK_COST + CANCEL_COST
        state.task = "bats"
        state.remaining = 10
        self.click_master(1)
        self.choose(1)
        self.master.spawn_generation += 1
        self.choose(2)
        self.assertEqual(state.task, "bats")
        self.click_master(1)
        self.choose(1)
        self.world[1] = SimpleNamespace(**vars(self.master))
        self.choose(2)
        self.assertEqual(state.task, "bats")
        self.click_master(3)
        state.task = "birds"
        self.choose(3)
        self.assertEqual(state.points, BLOCK_COST + CANCEL_COST)
        self.assertEqual(state.task, "birds")
        self.click_master(3)
        self.choose(3)
        self.assertEqual(state.blocked, ["birds"])
        self.assertEqual(state.points, CANCEL_COST)
        self.click_master(1)
        self.choose(4)
        self.choose(1)
        self.assertFalse(state.blocked)
        state.task = "bats"
        self.click_master(3)
        self.choose(2)
        self.assertIsNone(state.task)
        self.assertEqual(state.points, 0)

    def test_slayer_difficulty_and_turael_replacement(self):
        state = self.start_slayer("turael")
        self.click_master(1)
        self.choose(3)
        self.choose(2)
        self.assertFalse(state.check_combat)
        state.task, state.remaining, state.streak = "bats", 90, 5
        self.click_master(3)
        self.choose(2)
        self.assertEqual((state.task, state.remaining, state.streak), ("bats", 90, 5))
        self.click_master(1)
        self.choose(1)
        self.choose(1)
        self.assertEqual(state.streak, 0)
        self.assertEqual(state.master, "turael")
        self.assertTrue(state.task)
        self.choose(1)
        self.assertFalse(self.player.ui.modals)

    def test_slayer_master_uses_earned_slayer_and_combat_levels(self):
        self.start_slayer()
        stats = self.player.stats
        threshold = xp_for_level(50) * 100
        stats[STAT_SLAYER] = [99, threshold - 1]
        self.click_master(3)
        self.assertIsNone(self.player.slayer.task)
        self.assertIn(b"Slayer level", self.player.packet_writer.send_raw.call_args.args[1])
        for stat in stats:
            stats[stat] = [99, 0]
        stats[STAT_SLAYER] = [1, threshold]
        self.click_master(3)
        self.assertIsNone(self.player.slayer.task)
        self.assertIn(b"combat level", self.player.packet_writer.send_raw.call_args.args[1])
        for stat in stats:
            if stat != STAT_SLAYER:
                stats[stat] = [1, xp_for_level(99) * 100]
        self.click_master(3)
        self.assertIsNotNone(self.player.slayer.task)
        self.assertEqual(self.player.slayer.master, "duradel")
