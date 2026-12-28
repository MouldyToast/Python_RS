"""Original fixture recipes verify shared build and unlock mechanisms."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.skills.build_requirements import BuildRefusal, BuildRequirements
from api.skills.recipe_definitions import units_available
from api.skills.recipe_unlocks import LearnResult, learn_from_item
from api.sailing.boat_part_definitions import SailingPartDefinition
from api.sailing.facility_definitions import SailingFacilityDefinition
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING
from content.skills.sailing import sailing_shipyard as shop
from api.sailing.sailing_state import boat_slot_varbit, _SLOT_OWNED
from engine.game.inv import INV_INVENTORY, get_inv


class BuildRequirementsTests(unittest.TestCase):
    def test_repeated_costs_share_stock_across_slots_and_only_builds_ignore_zero(self):
        inv = [(10, 4), None, (10, 5), (11, 8)]
        costs = ((10, 2), (11, 2), (10, 3))
        self.assertEqual(units_available(inv, costs), 1)
        self.assertEqual(units_available(inv, ()), 0)
        self.assertEqual(BuildRequirements(materials=costs + ((12, 0),)).material_totals(),
                         ((10, 5), (11, 2)))
        for invalid in (0, -1, True, 1.5):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                units_available(inv, costs + ((10, invalid),))

    def test_multiple_unlocks_levels_and_aggregated_costs(self):
        req = BuildRequirements(((1, 20), (2, 10)), ((10, 2), (10, 3), (11, 1)), (50, 51))
        levels = {1: 20, 2: 10}
        flags = {50: 1, 51: 0}
        inventory = {10: 4, 11: 1}
        validate = lambda: req.refusal(levels.__getitem__, flags.__getitem__, inventory.__getitem__)
        self.assertEqual(validate(), BuildRefusal.LOCKED)
        flags[51] = 1
        levels[2] = 9
        self.assertEqual(validate(), BuildRefusal.LEVEL)
        levels[2] = 10
        self.assertEqual(validate(), BuildRefusal.MATERIALS)
        inventory[10] = 5
        self.assertIsNone(validate())
        self.assertEqual(req.material_totals(), ((10, 5), (11, 1)))
        with self.assertRaisesRegex(ValueError, "Negative material count"):
            BuildRequirements(materials=((10, -1),)).material_totals()

    def test_all_definition_types_expose_same_build_contract(self):
        fixture = BuildRequirements(((STAT_SAILING, 20), (STAT_CONSTRUCTION, 25)), ((100, 2),), (55,))
        options = (
            SailingFacilityDefinition(1, (2,), ((100, 2),), 25, 20, "Fixture facility", 0,
                                      required_unlocks=(55,)),
            SailingPartDefinition(1, 20, 25, ((100, 2),), 0, required_unlocks=(55,)),
        )
        for option in options:
            self.assertEqual(option.build_requirements, fixture)

    def test_immediate_part_edit_refuses_explicit_unlock_before_consumption(self):
        values = {boat_slot_varbit(2, _SLOT_OWNED): 1}
        session = SimpleNamespace(username="Fixture", invs={}, _shipyard_region=object(),
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0), set_varbit=values.__setitem__),
            stats={STAT_SAILING: [30, 0], STAT_CONSTRUCTION: [30, 0]})
        inv = get_inv(session, INV_INVENTORY)
        inv[0] = (100, 2)
        option = SailingPartDefinition(1, 20, 25, ((100, 2),), 0, required_unlocks=(55,))
        # The requirement is attached to the record rather than the part's name.
        parts = Mock()
        with (patch.object(shop, "mes") as message, patch.object(shop, "run_client_script"),
              patch.object(shop, "inv_send") as send):
            shop._build_part(session, object(), 2, "hull", 1, option, parts, object())
        self.assertIn("read the relevant schematic", message.call_args.args[1])
        self.assertEqual(inv[0], (100, 2))
        send.assert_not_called()
        parts.spec_for.assert_not_called()


class RecipeUnlockTests(unittest.TestCase):
    def test_first_learning_consumes_only_the_clicked_item(self):
        inv = [(100, 4), (100, 2), (101, 1)]
        flags = {}
        learn = lambda slot: learn_from_item(inv, slot, 100, 55, flags.get, flags.__setitem__)
        self.assertEqual(learn(1), LearnResult.LEARNED)
        self.assertEqual(inv, [(100, 4), (100, 1), (101, 1)])
        self.assertEqual(flags, {55: 1})
        self.assertEqual(learn(0), LearnResult.ALREADY_LEARNED)
        self.assertEqual(inv, [(100, 4), (100, 1), (101, 1)])

    def test_invalid_inventory_slot_cannot_learn(self):
        inv = [None, (100, 0), (101, 1)]
        update = Mock()
        for slot in (-1, 0, 1, 2, 3, None):
            self.assertEqual(learn_from_item(inv, slot, 100, 55, lambda _: 0, update),
                             LearnResult.INVALID_ITEM)
        update.assert_not_called()
        self.assertEqual(inv, [None, (100, 0), (101, 1)])
