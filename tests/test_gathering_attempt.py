from dataclasses import replace
from unittest.mock import Mock, call, patch

from api.combat.combat_commons.types import CombatState
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import init_stats
from content.skills.mining.mining import MiningPlugin
from content.skills.woodcutting.woodcutting import WoodcuttingPlugin
from engine.game.inv import MAX_STACK_SIZE, _get_inv, inv_count
from engine.game.loc_world import LocWorld
from engine.interact.interaction_processor import process_interaction
from engine.interact.interaction_state import InteractionState
from engine.world import current_world
from tests.bank_fixture import BankTestCase


class SceneryAttemptTests(BankTestCase):
    tile = (3204, 3203, 0)

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(current_world(), "zone_updates"))
        self.enterContext(patch.object(current_world(), "xp_modifiers"))
        self.enterContext(patch.object(current_world(), "invisible_levels"))
        current_world().invisible_levels.get.return_value = 0
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))
        self.pet = self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        self.xp = self.enterContext(patch("api.skills.skilling_products.stat_advance"))
        self.server.skill_registry = SkillRegistry()
        self.world = self.server.loc_world = LocWorld(Mock(), {})

    def register(self, plugin, product):
        plugin.startup(self.bus, self.server)
        self.entry = next(row for row in plugin._nodes.values() if row.node.product == product)
        self.world.loc_angles[*self.tile, self.entry.loc_id] = (10, 0)
        self.plugin = plugin

    def start(self, player, tool):
        player.combat = CombatState()
        player.stats = init_stats()
        player.stats[self.plugin.STAT][0] = 99
        player.player_info_state = Mock()
        player.prev_x = player.cur_x = self.tile[0]
        player.prev_z = player.cur_z = self.tile[1] + 1
        _get_inv(player)[0] = (tool, 1)
        info = dict(x=self.tile[0], z=self.tile[1], id=self.entry.loc_id)
        player.interaction = InteractionState(
            "loc", 1, "loc_op1_text", hash(self.plugin.OP_TEXT[0].lower()),
            {"info": info}, target_x=info["x"], target_z=info["z"])

    def tick(self, tick, *players):
        self.server.tick = tick
        self.world.begin_cycle(tick)
        for player in players:
            process_interaction(player, None, self.bus, tick)

    def test_mining_refreshes_on_roll_and_missed_roll_does_not_reopen(self):
        self.register(MiningPlugin(), "clay")
        self.start(self.player, 1275)
        rolls, animations = [], []
        self.player.player_info_state.set_sequence.side_effect = (
            lambda anim, delay: animations.append((self.server.tick, anim)))
        with patch("api.skills.gathering_loc.stat_random",
                   side_effect=lambda *_: rolls.append(self.server.tick)), \
                patch("api.skills.gathering_attempt.mes") as message:
            for tick in range(100, 114):
                self.tick(tick, self.player)
                self.assertEqual(self.player.interaction.swing_started, tick >= 101)
            self.assertEqual(rolls, [103, 106, 109, 112])
            self.assertEqual(animations, [(101, 624), (103, 624), (107, 624), (111, 624)])
            message.assert_called_once_with(self.player, self.plugin.SWING_MSG)

            self.player._delay_ticks = 1
            self.tick(115, self.player)
            self.player._delay_ticks = 0
            self.tick(116, self.player)
            self.assertEqual(animations[-1], (116, 624))
            self.assertEqual(message.call_count, 1)
            self.assertEqual(self.player.action_delay, 119)
            self.tick(119, self.player)
            self.assertEqual(rolls, [103, 106, 109, 112, 119])

    def test_existing_swing_deadline_is_shared_without_starting_a_new_delay(self):
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        self.player.action_delay = 102
        self.player.skill_anim_delay = 103
        with patch("api.skills.gathering_loc.stat_random", return_value=False) as roll:
            self.tick(100, self.player)
            self.tick(101, self.player)
            roll.assert_not_called()
            self.tick(102, self.player)
            roll.assert_called_once()
        self.player.player_info_state.set_sequence.assert_called_once_with(624, 0)
        self.assertEqual(self.player.action_delay, 105)

    def test_live_pick_delay_is_drawn_on_each_active_pass_before_ore_roll(self):
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        rng = self.plugin.rng = Mock()
        rng.random.side_effect = [0.9, 0.0]
        rng.randint.return_value = 1
        self.tick(100, self.player)
        self.assertEqual(self.player.action_delay, 103)
        self.backpack[0] = (11920, 1)  # Upgrade to a dragon pickaxe mid-swing.
        self.tick(103, self.player)
        self.assertEqual(self.player.action_delay, 105)
        self.tick(104, self.player)
        self.player.player_info_state.set_sequence.assert_called_with(7139, 0)
        self.tick(105, self.player)
        self.assertEqual(rng.mock_calls, [
            call.randint(1, 6), call.random(), call.randint(1, 6), call.randint(1, 6), call.random(), call.randint(1, 255)])
        self.assertEqual(inv_count(self.backpack, self.entry.product_id), 1)
        self.assertEqual(self.player.skill_anim_delay, 107)
        self.assertIsNone(self.player.interaction)

    def test_rejected_last_amethyst_keeps_the_shared_yield_for_another_miner(self):
        self.register(MiningPlugin(), "amethyst")
        self.start(self.player, 1275)
        other, _ = self.new_player("Other")
        self.start(other, 1275)
        self.plugin.rng.randint = Mock(return_value=2)
        item = self.entry.product_id
        with patch("api.skills.gathering_loc.stat_random", return_value=True):
            self.tick(100, self.player)
            self.tick(103, self.player, other)
            self.assertEqual(inv_count(self.backpack, item), 1)
            # A stack at its cap rejects the award even with free slots.
            with patch("engine.game.inv._STACKABLE", {item}):
                self.backpack[1] = (item, MAX_STACK_SIZE)
                self.tick(106, self.player)
            self.assertIsNone(self.player.interaction)
            self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.loc_id), (10, 0))
            self.assertEqual(self.backpack[1], (item, MAX_STACK_SIZE))
            self.assertEqual(self.xp.call_count, 1)
            self.assertEqual(self.pet.call_count, 1)
            self.tick(106, other)
        self.assertEqual(inv_count(_get_inv(other), item), 1)
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.depleted_id), (10, 0))
        self.assertFalse(self.plugin._ore_counts)
        self.assertEqual(self.xp.call_count, 2)
        self.assertEqual(self.pet.call_count, 2)

    def test_partial_logs_leave_a_spent_timer_for_the_next_paid_swing(self):
        self.register(WoodcuttingPlugin(), "oak_logs")
        self.start(self.player, 1351)
        self.backpack[2:] = [(385, 1)] * 26
        entry = replace(self.entry, node=replace(self.entry.node, product_count=2, despawn_time=1))
        info = dict(x=self.tile[0], z=self.tile[1])
        self.assertTrue(self.plugin._finish_swing(self.player, info, entry, 101, False))
        self.assertFalse(self.plugin._finish_swing(self.player, info, entry, 102, True))
        self.assertEqual(self.world.live_loc_is(*self.tile, entry.loc_id), (10, 0))
        self.assertIsNone(self.backpack[1])
        self.xp.assert_not_called()
        self.pet.assert_not_called()
        self.backpack[2] = None
        self.assertFalse(self.plugin._finish_swing(self.player, info, entry, 103, True))
        self.assertEqual(self.world.live_loc_is(*self.tile, entry.depleted_id), (10, 0))
        self.assertEqual(inv_count(self.backpack, entry.product_id), 2)
        self.xp.assert_called_once_with(self.player, self.plugin.STAT, entry.node.xp)
        self.pet.assert_called_once_with(self.player, self.server, self.plugin.STAT, entry.product_id)

    def test_trahaearn_shard_is_optional_and_rolls_once_only_after_paid_ore(self):
        self.tile = (3268, 12419, 0)
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        self.plugin.rng.randrange = Mock(return_value=0)
        self.plugin.rng.randint = Mock(return_value=255)
        info = dict(x=self.tile[0], z=self.tile[1])
        self.backpack[1:] = [(385, 1)] * 27
        with patch("engine.game.inv.inv_send") as refresh:
            self.plugin._finish_swing(self.player, info, self.entry, 101, False)
            self.plugin._finish_swing(self.player, info, self.entry, 102, True)
            self.plugin.rng.randrange.assert_not_called()
            refresh.assert_not_called()
            self.backpack[1] = None
            self.plugin._finish_swing(self.player, info, self.entry, 103, True)
            self.assertEqual(inv_count(self.backpack, 23962), 0)
            self.backpack[2:4] = [None, None]
            self.plugin._finish_swing(self.player, info, self.entry, 104, True)
            self.assertEqual(inv_count(self.backpack, 23962), 1)
            self.assertEqual(inv_count(self.backpack, self.entry.product_id), 2)
            self.assertEqual(refresh.call_count, 2)
        self.assertEqual(self.plugin.rng.randrange.call_args_list, [call(65), call(65)])
        self.assertEqual(self.xp.call_count, 2)
        self.assertEqual(self.pet.call_count, 2)

    def test_refresh_failure_cannot_leave_a_paid_rock_live(self):
        self.register(MiningPlugin(), "clay")
        self.start(self.player, 1275)
        info = dict(x=self.tile[0], z=self.tile[1])
        with patch("engine.game.inv.inv_send", side_effect=OSError), self.assertRaises(OSError):
            self.plugin._finish_swing(self.player, info, self.entry, 103, True)
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.depleted_id), (10, 0))
        self.assertEqual(inv_count(self.backpack, self.entry.product_id), 1)
        self.pet.assert_called_once()
        self.xp.assert_called_once()

    def test_tree_arms_at_tick_zero_then_rearms_one_pass_after_each_roll(self):
        self.register(WoodcuttingPlugin(), "oak_logs")
        self.start(self.player, 1351)
        rolls, animations, deadlines = [], [], []
        self.player.player_info_state.set_sequence.side_effect = (
            lambda anim, delay: animations.append((self.server.tick, anim)))
        with patch("api.skills.gathering_loc.stat_random",
                   side_effect=lambda *_: rolls.append(self.server.tick)):
            for tick in range(12):
                self.tick(tick, self.player)
                deadlines.append(self.player.action_delay)
            self.assertEqual(rolls, [3, 7, 11])
            self.assertEqual(animations, [(1, 879), (3, 879), (7, 879), (11, 879)])
            self.assertEqual(deadlines, [3] * 4 + [7] * 4 + [11] * 4)
            self.tick(14, self.player)
            self.assertEqual(self.player.action_delay, 17)
            self.tick(18, self.player)
            self.assertEqual(self.player.action_delay, 21)
            self.assertEqual(rolls, [3, 7, 11])

    def test_clocks_survive_combat_replacement_but_are_not_saved(self):
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        self.tick(100, self.player)
        self.player.combat = CombatState()
        self.assertEqual((self.player.action_delay, self.player.skill_anim_delay), (103, 103))
        for key in ("action_delay", "skill_anim_delay"):
            self.assertFalse(hasattr(self.player.combat, key))
            self.assertNotIn(key, self.player.to_save_dict())

    def test_two_cutters_share_elapsed_ticks_and_only_one_gets_last_log(self):
        self.register(WoodcuttingPlugin(), "oak_logs")
        other, _ = self.new_player("Second")
        for player in (self.player, other):
            self.start(player, 1351)
        with patch("api.skills.gathering_loc.stat_random", return_value=True) as roll:
            self.tick(100, self.player, other)
            roll.assert_not_called()
            # The first active swing is 101. The oak lasts 45 active ticks,
            # so the roll at 143 still pays both cutters and 147 fells it.
            for tick in range(101, 147):
                self.tick(tick, self.player, other)
            self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.loc_id), (10, 0))
            self.tick(147, other, self.player)
        self.assertEqual(roll.call_count, 23)
        self.assertEqual(inv_count(self.backpack, self.entry.product_id), 11)
        self.assertEqual(inv_count(_get_inv(other), self.entry.product_id), 12)
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(other.interaction)
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.depleted_id), (10, 0))
        self.world.process_reverts(162, {})
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.loc_id), (10, 0))
