from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.combat_scripts.combat_pvn import swing_ranged
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.mechanics.toxins.npc_poison import NpcToxins
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_PRAYER, STAT_RANGED
from content.combat import enchanted_bolts


class EnchantedBoltTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.session = SimpleNamespace(
            hp=50, stats={STAT_RANGED: [99, 0], STAT_PRAYER: [20, 0]},
            varps=Mock(get_varbit=lambda _: 0, get_varp=lambda _: 0),
            username="archer", player_index=0, cur_x=3200, cur_z=3200, worn=[None] * 14,
        )
        self.npc = SimpleNamespace(
            index=1, type_id=2854, hp=100, spawn_generation=1, dead=False,
            cur_x=3205, cur_z=3200, level=0, size=1, last_combat=0,
            retaliate_queue=[], name="Target",
        )
        self.defs = Mock()
        self.defs.get.return_value.ranged = 240

    def roll(self, ammo, *, weapon=21902, accurate=True, damage=4):
        return enchanted_bolts.roll_bolt_effect(
            self.equipment, self.defs, self.session, self.npc, weapon, ammo,
            20, accurate, damage, 1)

    def test_npc_effects_resolve_canonical_bolts_and_target_attributes(self):
        with (
            patch.object(enchanted_bolts, "random", Mock(random=lambda: 0, randint=lambda lo, hi: hi)),
            patch.object(enchanted_bolts, "_send_npc_spotanim") as graphic,
            patch.object(enchanted_bolts, "_synth_sound") as sound,
            patch.object(enchanted_bolts, "_set_cur") as set_current,
            patch.object(enchanted_bolts, "_get_base", return_value=21),
        ):
            self.assertEqual(self.roll(27192, accurate=False, damage=0).damage, 9)
            graphic.assert_called_once_with(self.session, self.npc.index, 749)
            sound.assert_called_once_with(self.session, 2918)
            self.assertEqual(self.roll(9237).damage, 4)  # Jade is PvP-only.
            self.assertEqual(self.roll(9239).damage, 4)  # Topaz is PvP-only.
            self.assertEqual(self.roll(21936).damage, 8)
            self.assertEqual(self.roll(21948).damage, 23)
            self.assertEqual(self.roll(21946, weapon=26374).damage, 25)
            self.assertEqual(self.roll(21942, weapon=26374).poison_severity, 27)
            self.assertEqual(self.roll(9241, accurate=False).poison_severity, 0)

            sapphire = self.roll(9240)
            set_current.assert_not_called()
            sapphire.on_land(self.session, None, self.npc, 4, 30)
            set_current.assert_called_once_with(self.session, STAT_PRAYER, 21)

            self.npc.type_id = 239  # King Black Dragon carries both tags.
            traits = enchanted_bolts.npc_bolt_defences()
            self.assertIn(239, traits["dragon"])
            self.assertIn(239, traits["fiery"])
            self.assertEqual(self.roll(21948), enchanted_bolts.BoltHit(4))
            self.assertEqual(self.roll(21936).damage, 10)

    def test_kandarin_diary_applies_the_ten_percent_chance_bonus(self):
        with (
            patch.object(enchanted_bolts, "random", Mock(random=lambda: .053)),
            patch.object(enchanted_bolts, "_send_npc_spotanim"),
            patch.object(enchanted_bolts, "_synth_sound"),
        ):
            self.assertEqual(self.roll(9236).damage, 4)
            self.session.varps.get_varbit = lambda varbit: int(varbit == 4477)
            self.assertEqual(self.roll(9236).damage, 13)

    def test_pvn_last_ruby_bolt_rolls_before_payment_and_costs_hp_on_landing(self):
        self.session.worn[WEARPOS_RIGHTHAND] = (21902, 1)
        self.session.worn[WEARPOS_QUIVER] = (9242, 1)
        self.defs._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = False
        self.defs._pvn_ranged_max_hit.get_max_hit.return_value = 20
        state = CombatState()
        server = SimpleNamespace(npc_world=SimpleNamespace(get=lambda _: self.npc))
        combat_pvn = "api.combat.combat_scripts.combat_pvn"
        with (
            patch.object(enchanted_bolts, "random", Mock(random=lambda: 0)),
            patch.object(enchanted_bolts, "_send_npc_spotanim") as graphic,
            patch.object(enchanted_bolts, "_synth_sound"),
            patch.object(enchanted_bolts, "_self_hit") as self_hit,
            patch(f"{combat_pvn}._play_player_anim"),
            patch(f"{combat_pvn}._play_npc_anim"),
            patch(f"{combat_pvn}._broadcast_proj_anim"),
            patch(f"{combat_pvn}._synth_sound"),
            patch(f"{combat_pvn}.add_ranged_xp"),
            patch("api.player_output.output._send_inv"),
            patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
            patch("api.combat.hit.npc_hit_processor.land_hit", return_value=20) as land,
        ):
            self.assertTrue(swing_ranged(self.equipment, self.defs, self.session, state, self.npc, 100))
            self.assertIsNone(self.session.worn[WEARPOS_QUIVER])
            self.assertEqual(state.pending_hits[0].damage, 20)
            graphic.assert_called_once_with(self.session, 1, 754)
            self_hit.assert_not_called()
            delay = state.pending_hits[0].delay
            for tick in range(101, 101 + delay):
                apply_pending_hits(server, self.defs, {}, self.session, state, tick)
            land.assert_called_once()
            self_hit.assert_called_once_with(self.session, 5)

    def test_emerald_poison_applies_on_resolved_zero_and_respects_immunity(self):
        self.session.worn[WEARPOS_RIGHTHAND] = (21902, 1)
        self.session.worn[WEARPOS_QUIVER] = (9241, 1)
        self.defs._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = True
        self.defs._pvn_ranged_max_hit.get_max_hit.return_value = 0
        state = CombatState()
        server = SimpleNamespace(npc_world=SimpleNamespace(get=lambda _: self.npc))
        toxins = NpcToxins()
        combat_pvn = "api.combat.combat_scripts.combat_pvn"
        with (
            patch.object(enchanted_bolts, "random", Mock(random=lambda: 0)),
            patch.object(enchanted_bolts, "_send_npc_spotanim"),
            patch.object(enchanted_bolts, "_synth_sound"),
            patch(f"{combat_pvn}._play_player_anim"),
            patch(f"{combat_pvn}._play_npc_anim"),
            patch(f"{combat_pvn}._broadcast_proj_anim"),
            patch(f"{combat_pvn}._synth_sound"),
            patch(f"{combat_pvn}.add_ranged_xp"),
            patch("api.player_output.output._send_inv"),
            patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0),
            patch("api.combat.hit.npc_hit_processor.land_hit", return_value=0),
        ):
            self.assertTrue(swing_ranged(self.equipment, self.defs, self.session, state, self.npc, 100))
            self.assertFalse(toxins._active)
            delay = state.pending_hits[0].delay
            for tick in range(101, 101 + delay):
                apply_pending_hits(server, self.defs, {}, self.session, state, tick, toxins=toxins)
            self.assertEqual(toxins._active[1].severity, 25)
            self.assertEqual(toxins._active[1].next_tick, 100 + delay + 30)
            self.npc.type_id = 2042  # Zulrah is poison-immune.
            self.npc.spawn_generation += 1
            self.assertFalse(toxins.apply(self.npc, self.session, 110, 25))
