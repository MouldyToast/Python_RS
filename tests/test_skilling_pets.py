from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.stats.stats import (STAT_AGILITY, STAT_FARMING, STAT_FISHING, STAT_HUNTER,
                             STAT_RUNECRAFT, STAT_SAILING, STAT_THIEVING, init_stats, xp_for_level)
from content.pets import pet
from content.pets.pet_skilling_defs import CHANCES, XP_200M_CENTI
from content.skills.agility import agility
from content.skills.farming.farming_defs import CROPS
from content.skills.thieving.thieving_defs import PICKPOCKETS, STALLS


class SkillingPetTests(TestCase):
    def setUp(self):
        self.player = SimpleNamespace(stats=init_stats(), username="Tester")
        self.server = Mock()

    def test_live_keys_have_rates(self):
        for crop in CROPS:
            self.assertIn((STAT_FARMING, crop.pet_key), CHANCES, crop.name)
        for pocket in PICKPOCKETS:
            self.assertIn((STAT_THIEVING, pocket.key), CHANCES)
        for stall in STALLS:
            self.assertIn((STAT_THIEVING, stall.kind.name.replace("'", "") + "_stall"), CHANCES)
        for course in agility.COURSES:
            self.assertIn((STAT_AGILITY, course), CHANCES)
        for product in (10033, 10034, 11959):
            self.assertIn((STAT_HUNTER, product), CHANCES)

    def test_unboosted_level_and_rate_exceptions(self):
        for stat, key, xp, expected in (
            *((STAT_FISHING, fish, xp_for_level(20) * 100, 1_280_862 - 500)
              for fish in (11328, 11330, 11332)),
            (STAT_THIEVING, "general_stall", 0, 36_490 - 25),
            (STAT_THIEVING, "man", XP_200M_CENTI, 257_211 // 15 - 99 * 25),
            (STAT_FISHING, 21356, XP_200M_CENTI, 977_778 // 15),
            (STAT_SAILING, "port_task", 0, 6_000),
            (STAT_SAILING, "port_task", XP_200M_CENTI, 3_150),
            (STAT_SAILING, "sea_charting", XP_200M_CENTI, 30_000),
            (STAT_SAILING, "trimming_sails", XP_200M_CENTI, 120_000),
        ):
            with self.subTest(key=key, xp=xp), patch.object(pet.random, "randint", return_value=2) as roll:
                self.player.stats[stat] = [10, xp]
                self.assertFalse(pet.try_skilling_pet(self.player, self.server, stat, key))
                roll.assert_called_once_with(1, expected)

    def test_each_essence_rolls_until_the_first_hit(self):
        with (patch.object(pet.random, "randint", side_effect=[2, 1, 2, 2]) as draw,
              patch.object(pet, "award_pet_item", return_value="spawned") as award):
            for key, count in ((556, 0), ("tiara", 2)):
                self.assertFalse(pet.try_skilling_pet(self.player, self.server, STAT_RUNECRAFT, key, rolls=count))
            draw.assert_not_called()
            self.assertTrue(pet.try_skilling_pet(self.player, self.server, STAT_RUNECRAFT, 556, rolls=3))
            self.assertEqual(draw.call_count, 2)
            award.assert_called_once_with(self.player, self.server, 20665)
            self.assertFalse(pet.try_skilling_pet(self.player, self.server, STAT_RUNECRAFT, 556, rolls=2))
            self.assertEqual(draw.call_count, 4)
            award.assert_called_once()

    def test_only_a_complete_ordered_course_rolls_once(self):
        plugin = agility.AgilityPlugin()
        plugin.server = self.server
        plugin.rng = Mock()
        plugin.rng.random.return_value = 0
        plugin._roll_mark = Mock()
        plugin._scripts = {ob.end_script: Mock() for ob in plugin.NODES if ob.end_script}
        player = self.player
        player.stats[STAT_AGILITY][0] = 99
        player.cur_x = player.cur_z = 0
        player.player_info_state = Mock()
        player.run_energy_units = 10000
        self.enterContext(patch.object(agility, "mes"))
        self.enterContext(patch.object(agility, "stat_advance"))
        movement = self.enterContext(patch.object(agility, "run_movement"))
        roll = self.enterContext(patch.object(pet, "try_skilling_pet"))

        def complete(ob, arrived=True):
            plugin.dispatch(session=player, node=ob)
            movement.call_args.args[-1](player, arrived)

        for course in agility.COURSES:
            with self.subTest(course=course):
                steps = [ob for ob in plugin.NODES if ob.course == course]
                for ob in steps:
                    complete(ob)
                complete(steps[-1])
                roll.assert_called_once_with(player, self.server, STAT_AGILITY, course)
                roll.reset_mock()
                other = next(ob for ob in plugin.NODES if ob.course in agility.COURSES
                             and ob.course != course and ob.index == 2)
                for wrong in (steps[2], other):
                    for ob in [steps[0], wrong, *steps[2:]]:
                        complete(ob)
                    roll.assert_not_called()
                for ob in steps[:-1]:
                    complete(ob)
                complete(steps[-1], arrived=False)
                roll.assert_not_called()
