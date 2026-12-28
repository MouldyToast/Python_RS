from collections import deque
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from api.combat.combat_commons.types import CombatState
from api.inv_plugin.held_op_script import HeldOpScript
from api.player_output.interfaces import InterfaceState
from api.skills.gathering_tools import ResolvedTool
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import STAT_AGILITY, STAT_STRENGTH
from content.skills.fishing.fishing import CATCH_QUEUE, FishingPlugin, _RFish, _RMethod, _SpotNode
from engine.events.event_bus import EventBus
from engine.game.inv import MAX_STACK_SIZE, _get_inv, inv_count
from engine.game.movement import force_walk
from engine.game.player_queue import delay, has_action
from engine.game.teleport import standard_teleport
from engine.game_cycle import GameCycle
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net.player_session import PlayerSession
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt


class FishingActionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bus = EventBus()
        self.player = self.new_player()
        self.inv = _get_inv(self.player)
        self.inv[0], self.inv[1], self.inv[2] = (1, 1), (2, 1), (3, 10)
        self.player.action_delay = 100
        self.player.skill_anim_delay = 101

        self.spot = SimpleNamespace(
            index=1, type_id=42, spawn_generation=0, name="Fishing spot", size=1,
            dead=False, level=0, cur_x=3201, cur_z=3200,
            defn=SimpleNamespace(ops={1: "Net", 3: "Bait"}),
        )
        self.spots = {1: self.spot}
        npc_world = Mock(get=self.spots.get)
        self.plugin = plugin = FishingPlugin()
        plugin.registry = SkillRegistry()
        plugin._verb_binds = {(1, "net"), (3, "bait")}
        net = _RMethod(
            (_RFish(4, "shrimp", 1, 10, 1, 1, False, 0, 0),),
            (ResolvedTool(1, 1, 621),), (), 1, "net", "net", "Cast net.", "", False,
        )
        bait = _RMethod(
            (_RFish(5, "sardine", 1, 20, 1, 1, False, 0, 0),),
            (ResolvedTool(2, 1, 622),), (3,), 1, "bait", "rod", "Cast line.", "No bait.", False,
        )
        self.methods = {1: net, 3: bait}
        plugin.registry.register_table(
            plugin.STAT, "npc", {42: _SpotNode(self.methods)},
            source=__name__, plugin=plugin,
        )
        dispatcher = InteractionDispatcher(SimpleNamespace(), npc_world)
        dispatcher.bus = self.bus
        self.players = {1: self.player}
        self.logout = PlayerLogoutProcess(self.players, Mock())
        player_input = PlayerInputProcess(
            Mock(), dispatcher, self.bus, None, self.logout,
        )
        player_main = PlayerMainProcess(
            self.bus, Mock(), Mock(find_path=lambda *args, **kw: ()), Mock(),
        )
        self.cycle = GameCycle(
            npc_world, Mock(), self.logout, player_input, player_main,
            Mock(process=AsyncMock()), self.players,
        )
        plugin.server = self.cycle
        plugin._register_hooks(self.bus, plugin.server)
        self.rolls = []
        self.animations = []
        self.messages = []
        self.roll = self.start_patch(
            "stat_random", side_effect=self.record_roll,
        )
        self.start_patch("api.skills.gathering_attempt._play_player_anim", side_effect=lambda _s, _st, anim, **_:
                         self.animations.append((self.cycle.tick, anim)))
        self.start_patch("mes", side_effect=lambda _s, message: self.messages.append(message))
        self.xp = self.start_patch("api.skills.skilling_products.stat_advance")
        self.refresh = self.start_patch("engine.game.inv.inv_send")
        self.start_patch("_synth_sound")
        self.start_patch("engine.game.inv._stackable_ids", return_value={3})
        self.pet = self.start_patch("content.pets.pet.try_skilling_pet")

    def start_patch(self, name, **kwargs):
        if "." not in name:
            name = "content.skills.fishing.fishing." + name
        patcher = patch(name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    @staticmethod
    def new_player():
        player = PlayerSession(
            "angler", 1, None, None, None, Mock(),
            player_info_state=Mock(), packet_writer=Mock(),
            fully_ready=True,
        )
        player.cur_x, player.cur_z, player.cur_level = 3200, 3200, 0
        player.incoming_packets = deque()
        player.combat = CombatState()
        player.stats = {FishingPlugin.STAT: (1, 0)}
        player.varps = Mock(flush_changed=lambda: ())
        # Fully ready players have interface state initialized during login.
        player.ui = InterfaceState()
        player.ui.set_top_level(161)
        player.music_mode = 1
        player.multiway_active = False
        return player

    def record_roll(self, *_):
        self.rolls.append(self.cycle.tick)
        return True

    def click_spot(self, op=1):
        payload = JagBuf()
        if op == 1:
            payload.p1_alt3(0)
            payload.p2_alt3(self.spot.index)
            payload.p1_alt1(0)
            prot = ClientProt.OPNPC1_V2
        else:
            payload.p1_alt1(0)
            payload.p1_alt3(0)
            payload.p2_alt3(self.spot.index)
            prot = ClientProt.OPNPC3_V2
        self.player.incoming_packets.append((prot[0], bytes(payload.data[:payload.pos])))

    async def advance(self, until):
        while self.cycle.tick < until:
            await self.cycle.run_cycle()

    async def test_operation_hands_off_to_weak_queue_and_refreshes_only_on_rolls(self):
        self.click_spot()
        await self.advance(1)
        self.assertIsNone(self.player.interaction)
        self.assertTrue(has_action(self.player, CATCH_QUEUE))
        with patch.object(self.plugin, "dispatch", wraps=self.plugin.dispatch) as dispatch:
            await self.advance(22)
            dispatch.assert_not_called()

        self.assertEqual(self.rolls, [5, 9, 13, 17, 21])
        self.assertEqual(self.animations, [(t, 621) for t in (0, 5, 9, 13, 17, 21)])
        self.assertEqual(self.messages.count("Cast net."), 1)
        self.assertEqual(inv_count(self.inv, 4), 5)
        self.assertEqual(self.player.action_delay, 100)
        self.assertEqual(self.player.skill_anim_delay, 25)

    async def test_fast_bait_uses_live_choice_and_skips_early_animation(self):
        self.methods[3] = replace(self.methods[3], bait=(7, 3), fast_bait=7)
        self.inv[3] = (7, 1)
        self.plugin.rng = Mock()
        self.plugin.rng.randrange.return_value = 0
        self.click_spot(3)
        await self.advance(12)
        self.assertEqual(self.rolls, [4, 7, 11])
        self.assertEqual(self.animations, [(0, 622), (4, 622), (11, 622)])
        self.assertEqual(self.plugin.rng.randrange.call_count, 2)
        self.assertEqual(inv_count(self.inv, 7), 0)
        self.assertEqual(inv_count(self.inv, 3), 8)
        self.assertEqual([c.args[-1] for c in self.xp.call_args_list], [20 * 0.66, 20, 20])

    async def test_spot_and_gear_are_rechecked_only_when_due(self):
        self.click_spot(3)
        await self.advance(1)
        self.spot.cur_x = 3205
        self.inv[1] = None
        await self.advance(5)
        self.spot.cur_x = 3201
        self.inv[1] = (2, 1)
        await self.advance(6)
        self.assertEqual(self.rolls, [5])

    async def test_invalid_opening_is_verbose_and_does_not_queue(self):
        self.inv[1] = None
        self.click_spot(3)
        await self.advance(6)
        self.assertIn("You need a rod", self.messages[-1])
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertEqual(self.animations, [])

    async def test_switching_method_on_the_due_tick_starts_a_fresh_cast(self):
        self.click_spot()
        await self.advance(5)
        self.click_spot(3)
        await self.advance(11)

        self.assertEqual(self.rolls, [10])
        self.assertEqual(self.animations, [(0, 621), (5, 622), (10, 622)])
        self.assertEqual(inv_count(self.inv, 3), 9)
        self.assertEqual(inv_count(self.inv, 4), 0)
        self.assertEqual(inv_count(self.inv, 5), 1)

    async def test_delay_holds_due_roll_without_restarting_or_catching_up(self):
        self.click_spot(3)
        await self.advance(5)
        delay(self.player, 8)
        await self.advance(12)
        self.assertTrue(has_action(self.player, CATCH_QUEUE))
        self.assertEqual(self.rolls, [])
        self.assertEqual(inv_count(self.inv, 3), 10)
        self.assertEqual(self.animations, [(0, 622)])
        await self.advance(18)
        self.assertEqual(self.rolls, [12, 16])
        self.assertEqual(inv_count(self.inv, 3), 8)
        self.assertEqual(self.messages.count("Cast line."), 1)

    async def test_approach_starting_delay_cannot_dispatch_again_after_movement(self):
        self.spot.cur_x = 3203
        self.spot.defn.ops[1] = "Attack"
        calls = []

        def approach(session, interaction, tick, **_):
            calls.append(tick)
            if len(calls) == 1:
                interaction.set_ap_range(4)
                delay(session, 2)

        self.bus.subscribe("npc_op1", self.spot.type_id, approach)
        self.click_spot()
        await self.advance(2)
        self.assertEqual(calls, [0])
        await self.advance(3)
        self.assertEqual(calls, [0, 2])
        self.assertIsNone(self.player.interaction)

    async def test_handler_replacement_keeps_its_route_until_next_tick(self):
        def replace(session, **_):
            self.click_spot(3)
            self.cycle.input_process.process(session)

        self.bus.subscribe("npc_op1", self.spot.type_id, replace)
        self.click_spot()
        await self.advance(1)
        self.assertEqual(self.player.interaction.op, 3)
        self.assertEqual(self.player.target_x, self.spot.cur_x)
        self.assertEqual(self.animations, [])
        await self.advance(2)
        self.assertEqual(self.animations, [(1, 622)])

    async def test_losing_the_rod_before_the_roll_preserves_bait(self):
        self.click_spot(3)
        await self.advance(5)
        self.inv[1] = None
        await self.assert_cast_stopped()
        self.assertEqual(self.messages, ["Cast line."])

    async def test_walk_packet_cancels_before_due_roll(self):
        self.click_spot(3)
        await self.advance(5)
        payload = JagBuf()
        payload.p2(3204)
        payload.p2_alt3(3200)
        payload.p1_alt1(0)
        self.player.incoming_packets.append((
            ClientProt.MOVE_GAMECLICK[0], bytes(payload.data[:payload.pos]),
        ))
        await self.assert_cast_stopped()

    async def test_departing_teleport_and_forced_route_cancel_immediately(self):
        self.click_spot(3)
        await self.advance(5)
        self.assertTrue(standard_teleport(self.player, 3204, 3200, delay=3))
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertIsNone(self.player.interaction)
        await self.advance(9)

        self.player.cur_x = 3200
        self.click_spot(3)
        await self.advance(14)
        force_walk(self.player, 3204, 3200)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertIsNone(self.player.interaction)
        await self.advance(18)
        self.assertEqual(self.rolls, [])
        self.assertEqual(self.xp.call_count, 0)
        self.assertEqual(inv_count(self.inv, 3), 10)

    async def test_inventory_action_cancels_before_due_roll(self):
        self.click_spot(3)
        await self.advance(5)
        eat = Mock()
        self.bus.subscribe("held_op1", 3, eat)
        ctx = SimpleNamespace(server=SimpleNamespace(bus=self.bus))
        self.player.ui.open_overlay(149, 161, 79)
        combat = SimpleNamespace(equip_ctx=ctx)
        HeldOpScript().startup(self.bus, SimpleNamespace(combat_system=combat))
        payload = JagBuf()
        payload.p4(149 << 16)
        payload.p2(2)
        payload.p2(3)
        payload.p1(2)
        self.player.incoming_packets.append((
            ClientProt.IF_BUTTONX[0], bytes(payload.data[:payload.pos]),
        ))
        await self.assert_cast_stopped()
        eat.assert_called_once()

    async def test_moving_live_spot_stays_eligible_within_reach(self):
        self.click_spot(3)
        await self.advance(5)
        self.spot.cur_x, self.spot.cur_z = 3200, 3201
        await self.advance(6)
        self.assertEqual(self.rolls, [5])
        self.assertEqual(inv_count(self.inv, 3), 9)
        self.assertTrue(has_action(self.player, CATCH_QUEUE))

    async def test_slot_replaced_during_approach_cannot_dispatch(self):
        self.spot.cur_x += 2
        self.click_spot()

        def replace_spot(session, loader):
            session.cur_x = self.spot.cur_x - 1
            self.spots[1] = SimpleNamespace(**vars(self.spot))

        with patch("engine.interact.interaction_processor.process_movement", replace_spot), \
                patch.object(EventBus, "publish", wraps=self.bus.publish) as publish:
            await self.advance(1)
        self.assertFalse(any(c.args[0] == "npc_op1_text" for c in publish.call_args_list))
        self.assertIsNone(self.player.interaction)
        self.assertEqual((self.player.target_x, self.player.target_z), (-1, -1))
        self.assertEqual(self.animations, [])

    async def test_same_spot_respawn_cancels_before_due_roll(self):
        self.click_spot(3)
        await self.advance(5)
        self.spot.spawn_generation += 1
        with patch.object(EventBus, "publish", wraps=self.bus.publish) as publish:
            await self.assert_cast_stopped()
        self.assertFalse(any(c.args[0] == "npc_op3_text" for c in publish.call_args_list))
        self.assertEqual((self.player.target_x, self.player.target_z), (-1, -1))
        self.player.player_info_state.set_face_entity.assert_called_with(-1)

    async def test_npc_replacement_and_lost_reach_cancel_before_due_roll(self):
        self.click_spot(3)
        await self.advance(5)
        self.spots[1] = SimpleNamespace(**vars(self.spot))
        await self.assert_cast_stopped()

        self.spots[1] = self.spot
        self.click_spot(3)
        await self.advance(13)
        self.spot.cur_x = 3203
        await self.advance(18)

        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.rolls, [])
        self.assertEqual(inv_count(self.inv, 3), 10)

    async def test_last_bait_is_spent_only_on_a_catch(self):
        self.inv[2] = (3, 1)
        self.roll.side_effect = [False, True]
        self.click_spot(3)
        await self.advance(6)
        self.assertEqual(inv_count(self.inv, 3), 1)
        await self.advance(16)

        self.assertEqual(self.roll.call_count, 2)
        self.assertEqual(inv_count(self.inv, 3), 0)
        self.assertEqual(inv_count(self.inv, 5), 1)
        self.assertEqual(self.messages, ["Cast line.", "You catch a sardine."])
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertIsNone(self.player.interaction)

    async def test_capped_and_partial_catches_preserve_bait_and_all_rewards(self):
        self.player.stats[self.plugin.STAT] = (10, 0)
        fish = replace(self.methods[3].fish[0], str_agi_xp=5)
        self.methods[3] = replace(self.methods[3], fish=(fish,), count_scaling=True)
        secondary = self.start_patch("stat_advance")
        with patch("engine.game.inv._stackable_ids", return_value={3, 5}):
            self.inv[3] = (5, MAX_STACK_SIZE)
            self.click_spot(3)
            await self.advance(6)
            self.assertEqual(self.inv[2], (3, 10))
            self.inv[3] = (5, MAX_STACK_SIZE - 2)
            await self.advance(10)
            self.assertEqual(self.inv[2:4], [(3, 10), (5, MAX_STACK_SIZE - 2)])
            self.assertEqual(self.messages, ["Cast line."])
            self.xp.assert_not_called()
            secondary.assert_not_called()
            self.pet.assert_not_called()
            self.refresh.assert_not_called()
            self.inv[3] = (5, MAX_STACK_SIZE - 3)
            await self.advance(14)
        self.assertEqual(self.rolls, [5, 9, 13])
        self.assertEqual(self.inv[2:4], [(3, 9), (5, MAX_STACK_SIZE)])
        self.xp.assert_called_once_with(self.player, self.plugin.STAT, 20)
        self.assertEqual(secondary.call_args_list, [call(self.player, STAT_AGILITY, 5),
                                                   call(self.player, STAT_STRENGTH, 5)])
        self.pet.assert_called_once_with(self.player, self.cycle, self.plugin.STAT, 5)
        self.refresh.assert_called_once_with(self.player, self.inv)

    async def test_bait_lost_during_roll_cannot_pay_a_free_fish(self):
        def lose_bait(*_):
            self.inv[2] = None
            return True

        self.roll.side_effect = lose_bait
        self.click_spot(3)
        await self.advance(10)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertEqual(inv_count(self.inv, 5), 0)
        self.xp.assert_not_called()
        self.pet.assert_not_called()
        self.refresh.assert_not_called()

    async def test_full_inventory_stops_the_cast(self):
        self.click_spot(3)
        await self.advance(5)
        self.inv[3:] = [(6, 1)] * (len(self.inv) - 3)
        await self.assert_cast_stopped()
        self.assertEqual(self.messages, ["Cast line."])

    async def test_interrupt_inside_award_cannot_restart_cast(self):
        from api.player_output.ui_api import if_close

        self.xp.side_effect = lambda player, *_: if_close(player)
        self.click_spot(3)
        await self.advance(12)
        self.assertEqual(self.rolls, [5])
        self.assertFalse(has_action(self.player, CATCH_QUEUE))

    async def test_death_clears_pending_catch(self):
        from api.combat.death.player_death import player_death

        self.click_spot(3)
        await self.advance(5)
        player_death(self.player, self.player.combat)
        await self.assert_cast_stopped()

    async def test_overlay_close_preserves_due_catch_until_an_action_replaces_it(self):
        from api.player_output.ui_api import if_close
        from api.skills import production_task

        self.click_spot(3)
        await self.advance(5)
        if_close(self.player, self.bus, from_overlay=True)
        await self.advance(6)
        self.assertEqual(self.rolls, [5])
        self.assertTrue(has_action(self.player, CATCH_QUEUE))
        production_task.start_stationary(self.player, "lay", 10, self.fail)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        if_close(self.player, self.bus, from_overlay=True)
        self.assertIsNone(self.player.lay)
        await self.advance(12)
        self.assertEqual(self.rolls, [5])

    async def test_ordinary_close_and_task_start_cancel_before_roll(self):
        from api.player_output.ui_api import if_close
        from api.skills import production_task

        self.click_spot(3)
        await self.advance(5)
        if_close(self.player)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.click_spot(3)
        await self.advance(10)
        production_task.start(self.player, "cooking_task", step=self.fail, cycle=1)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        await self.advance(16)
        self.assertEqual(self.rolls, [])

    async def test_disconnected_cast_cannot_reward_the_replacement_session(self):
        self.click_spot(3)
        await self.advance(5)
        self.logout.queue_logout(self.player)
        self.players[1] = self.new_player()
        await self.advance(9)

        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertIsNone(self.players[1].interaction)
        self.assertEqual(self.rolls, [])
        self.assertEqual(inv_count(self.inv, 3), 10)

    async def assert_cast_stopped(self):
        await self.advance(8)
        self.assertFalse(has_action(self.player, CATCH_QUEUE))
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.rolls, [])
        self.assertEqual(self.animations, [(0, 622)])
        self.xp.assert_not_called()
        self.assertEqual(inv_count(self.inv, 3), 10)
