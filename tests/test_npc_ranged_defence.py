from pathlib import Path
from types import SimpleNamespace
import unittest

from api.combat.combat_formulas.pvn_formulas import PvNRangedAccuracy
from api.npc.combat_npc_defs import NpcCombatDef, NpcCombatDefs, ranged_defence_bonus
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.sym_resolve import load_sym_names
from tools.import_tsps_npc_ranged_defence import import_defence


class NpcRangedDefenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = Path(__file__).resolve().parents[1] / "data"
        dumps = data / "osrs-dumps"
        cls.npcs = _parse_config_dump(dumps / "config/dump.npc")
        cls.combat = NpcCombatDefs(
            SimpleNamespace(npcs=cls.npcs), data / "rsmod_npcs.toml",
            load_sym_names(dumps, "seq.sym"), load_sym_names(dumps, "obj.sym"),
        )

    def test_loads_tsps_light_standard_and_heavy_by_npc_id(self):
        spectre = self.combat.get(2)
        dragon = self.combat.get(139)
        self.assertEqual(tuple(ranged_defence_bonus(spectre, kind)
                               for kind in ("light", "standard", "heavy")), (15, 0, 15))
        self.assertEqual(tuple(ranged_defence_bonus(dragon, kind)
                               for kind in ("light", "standard", "heavy")), (90, 90, 65))

    def test_missing_type_falls_back_to_standard_without_losing_zero(self):
        npc = NpcCombatDef(1, def_ranged=75, def_ranged_light=0)
        self.assertEqual(ranged_defence_bonus(npc, "light"), 0)
        self.assertEqual(ranged_defence_bonus(npc, "heavy"), 75)
        self.assertEqual(ranged_defence_bonus(SimpleNamespace(def_ranged=40), "heavy"), 40)

    def test_defence_roll_uses_attack_type_and_drained_defence_level(self):
        dragon = self.combat.get(139)
        accuracy = PvNRangedAccuracy(None, None, self.combat, None, None)
        self.assertEqual(accuracy.compute_defence_roll(dragon, 0, set(), "light", defence_level=50),
                         59 * (90 + 64))
        self.assertEqual(accuracy.compute_defence_roll(dragon, 0, set(), "heavy", defence_level=50),
                         59 * (65 + 64))

    def test_import_rejects_a_row_with_the_wrong_cache_name_or_id(self):
        rows = {
            "2": {"id": 2, "name": "Wrong NPC", "defence_ranged_light": 5},
            "3": {"id": 2, "name": "Aberrant spectre", "defence_ranged_light": 5},
            "4": {"id": 4, "name": "  Aberrant   spectre ", "defence_ranged_light": 15,
                  "defence_ranged_standard": 0, "defence_ranged_heavy": 15},
        }
        groups, skipped = import_defence(rows, self.npcs)
        self.assertEqual(groups, [{"light": 15, "standard": 0, "heavy": 15, "npcIds": [4]}])
        self.assertEqual(skipped, 2)
