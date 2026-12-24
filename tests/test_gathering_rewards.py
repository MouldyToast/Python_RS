from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import STAT_THIEVING, STAT_WOODCUTTING, init_stats
from content.skills.farming import farming_defs as fd
from content.skills.farming.farming import FarmingPlugin, FarmSpot
from content.skills.thieving.thieving import ThievingPickpocketPlugin, ThievingStallsPlugin
from engine.game.inv import MAX_STACK_SIZE, inv_count
from engine.interact.interaction_state import InteractionState
from tests.bank_fixture import BankTestCase


class GatheringRewardTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.player.stats = init_stats()
        self.player.combat = CombatState()
        self.player.player_info_state = Mock()
        self.server.tick = 100
        self.server.skill_registry = SkillRegistry()
        self.xp = self.enterContext(patch("api.skills.skilling_products.stat_advance"))
        self.pet = self.enterContext(patch("content.pets.pet.try_skilling_pet"))
        self.refresh = self.enterContext(patch("engine.game.inv.inv_send"))
        self.enterContext(patch("engine.game.inv._STACKABLE", {995, 556}))

    def farm(self, name):
        plugin = FarmingPlugin()
        plugin.server = self.server
        plugin._begin = Mock(return_value=False)
        plugin._products[name] = 556
        crop = next(c for c in fd.CROPS if c.name == name)
        patch_def = next(p for p in fd.PATCHES if p.type == crop.type)
        return plugin, FarmSpot(patch_def, crop, crop.grown, lives=1)

    def test_capped_produce_keeps_lives_and_fruit_until_a_complete_pick(self):
        for name in ("potato", "apple", "redberry"):
            with self.subTest(crop=name):
                plugin, spot = self.farm(name)
                plugin._lose_life = Mock(return_value=True)
                crop = spot.crop
                self.backpack[0] = (556, MAX_STACK_SIZE)
                plugin._harvest(self.player, spot, None)
                self.assertEqual((spot.v, spot.t, spot.lives), (crop.grown, -1, 1))
                plugin._lose_life.assert_not_called()
                self.xp.assert_not_called()
                self.pet.assert_not_called()
                self.refresh.assert_not_called()
                self.backpack[0] = (556, MAX_STACK_SIZE - 1)
                plugin._harvest(self.player, spot, None)
                self.assertEqual(self.backpack[0], (556, MAX_STACK_SIZE))
                if name == "potato":
                    self.assertTrue(spot.is_clear())
                    self.pet.assert_called_once_with(self.player, self.server, plugin.STAT, crop.pet_key)
                else:
                    self.pet.assert_not_called()
                    self.assertEqual(spot.v, crop.regrow[-1] if crop.regrow else crop.clear)
                    self.assertGreater(spot.t, 0)
                self.xp.assert_called_once_with(self.player, plugin.STAT, crop.harvest_xp)
                self.refresh.assert_called_once()
                for mock in (self.xp, self.pet, self.refresh):
                    mock.reset_mock()

    def test_only_the_final_harvest_rolls_for_tangleroot(self):
        plugin, spot = self.farm("snape_grass")
        spot.lives = 2
        plugin._lose_life = Mock(side_effect=[False, True, True])
        for lives in (2, 1, 0):
            self.pet.assert_not_called()
            plugin._harvest(self.player, spot, None)
            self.assertEqual(spot.lives, lives)
        self.assertTrue(spot.is_clear())
        self.pet.assert_called_once_with(self.player, self.server, plugin.STAT, "snape_grass")

    def test_no_room_for_weeds_or_roots_keeps_original_patch(self):
        plugin, stump = self.farm("oak")
        plugin._obj.update(RAKE=5341, WEEDS_ITEM=6055, SPADE=952)
        plugin.rng = Mock()
        plugin.rng.randint.return_value = 0
        self.backpack[:] = [(5341, 1), (952, 1)] + [(385, 1)] * 26
        weeds = FarmSpot(stump.patch, v=2)
        stump.v = stump.crop.clear
        plugin._rake(self.player, weeds, None)
        plugin._clear(self.player, stump, None)
        self.assertEqual((weeds.v, weeds.t), (2, -1))
        self.assertEqual(stump.v, stump.crop.clear)
        self.xp.assert_not_called()
        self.refresh.assert_not_called()
        self.backpack[2] = None
        plugin._clear(self.player, stump, None)
        self.assertTrue(stump.is_clear())
        self.assertEqual(self.backpack[2], (556, 1))
        self.xp.assert_not_called()
        self.pet.assert_not_called()
        self.refresh.assert_called_once()

    def test_farmed_tree_cannot_stump_when_the_log_is_refused(self):
        plugin, spot = self.farm("oak")
        plugin._logs["oak"] = 1521
        self.backpack[:] = [(385, 1)] * 28
        action = self.player.interaction = InteractionState("loc", 1, "loc_op1", 1)
        self.enterContext(patch("content.skills.farming.farming.best_tool", return_value=Mock()))
        self.enterContext(patch("content.skills.farming.farming.swing_due", return_value=True))

        def chop():
            plugin._chop(self.player, spot, action)
            self.server.tick = self.player.action_delay
            plugin._chop(self.player, spot, action)

        chop()
        self.assertEqual((spot.v, spot.t), (spot.crop.grown, -1))
        self.xp.assert_not_called()
        self.refresh.assert_not_called()
        self.pet.assert_not_called()
        self.backpack[0] = None
        chop()
        self.assertEqual(self.backpack[0], (1521, 1))
        self.pet.assert_called_once_with(self.player, self.server, STAT_WOODCUTTING, 1521)

    def test_pet_sent_to_backpack_does_not_resend_the_product(self):
        from api.skills.skilling_products import award_skilling_product
        from content.pets.pet import award_pet_item
        from content.pets.pet_defs import BY_ITEM_SYM

        self.player._pet = SimpleNamespace(form=BY_ITEM_SYM["kqpet_walking"])
        self.refresh.side_effect = lambda session, inv: inv.clear_modified()

        def finish():
            self.assertEqual(award_pet_item(self.player, self.server, 20663), "inventory")

        self.assertTrue(award_skilling_product(self.player, self.server, STAT_THIEVING, 8, (),
                                                [(995, 1)], on_award=finish))
        self.assertEqual(self.backpack[:2], [(995, 1), (20663, 1)])
        self.refresh.assert_called_once()

    def test_stall_refusal_and_empty_success_have_different_effects(self):
        plugin = ThievingStallsPlugin()
        plugin.startup(self.bus, self.server)
        entry = next(iter(plugin._nodes.values()))
        self.player.stats[plugin.STAT][0] = 99
        world = self.server.loc_world = Mock()
        world.live_loc_is.return_value = (10, 0)
        plugin._check_guards = Mock()
        info = dict(x=3204, z=3205)
        self.backpack[0] = (995, MAX_STACK_SIZE - 1)
        with patch.object(plugin, "_roll_loot", side_effect=[(995, 2), None]), \
                patch("content.skills.thieving.thieving.stat_advance") as empty_xp:
            for tick in (100, 105):
                interaction = self.player.interaction = InteractionState("loc", 2, "loc_op2", entry.loc_id)
                self.server.tick = tick
                plugin._steal(self.player, info, entry, interaction)
                world.swap_if_live.assert_not_called()
                self.pet.assert_not_called()
                plugin._check_guards.assert_not_called()
                self.server.tick = self.player.action_delay
                plugin._steal(self.player, info, entry, interaction)
        self.assertEqual(self.backpack[0], (995, MAX_STACK_SIZE - 1))
        self.xp.assert_not_called()
        empty_xp.assert_called_once_with(self.player, plugin.STAT, entry.node.kind.xp)
        self.pet.assert_called_once()
        plugin._check_guards.assert_called_once()
        world.swap_if_live.assert_called_once()
        self.refresh.assert_not_called()

    def test_pickpocket_loot_commits_together_and_optional_find_cannot_displace_it(self):
        plugin = ThievingPickpocketPlugin()
        plugin.server = self.server
        plugin.rng = Mock()
        plugin.rng.randint.return_value = 1
        plugin._rogue_pieces = [(555, "boots")]
        plugin._double_loot = Mock(return_value=True)
        plugin._roll_loot = Mock(return_value=[(556, 1), (995, 2)])
        target = SimpleNamespace(pocket=SimpleNamespace(xp=8, key="man"), pouch_id=556)
        self.backpack[:] = [(556, 2), (995, MAX_STACK_SIZE - 1)] + [(385, 1)] * 26
        plugin._succeed(self.player, self.backpack, target, "man")
        self.assertEqual(self.backpack[:2], [(556, 2), (995, MAX_STACK_SIZE - 1)])
        self.xp.assert_not_called()
        self.refresh.assert_not_called()
        self.pet.assert_not_called()
        self.backpack[1] = (995, MAX_STACK_SIZE - 2)
        plugin._succeed(self.player, self.backpack, target, "man")
        self.assertEqual(self.backpack[:2], [(556, 3), (995, MAX_STACK_SIZE)])
        self.assertEqual(inv_count(self.backpack, 555), 0)
        self.xp.assert_called_once_with(self.player, plugin.STAT, 8)
        self.refresh.assert_called_once()
        self.pet.assert_called_once_with(self.player, self.server, plugin.STAT, "man")
