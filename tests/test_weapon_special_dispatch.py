"""Regression coverage for weapon-specific dispatch and delayed-hit effects."""

from contextlib import ExitStack
from inspect import getmodule
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState, HitType
from api.combat.combat_manager import special_attack_manager as manager
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_RIGHTHAND
from api.combat.combat_weapon.special_attack_registry import get_spec
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import (
    STAT_ATTACK, STAT_HITPOINTS, STAT_PRAYER, STAT_STRENGTH, xp_for_level,
)
from content.combat import spec_attacks as dispatcher
from engine.game.npc_world import Npc, npc_effective_level


class WeaponSpecialDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.varps = {43: 0, 300: 1000, 301: 1}
        self.player = SimpleNamespace(
            username="test", worn=[None] * 14, combat=CombatState(),
            cur_x=3200, cur_z=3205, cur_level=0, player_index=3,
            hp=30, max_hp=99,
            stats={
                STAT_ATTACK: (99, 0), STAT_STRENGTH: (99, 0),
                STAT_HITPOINTS: (30, 0), STAT_PRAYER: (10, xp_for_level(99) * 100),
            },
            varps=Mock(get_varp=self.varps.get, set_varp=self.varps.__setitem__,
                       get_varbit=lambda _: 0),
        )
        self.npc = Npc(7, 2790, None, 3201, 3205, 0, hp=80, max_hp=80)
        self.defs = SimpleNamespace(
            block_anim=-1, attack=50, strength=50, defence=100,
            hitpoints=80, ranged=50, magic=50, defence_bonus=lambda _: 0,
        )
        self.npc_combat = SimpleNamespace(get=lambda _: self.defs)

    def attack(self, item, mode="melee", server=None):
        self.player.worn[WEARPOS_RIGHTHAND] = (item, 1)
        result = dispatcher.try_spec_attack(
            server, self.equipment, self.npc_combat, self.player,
            self.player.combat, self.npc, mode, 100,
        )
        _, energy = get_spec(item)
        self.assertEqual((self.varps[300], self.varps[301]), (1000 - energy, 0))
        self.assertTrue(result)
        return self.player.combat.pending_hits

    def melee(self, item, damage=20, *, accuracy=0):
        module = getmodule(dispatcher.CUSTOM_HANDLERS[get_spec(item)[0].name])
        with ExitStack() as stack:
            for owner in (manager, module):
                for name in ("_play_player_anim", "_play_npc_anim", "_send_player_spotanim",
                             "_send_npc_spotanim", "_synth_sound"):
                    if hasattr(owner, name):
                        stack.enter_context(patch.object(owner, name))
            stack.enter_context(patch.object(manager, "add_combat_xp"))
            stack.enter_context(patch.object(manager.random, "random", return_value=accuracy))
            if isinstance(damage, list):
                stack.enter_context(patch.object(manager.random, "randint", side_effect=damage))
            else:
                stack.enter_context(patch.object(manager.random, "randint", return_value=damage))
            hits = self.attack(item)
        self.assertTrue(all(hit.hit_type == HitType.MELEE and hit.delay == 1 for hit in hits))
        return hits

    def land(self, hit, applied):
        hit.on_land(self.player, self.player.combat, self.npc, applied, 101)

    def test_handlers_are_owned_by_weapon_modules_in_original_dispatch_order(self):
        expected = {
            "Smash": "dragon_warhammer",
            "Puncture": "dragon_dagger",
            "Slice and Dice": "dragon_claws",
            "Healing Blade": "saradomin_godsword",
            "Warstrike": "bandos_godsword",
            "Ice Cleave": "zamorak_godsword",
            "Descent of Darkness": "dark_bow",
            "Toxic Siphon": "toxic_blowpipe",
            "Rapid Burst": "rosewood_blowpipe",
            "Division": "tonalztics_of_ralos",
            "Eviscerate": "osmumtens_fang",
            "Behead": "soulreaper_axe",
        }
        self.assertEqual(list(dispatcher.CUSTOM_HANDLERS), list(expected))
        for special, module in expected.items():
            self.assertEqual(
                dispatcher.CUSTOM_HANDLERS[special].__module__,
                "content.combat.specials." + module,
            )

    def test_warhammer_drains_current_defence_only_on_damaging_impact(self):
        hit, = self.melee(13576)
        self.assertEqual(hit.damage, 20)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "defence"), 100)
        self.land(hit, 0)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "defence"), 100)
        self.land(hit, 20)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "defence"), 70)
        self.land(hit, 20)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "defence"), 49)

    def test_dagger_keeps_two_independent_hits(self):
        hits = self.melee(1215, [11, 8])
        self.assertEqual([hit.damage for hit in hits], [11, 8])
        self.assertEqual(self.npc.retaliate_queue, [(3, 101), (3, 101)])

    def test_claws_keep_existing_four_hit_distribution(self):
        hits = self.melee(13652, 20)
        self.assertEqual([hit.damage for hit in hits], [20, 10, 5, 5])
        self.assertEqual(self.npc.retaliate_queue, [(3, 101)])

    def test_saradomin_heals_from_rolled_damage_not_applied_damage(self):
        hit, = self.melee(11806, 40)
        module = getmodule(dispatcher.CUSTOM_HANDLERS["Healing Blade"])
        with patch.object(module, "_send_stat") as send:
            self.land(hit, 2)
        self.assertEqual(self.player.hp, 50)
        self.assertEqual(self.player.stats[STAT_PRAYER][0], 20)
        self.assertEqual(send.call_count, 2)

    def test_bandos_drains_applied_damage_in_stat_order(self):
        self.defs.defence = 5
        hit, = self.melee(11804, 40)
        self.land(hit, 12)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "defence"), 0)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "strength"), 43)
        self.assertEqual(npc_effective_level(self.npc, self.defs, "attack"), 50)

    def test_zamorak_freezes_on_successful_zero_damage_roll(self):
        hit, = self.melee(11808, 0)
        self.assertEqual(hit.damage, 0)
        self.assertEqual(self.npc.frozen_until, 0)
        self.land(hit, 0)
        self.assertEqual(self.npc.frozen_until, 133)

    def test_zamorak_miss_has_no_freeze_callback(self):
        hit, = self.melee(11808, 0, accuracy=1)
        self.assertEqual(hit.damage, 0)
        self.assertIsNone(hit.on_land)

    def test_blowpipe_delegates_to_existing_ranged_swing(self):
        ctx = object()
        server = SimpleNamespace(combat_system=SimpleNamespace(equip_ctx=ctx))
        with (patch.object(dispatcher, "check_ammo", return_value=True),
              patch("api.combat.combat_scripts.combat_pvn.swing_ranged", return_value=True) as swing):
            self.attack(12926, "ranged", server)
        swing.assert_called_once_with(
            self.equipment, self.npc_combat, self.player, self.player.combat,
            self.npc, 100, equip_ctx=ctx, pipe_special=True,
        )

    def test_rosewood_delegates_with_rapid_burst_spec(self):
        with (patch.object(dispatcher, "check_ammo", return_value=True),
              patch("api.combat.combat_scripts.combat_pvn.swing_ranged", return_value=True) as swing):
            self.attack(31583, "ranged")
        swing.assert_called_once_with(
            self.equipment, self.npc_combat, self.player, self.player.combat,
            self.npc, 100, rapid_burst=get_spec(31583)[0],
        )
