"""Regression coverage for weapon-specific dispatch and delayed-hit effects."""

from engine.world import current_world
from contextlib import ExitStack
from inspect import getmodule
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from api.combat.combat_commons import CombatState, HitType
from api.combat.combat_manager import special_attack_manager as manager
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.combat.combat_weapon.special_attack_registry import get_spec, standalone_registry
from api.stats.stats import (
    STAT_ATTACK, STAT_HITPOINTS, STAT_PRAYER, STAT_STRENGTH, xp_for_level,
)
from content.combat import spec_attacks as dispatcher
from engine.game.npc_world import Npc, npc_effective_level
from tests.fixtures import WeaponTestCase


class WeaponSpecialDispatchTests(WeaponTestCase):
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
        module = getmodule(standalone_registry().legacy_handlers[get_spec(item)[0].name][0])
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

    def test_handlers_are_discovered_from_weapon_modules(self):
        expected = {
            "Smash": "dragon_warhammer",
            "Puncture": "dragon_dagger",
            "Slice and Dice": "dragon_claws",
            "Healing Blade": "saradomin_godsword",
            "Warstrike": "bandos_godsword",
            "Ice Cleave": "zamorak_godsword",
            "Division": "tonalztics_of_ralos",
            "Eviscerate": "osmumtens_fang",
            "Behead": "soulreaper_axe",
        }
        self.assertEqual(set(standalone_registry().legacy_handlers), set(expected))
        for special, module in expected.items():
            self.assertEqual(
                standalone_registry().legacy_handlers[special][0].__module__,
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
        self.assertEqual(self.npc.retaliate_queue, [(self.player.combat.identity, 101), (self.player.combat.identity, 101)])

    def test_claws_keep_existing_four_hit_distribution(self):
        hits = self.melee(13652, 20)
        self.assertEqual([hit.damage for hit in hits], [20, 10, 5, 5])
        self.assertEqual(self.npc.retaliate_queue, [(self.player.combat.identity, 101)])

    def test_saradomin_heals_from_rolled_damage_not_applied_damage(self):
        hit, = self.melee(11806, 40)
        with patch("api.stats.stats.send_stat") as send:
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

    def test_manual_cast_and_energy_denial_precede_ranged_special_gates(self):
        for item in (11235, 28688, 31583):
            with self.subTest(item=item), patch.object(dispatcher, "_msg") as message:
                self.player.worn[WEARPOS_RIGHTHAND] = (item, 1)
                state = self.player.combat
                args = (None, self.equipment, self.npc_combat, self.player, state, self.npc, "magic", 100)
                self.varps.update({300: 0, 301: 1})
                state.cast_spell = 5
                self.assertIsNone(dispatcher.try_spec_attack(*args))
                message.assert_not_called()
                self.assertEqual(self.varps[301], 1)
                state.cast_spell = None
                self.assertFalse(dispatcher.try_spec_attack(*args))
                message.assert_called_once_with(self.player, "You don't have enough power left.")
                self.assertEqual(self.varps[301], 0)
                self.assertFalse(state.pending_hits)

    def test_failed_ranged_special_gate_preserves_energy_and_activation(self):
        for item in (11235, 12926, 28688, 31583):
            with self.subTest(item=item), patch("api.combat.combat_manager.ranged_ammo._msg"), \
                    patch("content.combat.specials.dark_bow._msg"):
                self.player.worn[WEARPOS_RIGHTHAND] = (item, 1)
                self.player.worn[WEARPOS_QUIVER] = (882, 1)
                self.assertFalse(dispatcher.try_spec_attack(
                    None, self.equipment, self.npc_combat, self.player, self.player.combat,
                    self.npc, "ranged", 100))
                self.assertEqual((self.varps[300], self.varps[301]), (1000, 1))
                self.assertEqual(self.player.worn[WEARPOS_QUIVER], (882, 1))
                self.assertFalse(self.player.combat.pending_hits)

    def test_dark_bow_bh_bounds_and_cross_floor_arrival(self):
        self.npc.cur_x = 3207
        self.npc.level = 1
        self.npc_combat._pvn_ranged_max_hit = Mock(get_max_hit=Mock(return_value=80))
        self.npc_combat._pvn_ranged_accuracy = Mock()
        module = "content.combat.specials.dark_bow."
        for ammo, floor, maximum in ((882, 7, 80), (11212, 10, 48)):
            with self.subTest(ammo=ammo), ExitStack() as patches:
                self.varps.update({300: 1000, 301: 1})
                self.player.combat = CombatState()
                self.player.worn[WEARPOS_QUIVER] = (ammo, 2)
                for name in ("_broadcast_proj_anim", "_send_player_spotanim", "_send_npc_spotanim",
                             "_play_player_anim", "_play_npc_anim", "_area_sound_at", "_synth_sound", "add_ranged_xp"):
                    patches.enter_context(patch(module + name))
                patches.enter_context(patch("api.player_output.output._send_inv"))
                patches.enter_context(patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=0))
                roll = patches.enter_context(patch(module + "random.randint", return_value=80))

                def accuracy(*args):
                    self.assertEqual((self.varps[300], self.varps[301]), (450, 1))
                    self.assertIsNone(self.player.worn[WEARPOS_QUIVER])
                    return next(results)

                results = iter((False, True))
                self.npc_combat._pvn_ranged_accuracy.roll_ranged_accuracy.side_effect = accuracy
                hits = self.attack(27853, "ranged")
                roll.assert_called_once_with(floor, 80)
                self.assertEqual([(hit.damage, hit.delay) for hit in hits], [(floor, 4), (maximum, 6)])

    def test_dark_bow_release_excludes_archer_but_impacts_include_them(self):
        from api.player_output.output import _area_sound_at
        from content.combat.specials.dark_bow import play_target_doublefire

        from engine.game.zone_updates import ZoneUpdateQueue
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
        self.enterContext(patch.object(current_world(), "zone_updates", ZoneUpdateQueue()))
        listener = SimpleNamespace(cur_x=3202, cur_z=3205, cur_level=0)
        distant = SimpleNamespace(cur_x=3217, cur_z=3205, cur_level=0)
        with (patch("api.player_output.output._observers_of", return_value=(self.player, listener, distant)),
              patch("engine.game.loc_world._send_sound_area_to") as sound):
            play_target_doublefire(self.player, self.npc)
            play_target_doublefire(self.player, self.npc, single=True)
            _area_sound_at(self.player, 3737, 10, delay=81, target=self.npc)
            sound.assert_not_called()
            for viewer in (listener, self.player, distant):
                PlayerZoneUpdateProcessor(SimpleNamespace(world=current_world()))._send_transient(viewer, {(400, 400, 0)}, 1)
        self.assertEqual(sound.call_args_list, [
            call(listener, 3731, 3201, 3205, 0, range_tiles=10, delay=0, drop_off=0),
            call(listener, 3734, 3201, 3205, 0, range_tiles=10, delay=0, drop_off=0),
            call(listener, 3737, 3201, 3205, 0, range_tiles=10, delay=81, drop_off=0),
            call(self.player, 3737, 3201, 3205, 0, range_tiles=10, delay=81, drop_off=0),
        ])

    def test_rosewood_delegates_with_rapid_burst_spec(self):
        with (patch("content.combat.specials.rosewood_blowpipe.check_ammo", return_value=True),
              patch("api.combat.combat_scripts.combat_pvn.swing_ranged", return_value=True) as swing):
            self.attack(31583, "ranged")
        swing.assert_called_once_with(
            self.equipment, self.npc_combat, self.player, self.player.combat,
            self.npc, 100, special=get_spec(31583)[0],
        )
