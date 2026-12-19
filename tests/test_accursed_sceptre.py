from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState, MagicAttackStyle
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, magic_attack
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.stats.stats import STAT_MAGIC, xp_for_level
from content.combat.spec_attacks import try_spec_attack
from content.items import accursed_sceptre as sceptre
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.item import item_meta, item_stack
from tests.fixtures import WeaponTestCase


class AccursedSceptreTests(WeaponTestCase):
    def setUp(self):
        self.registry = WeaponRegistry()
        self.manager = Mock(roll_staff_accuracy=Mock(return_value=True),
                            calculate_staff_max_hit=Mock(side_effect=lambda s, t, m, mult: int(m * mult)),
                            continue_combat=Mock(return_value=True))
        self.defs = SimpleNamespace(attack=1, strength=1, defence=100, magic=79, ranged=1)
        self.npcs = Mock()
        self.npcs.get.return_value = self.defs
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(self.registry), weapon_registry=self.registry,
            weapon_attack_manager=self.manager, combat_system=Mock(), tick=100,
        )
        self.bus = EventBus()
        sceptre.AccursedSceptrePlugin().startup(self.bus, self.server)
        self.varps = {43: 3, 300: 1000, 301: 0}
        self.player = SimpleNamespace(
            username="test", combat=CombatState(), worn=[None] * 14, invs={}, hp=80,
            stats={STAT_MAGIC: (99, 100 * xp_for_level(99))}, player_index=1,
            cur_x=3100, cur_z=3600, cur_level=0,
            varps=Mock(flush_changed=lambda: (), get_varp=lambda key: self.varps.get(key, 0),
                       set_varp=self.varps.__setitem__, get_varbit=lambda _: 0),
        )
        self.target = SimpleNamespace(
            cur_x=3107, cur_z=3600, size=2, level=0, index=7, type_id=1,
            hp=200, dead=False, spawn_generation=4, levels=None,
        )

    def test_built_in_final_charge_still_boosts_in_wilderness_and_retains_deposit(self):
        player = self.player
        item = item_stack(sceptre.THAMMARONS, 1,
                          {sceptre.CHARGES_KEY: 1, sceptre.DEPOSIT_META: True})
        player.worn[3] = item
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat, self.registry),
                         ("magic", 9))
        self.assertIsNone(self.registry.get_magic(sceptre.THAMMARONS_A))
        shared = "content.items.powered_staff."
        with (patch(shared + "_play_player_anim") as animation,
              patch(shared + "_send_player_spotanim") as cast_gfx,
              patch(shared + "_synth_sound") as sound,
              patch(shared + "_send_npc_spotanim") as impact,
              patch(shared + "_broadcast_proj_anim") as flight,
              patch(shared + "add_magic_defensive_xp"),
              patch(shared + "mes"),
              patch("content.items.accursed_sceptre.randint", return_value=37)):
            self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, self.target, 100))
            self.assertFalse(magic_attack(self.server, self.equipment, player, player.combat, self.target, 104))
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (37, 116, 3))
            queued.kwargs["on_land"](player, player.combat, self.target, 37, 103)
            impact.assert_not_called()
        self.assertEqual(player.worn[3][0], sceptre.THAMMARONS)
        self.assertEqual(item_meta(player.worn[3]), {sceptre.DEPOSIT_META: True})
        self.manager.calculate_staff_max_hit.assert_called_once_with(player, self.target, 25, 1.5)
        self.manager.roll_staff_accuracy.assert_called_once_with(
            player, self.target, MagicAttackStyle.Longrange, 1.0, final_multiplier=1.5)
        self.assertEqual(animation.call_args.args[2], 11430)
        sound.assert_called_once_with(player, 178, delay=0)
        cast_gfx.assert_not_called()
        self.assertEqual(flight.call_args.args[1].spotanim, 2340)

    def test_condemn_requires_ether_for_both_charged_forms(self):
        self.varps[301] = 1
        for item in (sceptre.ACCURSED, sceptre.ACCURSED_A):
            self.player.worn[3] = (item, 1)
            with patch("content.combat.specials.accursed_sceptre.mes") as message:
                self.assertFalse(try_spec_attack(self.server, self.equipment, self.npcs,
                                 self.player, self.player.combat, self.target, "magic", 100))
                message.assert_called_once_with(self.player, sceptre.NO_ETHER)
            self.assertEqual((self.varps[300], self.varps[301]), (1000, 1))
        self.manager.queue_magic_hit.assert_not_called()

    def test_condemn_uses_last_charge_and_applies_nonstacking_drains_on_arrival(self):
        player = self.player
        player.worn[3] = item_stack(sceptre.ACCURSED_A, 1, {sceptre.CHARGES_KEY: 1})
        self.varps[301] = 1
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat, self.registry),
                         ("magic", 9))

        def check_roll(*_args):
            self.assertEqual((self.varps[300], self.varps[301]), (500, 1))
            return 50

        with (patch("content.items.powered_staff._play_player_anim"),
              patch("content.items.powered_staff._broadcast_proj_anim"),
              patch("content.items.powered_staff._synth_sound") as cast_sound,
              patch("content.combat.specials.accursed_sceptre._play_player_anim") as animation,
              patch("content.combat.specials.accursed_sceptre.add_magic_defensive_xp"),
              patch("content.items.accursed_sceptre.randint", side_effect=check_roll) as roll):
            self.assertTrue(try_spec_attack(
                self.server, self.equipment, self.npcs, player, player.combat, self.target, "magic", 100))
        self.assertEqual(player.worn[3], (sceptre.ACCURSED_A, 1))
        self.assertEqual((self.varps[300], self.varps[301]), (500, 0))
        self.assertEqual(animation.call_args.args[2], 9961)
        cast_sound.assert_not_called()
        roll.assert_called_once_with(0, 60)
        queued = self.manager.queue_magic_hit.call_args
        self.assertEqual(queued.args[-3:], (50, 116, 3))
        self.assertIsNone(self.target.levels)
        for _ in range(2):
            queued.kwargs["on_land"](player, player.combat, self.target, 50, 103)
        self.assertEqual((self.target.levels["defence"], self.target.levels["magic"]), (85, 68))

    def test_spellbook_payment_runs_after_runes_succeed_and_is_once_per_tick(self):
        player = self.player
        player.worn[3] = item_stack(sceptre.ACCURSED_A, 1, {sceptre.CHARGES_KEY: 1})
        runes = Mock()
        result = runes.attempt_cast.return_value
        manager = SpellAttackManager(runes, self.equipment, self.npcs)
        attack = SimpleNamespace(spell=object())
        with patch.object(manager, "stop_combat"), patch.object(manager, "give_cast_xp"):
            result.is_failure = True
            manager.attempt_cast(player, attack, self.target, 99)
            self.assertEqual(sceptre.charges(player.worn[3]), 1)
            result.is_failure = False
            manager.attempt_cast(player, attack, self.target, 100)
            self.assertEqual(sceptre.charges(player.worn[3]), 0)
            self.assertTrue(sceptre.passive_staff(player, self.target))
            sceptre.finish_spell_cast(player)
            manager.attempt_cast(player, attack, self.target, 100)
            self.assertTrue(sceptre.passive_staff(player, self.target))
            sceptre.finish_spell_cast(player)
            manager.attempt_cast(player, attack, self.target, 101)
            self.assertFalse(sceptre.passive_staff(player, self.target))

    def test_dismantle_requires_original_sceptre_at_both_prompts(self):
        player = self.player
        player.ui = InterfaceState(self.bus)
        player.writer = player.packet_writer = Mock()
        inv = _get_inv(player)
        with patch("engine.game.inv._stackable_ids", return_value={sceptre.ETHER}):
            for replace in ("statement", "confirmation", None):
                with self.subTest(replace=replace):
                    inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 1})
                    self.bus.publish("held_op3", sceptre.THAMMARONS_U, session=player, slot=0)
                    self.assertTrue(player.ui.contains_modal(193))
                    if replace == "statement":
                        inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 2})
                    dialogs.handle_resume_pausebutton(player, (193, 0, 0), {})
                    self.assertEqual(player.ui.contains_modal(584), replace != "statement")
                    if replace == "confirmation":
                        inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 2})
                    for _ in range(2):
                        dialogs.handle_resume_pausebutton(player, (584, 0, 1), {})
                    if replace:
                        self.assertEqual(item_meta(inv[0]), {"serial": 2})
                    else:
                        self.assertEqual(inv[0], (sceptre.ETHER, sceptre.DISMANTLE_ETHER))
                    self.assertIsNone(inv[1])

    def test_activation_with_zero_charges_then_swap_and_refund_only_paid_deposit(self):
        player = self.player
        player.ui = InterfaceState(self.bus)
        player.writer = player.packet_writer = Mock()
        inv = _get_inv(player)
        inv[:2] = [(sceptre.ACCURSED_U, 1), (sceptre.ETHER, 1000)]
        key = EventBus.compose_key(sceptre.ACCURSED_U, sceptre.ETHER)
        module = "content.items.accursed_sceptre."
        with (patch(module + "inv_send"), patch(module + "mes"),
              patch(module + "count_dialog") as prompt,
              patch(module + "_synth_sound"),
              patch("engine.game.inv._stackable_ids", return_value={sceptre.ETHER})):
            def open_prompt(session, title, callback):
                session.pending_count_input = callback
            prompt.side_effect = open_prompt
            self.assertTrue(self.bus.publish("held_u", key, session=player, first_slot=0, second_slot=1))
            self.assertEqual(prompt.call_args.args[1], "How many ether would you like to add? (0 - 0)")
            submit = player.pending_count_input
            player.pending_count_input = None
            submit(0)
            self.assertIsNone(inv[1])
            self.assertEqual(inv[0][0], sceptre.ACCURSED)
            self.assertEqual(item_meta(inv[0]), {sceptre.DEPOSIT_META: True})
            self.bus.publish("held_op4", sceptre.ACCURSED, session=player, slot=0)
            self.bus.publish("held_op5", sceptre.ACCURSED_A, session=player, slot=0)
            inv[2], inv[0] = inv[0], None
            dialogs.handle_resume_pausebutton(player, (584, 0, 1), {})
            self.assertEqual(inv[2], (sceptre.ACCURSED_AU, 1))
            self.assertEqual(inv[0], (sceptre.ETHER, 1000))
            inv[1] = (sceptre.THAMMARONS, 1)
            self.bus.publish("held_op5", sceptre.THAMMARONS, session=player, slot=1)
            dialogs.handle_resume_pausebutton(player, (584, 0, 1), {})
            self.assertEqual(item_meta(inv[1]), {sceptre.UNPAID_META: True})
            self.assertEqual(inv[0], (sceptre.ETHER, 1000))
