from unittest.mock import Mock, call, patch

from api.combat.combat_commons.types import CombatState
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import init_stats
from content.skills.mining.mining import MiningPlugin
from content.skills.woodcutting.woodcutting import WoodcuttingPlugin
from engine.game.inv import _get_inv, inv_count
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
        self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        self.enterContext(patch("api.skills.gathering_loc.stat_advance"))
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
        player.prev_x = player.cur_x = 3204
        player.prev_z = player.cur_z = 3204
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

    def test_exact_roll_defers_animation_and_missed_roll_restarts(self):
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
                self.assertIsNone(self.player.interaction.action_state)
            self.assertEqual(rolls, [103, 106, 109, 112])
            self.assertEqual(animations, [(100, 624), (104, 624), (108, 624), (113, 624)])
            message.assert_called_once_with(self.player, self.plugin.SWING_MSG)

            self.player._delay_ticks = 1
            self.tick(115, self.player)
            self.player._delay_ticks = 0
            self.tick(116, self.player)
            self.assertEqual(animations[-1], (116, 624))
            self.assertEqual(message.call_count, 2)
            self.assertEqual(self.player.combat.action_delay, 119)
            self.tick(119, self.player)
            self.assertEqual(rolls, [103, 106, 109, 112, 119])

    def test_existing_swing_deadline_is_shared_without_starting_a_new_delay(self):
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        self.player.combat.action_delay = 102
        self.player.combat.skill_anim_delay = 103
        with patch("api.skills.gathering_loc.stat_random", return_value=False) as roll:
            self.tick(100, self.player)
            self.tick(101, self.player)
            roll.assert_not_called()
            self.tick(102, self.player)
            roll.assert_called_once()
        self.player.player_info_state.set_sequence.assert_not_called()
        self.assertEqual(self.player.combat.action_delay, 105)

    def test_live_pick_speed_is_drawn_after_roll_and_before_depletion(self):
        self.register(MiningPlugin(), "coal")
        self.start(self.player, 1275)
        rng = self.plugin.rng = Mock()
        rng.random.side_effect = [0.9, 0.0]
        rng.randint.return_value = 1
        self.tick(100, self.player)
        self.assertEqual(self.player.combat.action_delay, 103)
        self.backpack[0] = (11920, 1)  # Upgrade to a dragon pickaxe mid-swing.
        self.tick(103, self.player)
        self.assertEqual(self.player.combat.action_delay, 105)
        self.tick(104, self.player)
        self.player.player_info_state.set_sequence.assert_called_with(7139, 0)
        self.tick(105, self.player)
        self.assertEqual(rng.mock_calls, [
            call.random(), call.randint(1, 6), call.random(), call.randint(1, 6), call.randint(1, 255)])
        self.assertEqual(inv_count(self.backpack, self.entry.product_id), 1)
        self.assertEqual(self.player.combat.skill_anim_delay, 0)
        self.assertIsNone(self.player.interaction)

    def test_two_cutters_share_elapsed_ticks_and_only_one_gets_last_log(self):
        self.register(WoodcuttingPlugin(), "oak_logs")
        other, _ = self.new_player("Second")
        for player in (self.player, other):
            self.start(player, 1351)
        with patch("api.skills.gathering_loc.stat_random", return_value=True) as roll:
            self.tick(100, self.player, other)
            roll.assert_not_called()
            # The first active swing is 101. The oak lasts 45 active ticks,
            # so the roll at 145 still pays both cutters and 148 fells it.
            for tick in range(101, 148):
                self.tick(tick, self.player, other)
            self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.loc_id), (10, 0))
            self.tick(148, other, self.player)
        self.assertEqual(roll.call_count, 31)
        self.assertEqual(inv_count(self.backpack, self.entry.product_id), 15)
        self.assertEqual(inv_count(_get_inv(other), self.entry.product_id), 16)
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(other.interaction)
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.depleted_id), (10, 0))
        self.world.process_reverts(163, {})
        self.assertEqual(self.world.live_loc_is(*self.tile, self.entry.loc_id), (10, 0))
