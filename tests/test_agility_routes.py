import asyncio
from collections import deque
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock

from api.combat.combat_commons.types import CombatState
from api.combat.death.player_death import player_death
from api.player_output.interfaces import InterfaceState
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import STAT_AGILITY, init_stats, xp_for_level
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.movement import clear_route, force_walk, set_route, telejump
from engine.game.player_queue import delay, is_delayed, queue_action
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_route_request_process import PlayerRouteRequestProcess
from engine.routefinder.collision_flags import BLOCK_TILE, WALL_NORTH, WALL_WEST
from net.player_session import PlayerSession
from net import client_encoders, player_codecs, social_codecs
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol import encode_game_click
from tests.fixtures import MapTestCase, loaded_dumps
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@skipUnless(TEST_CACHE, CACHE_REQUIRED)
class AgilityRoutes(MapTestCase):
    def setUp(self):
        super().setUp()
        bus = EventBus()
        server = SimpleNamespace(skill_registry=SkillRegistry())
        self.assertEqual(PluginScan("content.skills.agility").start(bus, server), 1)
        dispatcher = InteractionDispatcher(self.defs, None)
        dispatcher.bus = bus
        dispatcher.loc_world = self.world
        self.inputs = PlayerInputProcess(Mock(), dispatcher, bus, None, Mock())
        self.routes = PlayerRouteRequestProcess(self.map_loader, self.inputs.logout_process)
        self.main = PlayerMainProcess(bus, Mock(), self.map_loader, Mock())
        self.tick = 0

    def player_at(self, x, z):
        self.map_loader.load_area(x, z, 8)
        player = self.player = PlayerSession("climber", 1, None, None, None, Mock(), fully_ready=True,
                                             packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.cur_x, player.cur_z, player.cur_level = x, z, 0
        player._collision_ref = self.map_loader.collision
        player.incoming_packets = deque()
        player.ui = InterfaceState(self.main.bus)
        player.combat = CombatState()
        player.stats = init_stats()
        player.stats[STAT_AGILITY] = [73, xp_for_level(73) * 100]
        store = VarbitStore()
        store.defs.update(loaded_dumps().varbit_defs)
        player.varps = PlayerVarps(store)
        return player

    def send(self, packet):
        opcode, payload = packet
        self.player.incoming_packets.append((opcode[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def click(self, loc, x, z):
        self.assertIsNotNone(self.world.live_loc_is(x, z, self.player.cur_level, loc)[0])
        self.send(client_encoders.oploc(1, loc, x, z))
        self.assertIsNotNone(self.player.interaction)
        return self.player.interaction

    def advance(self, count=1):
        for _ in range(count):
            self.routes.process([self.player])
            asyncio.run(self.main.process(self.player, self.tick))
            self.inputs.logout_process.queue_logout.assert_not_called()
            self.tick += 1
            self.inputs.process(self.player)

    def start_zipline(self):
        player = self.player_at(3301, 3163)
        player.cur_level = 3
        player.agility_stage = 3
        self.assertEqual(self.world.live_loc_is(3302, 3163, 3, 14403), (10, 3))
        self.click(14403, 3302, 3163)
        self.advance()
        self.assertTrue(is_delayed(player))
        return player

    def test_landing_preserves_new_pose_even_when_it_reuses_the_same_sequence(self):
        from engine.game.movement import run_movement
        from engine.game.player_queue import process_queues

        def jump(player):
            player.player_info_state.set_sequence(839)
            yield 2
            player.player_info_state.set_sequence(839)

        self.player_at(3200, 3200)
        player = self.player
        run_movement(player, 2, jump, release_animation=True)
        state = player.player_info_state
        state.prepare_tick()
        state.clear_pending()
        process_queues(player)
        process_queues(player)
        self.assertEqual(state.pending_seq, (839, 0))
        self.assertFalse(is_delayed(player))

    def test_rooftop_energy_pauses_in_transit_and_carries_half_after_success(self):
        for carry in (False, True):
            player = self.start_zipline()
            player.run_energy = 50
            player.rooftop_energy_half = carry
            self.advance(13)
            self.assertEqual(player.run_energy_units, 5000)
            self.advance()
            self.assertEqual(player.run_energy_units, 5222 if carry else 5122)
            self.assertIs(player.rooftop_energy_half, not carry)

    def test_zipline_rewards_once_after_walk_off(self):
        player = self.start_zipline()
        awards = self.reward_tiles(player, 4800)
        self.advance(2)
        self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (3314, 3163, 1))
        self.assertEqual(player.player_info_state.pending_exact_move[5], 300)
        self.advance(11)
        self.assertEqual(player.cur_x, 3315)
        self.assertTrue(is_delayed(player))
        self.assertEqual(awards, [])
        self.advance()
        self.assertFalse(is_delayed(player))
        self.assertEqual(player.agility_stage, 4)
        self.advance(2)
        self.assertEqual(awards, [(3315, 3163)])

    def test_replaced_zipline_cannot_pay_after_the_floor_change(self):
        player = self.start_zipline()
        awards = self.reward_tiles(player, 4800)
        self.advance(2)
        self.assertEqual(player.cur_level, 1)
        self.world.loc_add(3302, 3163, 3, 14403, 10, 3)
        player.run_energy = 50
        self.advance(14)
        self.assertFalse(getattr(player, "rooftop_energy_half", False))
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player.player_info_state.bas_override)
        self.assertEqual(player.agility_stage, 3)
        self.assertEqual(awards, [])

    def test_same_floor_displacement_interrupts_forced_walk_and_restores_bas(self):
        player = self.player_at(2474, 3436)
        awards = self.reward_tiles(player, 750)
        self.click(23145, 2474, 3435)
        self.advance(2)
        self.assertTrue(is_delayed(player))
        player.cur_x += 1
        self.advance(9)
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player.player_info_state.bas_override)
        self.assertEqual(awards, [])

    def test_zipline_interruption_discards_remaining_steps_and_reward(self):
        for elapsed in (2, 0, 1, 12, 13):
            with self.subTest(elapsed=elapsed):
                player = self.start_zipline()
                xp = player.stats[STAT_AGILITY][1]
                self.advance(elapsed)
                telejump(player, 3300, 3163, 3)
                self.advance(14 - elapsed)
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (3300, 3163, 3))
                self.assertEqual(player.stats[STAT_AGILITY][1], xp)
                self.assertEqual(player.agility_stage, 3)

    def test_zipline_loses_protection_without_clearing_other_actions(self):
        for reason in ("route", "death", "logout", "floor", "same tile"):
            with self.subTest(reason=reason):
                player = self.start_zipline()
                self.advance(2)
                xp = player.stats[STAT_AGILITY][1]
                other = Mock()
                queue_action(player, 10, other)
                if reason == "route":
                    set_route(player, 3313, 3163)
                elif reason == "death":
                    player_death(player, player.combat)
                elif reason == "logout":
                    PlayerLogoutProcess({1: player}, Mock()).queue_logout(player)
                elif reason == "floor":
                    player.cur_level = 2
                else:
                    telejump(player, 3314, 3163, 1)
                delay(player, 15)
                self.advance()
                if reason == "floor":
                    player.cur_level = 1
                self.advance(11)
                other.assert_called_once_with(player)
                self.assertEqual(player.stats[STAT_AGILITY][1], xp)
                self.assertEqual(player.agility_stage, 3)
                self.assertTrue(is_delayed(player))
                self.advance(3)
                self.assertFalse(is_delayed(player))

    def test_course_steps_land_before_credit_and_discard_interrupted_landings(self):
        for loc, origin, target, elapsed, duration, end in (
            (14402, (3266, 3166, 3), (3269, 3166), 2, 9, (3284, 3166, 3)),
            (14404, (3318, 3165, 1), (3318, 3166), 4, 9, (3317, 3174, 2)),
            (23138, (2484, 3430, 0), (2484, 3431), 5, 11, (2484, 3437, 0)),
            (23559, (2473, 3423, 1), (2473, 3422), 0, 1, (2473, 3420, 2)),
        ):
            for interrupt in (False, True):
                with self.subTest(loc=loc, interrupt=interrupt):
                    player = self.player_at(*origin[:2])
                    player.cur_level = origin[2]
                    player.agility_stage = 1
                    xp = player.stats[STAT_AGILITY][1]
                    self.click(loc, *target)
                    self.advance(1 + elapsed)
                    self.assertTrue(is_delayed(player))
                    if interrupt:
                        telejump(player, *origin)
                        self.assertFalse(is_delayed(player))
                    self.advance(duration - elapsed)
                    self.assertFalse(is_delayed(player))
                    self.assertEqual((player.cur_x, player.cur_z, player.cur_level),
                                     origin if interrupt else end)
                    self.assertEqual(player.agility_stage, 1 if interrupt else 2)
                    if interrupt:
                        self.assertEqual(player.stats[STAT_AGILITY][1], xp)
                    else:
                        self.assertGreater(player.stats[STAT_AGILITY][1], xp)

    def test_troll_climb_starts_on_first_stationary_tick_east_of_rock(self):
        player = self.player_at(2843, 3691)
        self.assertEqual(self.world.live_loc_is(2843, 3693, 0, 16464), (10, 0))
        self.assertTrue(self.world.collision.get(2843, 3693, 0) & BLOCK_TILE)
        self.assertFalse(self.world.collision.get(2844, 3693, 0) & BLOCK_TILE)
        interaction = self.click(16464, 2843, 3693)
        self.assertEqual((player.target_x, player.target_z), (2844, 3693))
        self.assertEqual(interaction.exact_goal, (2844, 3693))
        self.advance(2)
        self.assertEqual((player.cur_x, player.cur_z), (2844, 3693))
        self.assertIs(player.interaction, interaction)
        self.assertFalse(is_delayed(player))
        self.advance()
        self.assertIsNone(player.interaction)
        self.assertTrue(is_delayed(player))
        self.assertIsNotNone(player.player_info_state.bas_override)
        self.advance(5)
        self.assertEqual((player.cur_x, player.cur_z), (2839, 3693))
        self.assertTrue(is_delayed(player))
        self.advance()
        self.assertEqual((player.cur_x, player.cur_z), (2838, 3693))
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player.player_info_state.bas_override)

    def test_walk_or_changed_placement_cannot_start_climb_on_later_visit(self):
        for reason in ("walk", "rotate"):
            with self.subTest(reason=reason):
                player = self.player_at(2843, 3691)
                self.click(16464, 2843, 3693)
                self.advance()
                if reason == "walk":
                    self.send(encode_game_click(MoveGameClick(2843, 3691, 0)))
                else:
                    self.world.loc_add(2843, 3693, 0, 16464, 10, 1)
                self.advance()
                self.assertIsNone(player.interaction)
                self.send(encode_game_click(MoveGameClick(2844, 3693, 0)))
                self.advance(4)
                self.assertEqual((player.cur_x, player.cur_z), (2844, 3693))
                self.assertFalse(is_delayed(player))
                self.assertIsNone(player.player_info_state.bas_override)

    def test_logout_before_arrival_discards_climb(self):
        player = self.player_at(2843, 3691)
        self.click(16464, 2843, 3693)
        self.advance()
        PlayerLogoutProcess({1: player}, Mock()).queue_logout(player)
        self.assertIsNone(player.interaction)
        self.assertEqual(player.target_x, -1)
        self.assertFalse(getattr(player, "_action_queue", None))

    def test_delayed_climb_checks_current_level_at_dispatch(self):
        player = self.player_at(2843, 3691)
        interaction = self.click(16464, 2843, 3693)
        delay(player, 4)
        self.advance(3)
        self.assertEqual((player.cur_x, player.cur_z), (2844, 3693))
        self.assertIs(player.interaction, interaction)
        player.stats[STAT_AGILITY][0] = 72
        self.advance()
        self.assertIsNone(player.interaction)
        self.assertFalse(is_delayed(player))
        player.packet_writer.send_raw.assert_any_call(*social_codecs.game_message(
            "You need an Agility level of at least 73 to use this obstacle."), context="MESSAGE_GAME")

    def test_gnome_climbs_use_walkable_tiles_beside_walls(self):
        south, north = (2486, 3515), (2489, 3521)
        for loc, rock, origin, start, wall, phase, end in (
            (16534, (2487, 3515), (2486, 3514), south, WALL_NORTH, 3, north),
            (16535, (2489, 3520), (2489, 3522), north, WALL_WEST, 5, south),
        ):
            with self.subTest(loc=loc):
                player = self.player_at(*origin)
                self.assertTrue(self.world.collision.get(*rock, 0) & BLOCK_TILE)
                flags = self.world.collision.get(*start, 0)
                self.assertTrue(flags & wall)
                self.assertFalse(flags & BLOCK_TILE)
                self.assertEqual(self.click(loc, *rock).exact_goal, start)
                self.advance()
                self.assertEqual((player.cur_x, player.cur_z), start)
                self.advance()
                self.assertEqual((player.cur_x, player.cur_z), (2489, 3516))
                self.assertTrue(is_delayed(player))
                self.advance(phase)
                self.assertEqual((player.cur_x, player.cur_z), end)
                self.advance(8 - phase)
                self.assertFalse(is_delayed(player))

    def test_wilderness_rocks_refuse_climbing_up(self):
        player = self.player_at(2951, 3681)
        self.assertEqual(self.click(16545, 2949, 3680).exact_goal, (2950, 3681))
        self.advance(2)
        self.assertEqual((player.cur_x, player.cur_z), (2950, 3681))
        self.assertFalse(is_delayed(player))
        player.packet_writer.send_raw.assert_any_call(
            *social_codecs.game_message("You can't go up that way!"), context="MESSAGE_GAME")

    def test_fence_approach_depends_on_clicked_side(self):
        for origin, start, landing in ((3332, 3331, 3335), (3337, 3338, 3334)):
            with self.subTest(origin=origin):
                player = self.player_at(3240, origin)
                self.assertEqual(self.click(16518, 3240, 3335).exact_goal, (3240, start))
                self.advance()
                self.assertEqual(player.cur_z, start)
                self.advance(5)
                self.assertEqual(player.cur_z, landing)
                self.assertFalse(is_delayed(player))

    def test_adjacent_rocks_use_standard_reach_and_reward_once_on_finish(self):
        player = self.player_at(2900, 3680)
        xp = player.stats[STAT_AGILITY][1]
        self.assertIsNone(self.click(16524, 2901, 3680).exact_goal)
        self.advance()
        self.assertEqual((player.cur_x, player.cur_z), (2903, 3680))
        self.assertTrue(is_delayed(player))
        self.advance()
        self.assertEqual(player.stats[STAT_AGILITY][1], xp)
        self.advance()
        self.assertFalse(is_delayed(player))
        self.assertEqual(player.stats[STAT_AGILITY][1], xp + 800)
        self.advance()
        self.assertEqual(player.stats[STAT_AGILITY][1], xp + 800)

    def test_draynor_balance_turns_only_on_the_last_step(self):
        player = self.player_at(3089, 3265)
        player.cur_level = 3
        player.running = True
        xp = player.stats[STAT_AGILITY][1]
        self.assertEqual(self.click(11430, 3089, 3264).exact_goal, (3089, 3265))
        self.advance()
        self.assertTrue(is_delayed(player))
        for tile in ((3089, 3264), (3089, 3263), (3089, 3262), (3088, 3261)):
            self.advance()
            self.assertEqual((player.cur_x, player.cur_z), tile)
            self.assertTrue(player.running)
            self.assertEqual(player.player_info_state.bas_override[2], 756)
        self.assertFalse(player.force_walk_only)
        self.advance()
        self.assertIsNone(player.player_info_state.bas_override)
        self.assertEqual(player.stats[STAT_AGILITY][1], xp + 700)

    def test_client_route_replacing_forced_walk_restores_normal_steps(self):
        player = self.player_at(2843, 3691)
        force_walk(player, 2843, 3693)
        self.assertTrue(player.force_walk_only)
        self.send(encode_game_click(MoveGameClick(2844, 3693, 0)))
        self.assertFalse(player.force_walk_only)
        self.advance(2)
        self.assertEqual((player.cur_x, player.cur_z), (2844, 3693))

    def reward_tiles(self, player, centi_xp):
        level, xp = player.stats[STAT_AGILITY]
        reward = player_codecs.update_stat(STAT_AGILITY, level, (xp + centi_xp) // 100)
        tiles = []

        def record_packet(*packet, **kwargs):
            if packet == reward:
                tiles.append((player.cur_x, player.cur_z))

        player.packet_writer.send_raw.side_effect = record_packet
        return tiles

    def test_yanille_crossing_uses_start_side_and_rewards_only_at_destination(self):
        for start, end, entrance, ready, walk in (
            (9512, 9520, 753, 757, 756),
            (9520, 9512, 752, 755, 754),
        ):
            for ledge in (9513, 9519):
                with self.subTest(start=start, ledge=ledge):
                    player = self.player_at(2580, start)
                    player.running = True
                    xp = player.stats[STAT_AGILITY][1]
                    awards = self.reward_tiles(player, 2200)
                    self.assertEqual(self.world.live_loc_is(2580, ledge, 0, 23548), (22, 2))
                    self.assertEqual(self.click(23548, 2580, ledge).exact_goal, (2580, start))
                    self.advance()
                    state = player.player_info_state
                    self.assertEqual(state.pending_seq, (entrance, 0))
                    self.assertEqual(player.cur_z, start)
                    step = 1 if end > start else -1
                    for z in range(start + step, end, step):
                        self.advance()
                        self.assertEqual(player.cur_z, z)
                        self.assertTrue(player.running)
                        self.assertTrue(is_delayed(player))
                        self.assertEqual(state.bas_override, {
                            0: ready, 1: ready, 2: walk, 3: walk, 4: walk, 5: walk, 6: -1,
                        })
                        self.assertEqual(player.stats[STAT_AGILITY][1], xp)
                    self.advance()
                    self.assertEqual((player.cur_x, player.cur_z), (2580, end))
                    self.assertTrue(player.running)
                    self.assertFalse(is_delayed(player))
                    self.assertFalse(player.force_walk_only)
                    self.assertIsNone(state.bas_override)
                    self.assertEqual(awards, [(2580, end)])
                    self.advance(2)
                    self.assertEqual(player.stats[STAT_AGILITY][1], xp + 2200)

    def test_yanille_blocked_approach_does_not_launch_crossing(self):
        player = self.player_at(2580, 9511)
        xp = player.stats[STAT_AGILITY][1]
        self.world.collision.add(2580, 9512, 0, BLOCK_TILE)
        self.click(23548, 2580, 9519)
        self.advance(10)
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.player_info_state.pending_seq)
        self.assertIsNone(player.player_info_state.bas_override)
        self.assertEqual(player.stats[STAT_AGILITY][1], xp)

    def test_interrupted_yanille_crossing_does_not_resume_or_pay(self):
        for reason in ("stop", "replace", "death", "logout"):
            for elapsed in (1, 4):
                with self.subTest(reason=reason, elapsed=elapsed):
                    player = self.player_at(2580, 9512)
                    xp = player.stats[STAT_AGILITY][1]
                    self.click(23548, 2580, 9513)
                    self.advance(elapsed)
                    self.assertTrue(is_delayed(player))
                    expected = player.cur_x, player.cur_z
                    if reason == "stop":
                        clear_route(player)
                    elif reason == "replace":
                        expected = 2580, player.cur_z - 1
                        set_route(player, *expected)
                    elif reason == "death":
                        player_death(player, player.combat)
                    else:
                        PlayerLogoutProcess({1: player}, Mock()).queue_logout(player)
                    self.assertFalse(player.force_walk_only)
                    self.assertFalse(is_delayed(player))
                    self.assertIsNone(player.player_info_state.bas_override)
                    self.advance(10)
                    self.assertEqual((player.cur_x, player.cur_z), expected)
                    self.assertFalse(is_delayed(player))
                    self.assertEqual(player.stats[STAT_AGILITY][1], xp)

    def test_gnome_log_and_rope_require_both_arrival_and_course_duration(self):
        for loc, plane, origin, target, end, stage in (
            (23145, 0, (2474, 3436), (2474, 3435), (2474, 3429), 0),
            (23557, 2, (2477, 3420), (2478, 3420), (2483, 3420), 3),
        ):
            with self.subTest(loc=loc):
                player = self.player_at(*origin)
                player.cur_level = plane
                player.agility_stage = stage
                awards = self.reward_tiles(player, 750)
                self.click(loc, *target)
                self.advance(2)
                self.assertEqual(player.player_info_state.bas_override[2], 762)
                self.advance(5)
                self.assertTrue(is_delayed(player))
                self.assertEqual(player.agility_stage, stage)
                self.assertEqual(awards, [])
                self.advance()
                self.assertEqual((player.cur_x, player.cur_z), end)
                self.assertIsNone(player.player_info_state.bas_override)
                self.assertFalse(is_delayed(player))
                self.assertEqual(player.agility_stage, stage + 1)
                self.assertEqual(awards, [end])

    def test_rellekka_bridge_routes_to_the_correct_end_before_crossing(self):
        for origin, loc, target, start, end, walk in (
            (2594, 4615, 2596, 2595, 2598, 756),
            (2599, 4616, 2598, 2598, 2595, 754),
        ):
            with self.subTest(loc=loc):
                player = self.player_at(origin, 3608)
                self.assertEqual(self.click(loc, target, 3608).exact_goal, (start, 3608))
                self.advance()
                self.assertEqual(player.cur_x, start)
                self.advance(2)
                self.assertTrue(is_delayed(player))
                self.assertEqual(player.player_info_state.bas_override[2], walk)
                self.advance(5)
                self.assertEqual((player.cur_x, player.cur_z), (end, 3608))
                self.assertFalse(is_delayed(player))
                self.assertIsNone(player.player_info_state.bas_override)

    def test_stopping_at_bridge_pause_prevents_last_step(self):
        player = self.player_at(2595, 3608)
        self.click(4615, 2596, 3608)
        self.advance(3)
        self.assertEqual(player.cur_x, 2597)
        clear_route(player)
        self.advance(5)
        self.assertEqual(player.cur_x, 2597)
        self.assertIsNone(player.player_info_state.bas_override)
        self.assertFalse(is_delayed(player))

    def test_floor_change_aborts_crossing_without_releasing_another_delay(self):
        player = self.player_at(2580, 9512)
        previous = {2: 762}
        player.player_info_state.set_bas_override(previous)
        xp = player.stats[STAT_AGILITY][1]
        self.click(23548, 2580, 9513)
        self.advance(2)
        delay(player, 3)
        player.cur_level = 1
        self.advance()
        self.assertIs(player.player_info_state.bas_override, previous)
        self.assertTrue(is_delayed(player))
        self.assertFalse(player.force_walk_only)
        self.advance(8)
        self.assertFalse(is_delayed(player))
        self.assertEqual(player.cur_z, 9513)
        self.assertEqual(player.stats[STAT_AGILITY][1], xp)

    def test_gnome_rope_replacement_after_arrival_cancels_pending_finish(self):
        player = self.player_at(2477, 3420)
        player.cur_level = 2
        player.agility_stage = 3
        awards = self.reward_tiles(player, 750)
        self.click(23557, 2478, 3420)
        self.advance(7)
        self.assertEqual((player.cur_x, player.cur_z), (2483, 3420))
        self.assertTrue(is_delayed(player))
        replacement = {2: 755}
        player.player_info_state.set_bas_override(replacement)
        clear_route(player)
        self.advance(2)
        self.assertFalse(is_delayed(player))
        self.assertIs(player.player_info_state.bas_override, replacement)
        self.assertEqual(player.agility_stage, 3)
        self.assertEqual(awards, [])
