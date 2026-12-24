from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.skills.gathering_tools import best_tool
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import STAT_WOODCUTTING, init_stats
from content.skills.farming.farming import FarmingPlugin
from content.skills.fishing.fishing import FishingPlugin
from content.skills.fishing.fishing_defs import HARPOON_TS
from content.skills.mining.mining import MiningPlugin
from content.skills.woodcutting.woodcutting import WoodcuttingPlugin
from engine.game.loc_world import LocWorld
from engine.interact.interaction_state import InteractionState
from tests.bank_fixture import BankTestCase


class GatheringToolTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.server.skill_registry = SkillRegistry()
        self.server.tick = 100
        self.player.worn = self.worn
        self.player.stats = init_stats()
        self.player.combat = CombatState()

    def test_harpoon_level_floors_and_method_priority_across_both_inventories(self):
        method = FishingPlugin()._resolve_method(self.server, HARPOON_TS)
        self.backpack[:3] = [(311, 1), (21031, 1), (23762, 1)]
        self.worn[3] = (21028, 1)
        for level, expected in ((60, 311), (61, 21031), (70, 21031), (71, 23762)):
            with self.subTest(level=level):
                self.assertEqual(best_tool(self.player, level, method.tools).obj_id, expected)
        self.backpack[1] = None
        self.assertEqual(best_tool(self.player, 61, method.tools).obj_id, 21028)

    def test_mining_checks_live_tools_again_before_rolling(self):
        plugin = MiningPlugin()
        with patch.object(plugin, "_register_bonuses"):
            plugin.startup(self.bus, self.server)
        entry = next(e for e in plugin._nodes.values() if e.node.level == 1)
        self.server.loc_world = LocWorld(Mock(), {})
        self.server.loc_world.loc_angles[3204, 3203, 0, entry.loc_id] = (10, 0)
        info = dict(id=entry.loc_id, x=3204, z=3203)
        self.player.stats[plugin.STAT][0] = 41
        self.backpack[0] = (11920, 1)
        self.worn[3] = (1275, 1)
        interaction = self.player.interaction = InteractionState("loc", 1, "loc_op1_text", hash("mine"))
        with patch("api.skills.gathering_attempt._play_player_anim") as animate:
            self.bus.publish("loc_op1_text", hash("mine"), session=self.player, info=info, interaction=interaction)
            animate.assert_called_once_with(self.player, self.player.combat, 624, prio=0)
        self.assertEqual(self.player.combat.action_delay, 103)
        self.worn[3] = None
        self.server.tick = 103
        with patch("api.skills.gathering_loc.stat_random") as roll:
            self.bus.publish("loc_op1_text", hash("mine"), session=self.player, info=info, interaction=interaction)
            roll.assert_not_called()

    def test_farming_and_woodcutting_share_blessed_axe_requirement(self):
        woodcutting = WoodcuttingPlugin()
        with patch.object(woodcutting, "_register_bonuses"):
            woodcutting.startup(self.bus, self.server)
        farming = FarmingPlugin()
        with patch("content.skills.farming.farming.logger"):
            farming.startup(self.bus, self.server)
        self.assertEqual(farming._axes, woodcutting._tools)
        self.worn[3] = (10491, 1)
        spot = SimpleNamespace()
        interaction = self.player.interaction = InteractionState("loc", 1, "loc_op1_text", hash("chop down"))
        with patch("content.skills.farming.farming._play_player_anim") as animate:
            self.player.stats[STAT_WOODCUTTING][0] = 34
            farming._chop(self.player, spot, interaction)
            animate.assert_not_called()
            self.player.stats[STAT_WOODCUTTING][0] = 35
            farming._chop(self.player, spot, interaction)
            animate.assert_called_once_with(self.player, self.player.combat, 5383, prio=0)
