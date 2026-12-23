from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.attack_manager import SpellAttackManager, WeaponAttackManager
from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState, MagicAttackStyle
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, magic_attack
from api.stats.stats import STAT_MAGIC, xp_for_level
from api.npc.combat_npc_defs import magic_defence_bonus
from content.combat.spec_attacks import try_spec_attack
from content.items import accursed_sceptre, eye_of_ayak as eye
from content.items.sanguinesti_staff import SanguinestiStaffPlugin
from content.items.trident import TridentPlugin
from content.items.warped_sceptre import CHARGED, UNCHARGED, WarpedSceptrePlugin
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.item import item_meta, item_stack
from engine.game.npc_world import Npc, NpcWorld
from tests.fixtures import WeaponTestCase


class PoweredStaffTests(WeaponTestCase):
    def setUp(self):
        self.registry = WeaponRegistry()
        self.manager = Mock(roll_staff_accuracy=Mock(return_value=True),
                            roll_staff_max_hit=Mock(return_value=10),
                            calculate_staff_max_hit=Mock(return_value=24),
                            continue_combat=Mock(return_value=True))
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(self.registry), weapon_registry=self.registry,
            weapon_attack_manager=self.manager, combat_system=Mock(),
        )
        self.bus = EventBus()
        TridentPlugin().startup(self.bus, self.server)
        SanguinestiStaffPlugin().startup(self.bus, self.server)
        WarpedSceptrePlugin().startup(self.bus, self.server)
        eye.EyeOfAyakPlugin().startup(self.bus, self.server)
        self.player = SimpleNamespace(
            combat=CombatState(), worn=[None] * 14, invs={}, hp=80,
            stats={STAT_MAGIC: (99, 0)}, player_index=1, cur_x=3210, cur_z=3200, cur_level=0,
            varps=Mock(flush_changed=lambda: (), get_varp=lambda key: 3 if key == 43 else 0, get_varbit=Mock(return_value=1)),
        )
        self.target = SimpleNamespace(
            cur_x=3201, cur_z=3200, size=3, level=0, index=7,
            hp=15, dead=False, spawn_generation=4,
        )

    def swing(self):
        player = self.player
        return magic_attack(self.server, self.equipment, player, player.combat, self.target, 100)

    def test_staff_hits_and_splashes_capture_the_original_spawn_in_the_shared_queue(self):
        spells = SpellAttackManager(None, self.equipment, {})
        weapons = WeaponAttackManager(self.equipment, {}, spells)
        npc = Npc(7, 2005, None, 3211, 3200, 0, spawn_generation=4)
        for splash in (False, True):
            weapons.queue_magic_hit(self.player, self.player.combat, npc, 0, 56, 2, tick=100,
                                    splash=splash, defend_on_impact=True)
            hit = self.player.combat.pending_hits[-1]
            self.assertEqual(hit.target_life, (npc, 4))
            self.assertEqual(hit.splash, splash)

    def test_equip_checks_earned_magic_at_each_staff_threshold(self):
        accursed_sceptre.AccursedSceptrePlugin().startup(self.bus, self.server)
        self.player.packet_writer = Mock()
        self.player.writer = Mock()
        for item, level in ((accursed_sceptre.THAMMARONS, 60), (CHARGED, 62),
                            (accursed_sceptre.ACCURSED, 70), (eye.CHARGED, 83)):
            xp = xp_for_level(level) * 100
            for current, earned, allowed in ((99, xp - 1, False), (1, xp, True)):
                with self.subTest(item=item, current=current):
                    self.player.stats[STAT_MAGIC] = (current, earned)
                    result = {"allow": True}
                    self.bus.publish("can_equip", item, session=self.player, item=(item, 1), result=result)
                    self.assertEqual(result["allow"], allowed)

    def test_dummy_previews_registered_cast_without_spending_charges(self):
        from content.generic.locs.training_dummy import TrainingDummyScript

        dummy = TrainingDummyScript()
        dummy.server = self.server
        for item, expected in ((33323, (11430, 178)), (CHARGED, (10500, None))):
            weapon = (item, 1)
            self.player.worn[3] = weapon
            self.assertEqual(dummy._cast_presentation(self.player, weapon), expected)
            self.assertIs(self.player.worn[3], weapon)
        self.assertFalse(self.manager.mock_calls)

    def test_full_seas_dispatches_before_autocast_and_preserves_the_other_copy(self):
        player = self.player
        player.worn[3] = (33323, 1)
        backpack = _get_inv(player)
        backpack[0] = (33323, 1)
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat, self.registry),
                         ("magic", 9))
        module = "content.items.powered_staff."
        with (patch(module + "after_equipment_change"),
              patch(module + "_play_player_anim"),
              patch(module + "_send_player_spotanim"),
              patch(module + "_synth_sound"),
              patch(module + "_broadcast_proj_anim") as flight,
              patch(module + "_send_npc_spotanim") as impact,
              patch(module + "add_magic_defensive_xp")):
            self.assertTrue(self.swing())
        shot = flight.call_args.args[1]
        self.assertEqual(
            (shot.spotanim, shot.start_time, shot.end_time, shot.start_height, shot.end_height,
             shot.angle, shot.progress, shot.source_index, shot.end_coord),
            (1252, 51, 116, 92, 60, 16, 64, 0, (0, 3202, 3201)),
        )
        impact.assert_called_once_with(player, 7, 1253, height=92, delay=116)
        self.manager.roll_staff_accuracy.assert_called_once_with(player, self.target, MagicAttackStyle.Longrange)
        self.manager.roll_staff_max_hit.assert_called_once_with(player, self.target, 28)
        self.assertEqual(self.manager.queue_magic_hit.call_args.args[-3:], (10, 116, 5))
        self.assertEqual(player.worn[3], (33322, 1))
        self.assertEqual(item_meta(player.worn[3]), {"trident-charges": 2499})
        self.assertEqual(self.registry.get_magic(33323).charges_of(backpack[0]), 2500)

    def test_sanguinesti_last_charge_procs_using_landed_damage(self):
        player = self.player
        player.worn[3] = item_stack(25731, 1, {"sanguinesti-staff-charges": 1})
        module = "content.items.powered_staff."
        sang = "content.items.sanguinesti_staff."
        with (patch(module + "after_equipment_change") as refresh,
              patch(module + "mes") as message,
              patch(module + "_play_player_anim"),
              patch(module + "_send_player_spotanim"),
              patch(module + "_synth_sound"),
              patch(module + "_broadcast_proj_anim"),
              patch(module + "_send_npc_spotanim") as impact,
              patch(module + "add_magic_defensive_xp"),
              patch(sang + "random", return_value=0.1),
              patch(sang + "heal_hitpoints") as heal):
            self.assertTrue(self.swing())
            heal.assert_not_called()
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (15, 116, 5))
            queued.kwargs["on_land"](player, player.combat, self.target, 7, 105)
            heal.assert_called_once_with(player, 3)
            impact.assert_called_once_with(player, 7, 1542, height=92, delay=116)
            refresh.assert_called_once()
            self.assertEqual(player.worn[3], (25733, 1))
            self.assertFalse(self.swing())
            self.assertIn("no charges", message.call_args.args[1])
            self.manager.queue_magic_hit.assert_called_once()

    def test_warped_last_charge_keeps_cast_and_uses_magic_hit_delay(self):
        player = self.player
        player.worn[3] = item_stack(CHARGED, 1, {"warped-sceptre": 1})
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat, self.registry),
                         ("magic", 9))
        module = "content.items.powered_staff."
        with (patch(module + "after_equipment_change"),
              patch(module + "_play_player_anim") as animate,
              patch(module + "_send_player_spotanim") as start,
              patch(module + "_broadcast_proj_anim") as flight,
              patch(module + "_send_npc_spotanim") as impact,
              patch(module + "_synth_sound") as synth,
              patch(module + "add_magic_defensive_xp"),
              patch(module + "mes"),
              patch("content.items.warped_sceptre.randint", return_value=0) as roll):
            self.assertTrue(self.swing())
            self.assertEqual(player.worn[3], (UNCHARGED, 1))
            player.varps.set_varbit.assert_called_once_with(16155, 0)
            self.manager.calculate_staff_max_hit.assert_called_once_with(player, self.target, 24)
            roll.assert_called_once_with(0, 24)
            self.manager.set_next_attack_delay.assert_called_once_with(player.combat, 100, 4)
            self.assertEqual(animate.call_args.args[2], 10500)
            start.assert_called_once_with(player, 2567, height=100)
            shot = flight.call_args.args[1]
            self.assertEqual(
                (shot.spotanim, shot.start_time, shot.end_time, shot.start_height, shot.end_height,
                 shot.angle, shot.progress, shot.source_index, shot.end_coord),
                (2569, 51, 116, 172, 124, 16, 64, 0, (0, 3202, 3201)),
            )
            impact.assert_not_called()
            synth.assert_not_called()
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (1, 116, 3))
            queued.kwargs["on_land"](player, player.combat, self.target, 1, 103)
            impact.assert_called_once_with(player, 7, 2568, height=0)
            self.assertFalse(self.swing())
            self.manager.queue_magic_hit.assert_called_once()

    def test_eye_of_ayak_last_charge_uses_footprint_timing_and_clears_material(self):
        player = self.player
        player.worn[3] = item_stack(eye.CHARGED, 1, {
            "eye-of-ayak-charges": 1, eye.MATERIAL_KEY: "tears",
        })
        method = self.registry.get_magic(eye.CHARGED)
        self.assertEqual(method.projectile_end(1), 53)
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat, self.registry),
                         ("magic", 8))
        shared = "content.items.powered_staff."
        with (patch(shared + "after_equipment_change"),
              patch(shared + "_play_player_anim") as anim,
              patch(shared + "_send_player_spotanim") as cast,
              patch(shared + "_broadcast_proj_anim") as flight,
              patch(shared + "_send_npc_spotanim") as impact,
              patch(shared + "_synth_sound") as sound,
              patch(shared + "add_magic_defensive_xp"),
              patch(shared + "mes"),
              patch("content.items.eye_of_ayak.randint", return_value=0)):
            self.assertTrue(self.swing())
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (1, 81, 4))
            self.assertTrue(queued.kwargs["defend_on_impact"])
            queued.kwargs["on_land"](player, player.combat, self.target, 1, 104)
        self.assertEqual(anim.call_args.args[2], 12397)
        cast.assert_called_once_with(player, 3366, height=0)
        impact.assert_called_once_with(player, 7, 3368, height=124, delay=81)
        self.assertEqual(sound.call_args.args, (player, 3533))
        shot = flight.call_args.args[1]
        self.assertEqual((shot.spotanim, shot.start_time, shot.end_time, shot.start_height,
                          shot.end_height, shot.angle, shot.progress), (3367, 51, 81, 172, 124, 16, 64))
        self.assertEqual(player.worn[3], (eye.UNCHARGED, 1))
        self.assertIsNone(item_meta(player.worn[3]))
        player.varps.set_varbit.assert_called_once_with(eye.CHARGES_VARBIT, 0)

    def test_soul_rend_checks_cast_energy_then_charges_before_payment(self):
        player = self.player
        player.worn[3] = (eye.CHARGED, 1)
        values = {300: 499, 301: 1}
        player.varps.get_varp = values.get
        player.varps.set_varp = values.__setitem__

        def fire():
            return try_spec_attack(self.server, self.equipment, None, player, player.combat, None, "magic", 100)

        with (patch("content.combat.spec_attacks._msg") as energy,
              patch("content.combat.specials.eye_of_ayak.mes") as charges):
            player.combat.cast_spell = 5
            self.assertIsNone(fire())
            self.assertEqual(values, {300: 499, 301: 1})
            energy.assert_not_called()
            player.combat.cast_spell = None
            self.assertFalse(fire())
            energy.assert_called_once_with(player, "You don't have enough power left.")
            self.assertEqual(values, {300: 499, 301: 0})
            charges.assert_not_called()
            values.update({300: 500, 301: 1})
            self.assertFalse(fire())
            charges.assert_called_once_with(player, eye.EyeOfAyak.no_charges_message)
            self.assertEqual(values, {300: 500, 301: 1})
            self.manager.stop_combat.assert_called_once_with(player)
            self.manager.queue_magic_hit.assert_not_called()

    def test_soul_rend_uses_applied_damage_and_keeps_other_defence_overrides(self):
        player = self.player
        player.worn[3] = item_stack(eye.CHARGED, 1, {"eye-of-ayak-charges": 1})
        player.varps.get_varp = lambda key: {43: 3, 300: 1000, 301: 1}.get(key, 0)
        world = NpcWorld()
        world._next_index = 7
        target = world.spawn(17, 3201, 3200, 0)
        target.hp = target.max_hp = 15
        target.spawn_generation = 4
        target.defence_bonus_overrides = {"slash": 9, "magic": 5}
        defs = SimpleNamespace(def_magic=20)
        npc_combat = Mock(get=Mock(return_value=defs))
        special = "content.combat.specials.eye_of_ayak."
        with (patch("content.items.powered_staff.after_equipment_change"),
              patch("content.items.powered_staff.mes"),
              patch("content.items.eye_of_ayak.randint", return_value=10),
              patch(special + "_play_player_anim") as anim,
              patch(special + "_send_player_spotanim") as cast,
              patch(special + "_send_npc_spotanim") as impact,
              patch(special + "_synth_sound") as sound,
              patch(special + "add_magic_defensive_xp")):
            self.assertTrue(try_spec_attack(
                self.server, self.equipment, npc_combat, player, player.combat, target, "magic", 100))
            player.varps.set_varp.assert_any_call(300, 500)
            self.assertEqual(target.defence_bonus_overrides["magic"], 5)
            self.assertEqual([(call.args[1], call.kwargs["delay"]) for call in sound.call_args_list],
                             [(10313, 21), (10322, 81), (10319, 108), (10311, 122)])
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (10, 0, 6))
            self.assertTrue(queued.kwargs["defend_on_impact"])
            queued.kwargs["on_land"](player, player.combat, target, 2, 106)
            self.assertEqual(magic_defence_bonus(defs, target), 3)
            queued.kwargs["on_land"](player, player.combat, target, 7, 106)
            self.assertEqual(target.defence_bonus_overrides, {"slash": 9, "magic": 0})
            self.assertEqual(sound.call_args.args, (player, 3533))
        self.manager.roll_staff_accuracy.assert_called_once_with(player, target, MagicAttackStyle.Longrange, 2.0)
        self.manager.calculate_staff_max_hit.assert_called_once_with(player, target, 27, 1.3)
        self.assertEqual(anim.call_args.args[2], 12394)
        cast.assert_called_once_with(player, 3364)
        impact.assert_called_once_with(player, 7, 3365)
        self.assertEqual(player.worn[3], (eye.UNCHARGED, 1))

        world.despawn(target, 1)
        world.tick = 1
        world._process_respawns()
        self.assertIs(world.get(target.index), target)
        self.assertEqual(target.spawn_generation, 5)
        self.assertEqual(magic_defence_bonus(defs, target), 20)
        self.assertIsNone(target.soul_rend_base_magic_defence)
        self.assertEqual(target.soul_rend_damage, 0)

    def test_eye_of_ayak_cannot_mix_materials_and_refunds_the_original_recipe(self):
        player = self.player
        inv = _get_inv(player)
        inv[:4] = [(eye.UNCHARGED, 1), (eye.DEMON_TEAR, 5), (560, 10), (562, 5)]
        module = "content.items.eye_of_ayak."
        with (patch("api.player_output.ui_api.count_dialog") as prompt,
              patch("api.player_output.dialogs.choice_dialog") as choice,
              patch(module + "mes") as message,
              patch(module + "inv_send"),
              patch("engine.game.inv._stackable_ids", return_value={eye.DEMON_TEAR, 560, 562})):
            self.bus.publish("held_u", EventBus.compose_key(eye.UNCHARGED, 560),
                             session=player, first_slot=0, second_slot=2)
            prompt.call_args.args[2](3)
            self.assertEqual(item_meta(inv[0])[eye.MATERIAL_KEY], "runes")
            self.assertEqual(inv[2:4], [(560, 4), (562, 2)])
            self.bus.publish("held_u", EventBus.compose_key(eye.CHARGED, eye.DEMON_TEAR),
                             session=player, first_slot=0, second_slot=1)
            prompt.assert_called_once()
            self.assertIn("fully uncharge", message.call_args.args[1])
            self.bus.publish("held_op4", eye.CHARGED, session=player, slot=0)
            choice.call_args.args[3](1)
        self.assertEqual(inv[:4], [(eye.UNCHARGED, 1), (eye.DEMON_TEAR, 5), (560, 10), (562, 5)])

    def test_seas_charge_and_refund_keep_coins_spent_and_preserve_metadata(self):
        player = self.player
        inv = _get_inv(player)
        inv[:5] = [item_stack(33434, 1, {"custom": True}), (560, 3), (562, 2), (554, 17), (995, 21)]
        event = EventBus.compose_key(33434, 560)
        with (patch("content.items.trident.inv_send"), patch("content.items.trident.mes"),
              patch("engine.game.inv._stackable_ids", return_value={560, 562, 554})):
            self.assertTrue(self.bus.publish("held_u", event, session=player, first_slot=0, second_slot=1))
            self.assertEqual(inv[0][0], 33322)
            self.assertEqual(item_meta(inv[0]), {"custom": True, "trident-charges": 2})
            self.assertEqual(inv[4], (995, 1))
            self.assertTrue(self.bus.publish("held_op4", 33322, session=player, slot=0))
        self.assertEqual(inv[0][0], 33434)
        self.assertEqual(item_meta(inv[0]), {"custom": True})
        self.assertEqual(sorted(item for item in inv if item and item[0] != 33434),
                         [(554, 17), (560, 3), (562, 2), (995, 1)])

    def test_sanguinesti_prompt_rechecks_slot_and_available_runes(self):
        player = self.player
        inv = _get_inv(player)
        staff = (22481, 1)
        inv[:2] = [staff, (565, 8)]
        module = "content.items.sanguinesti_staff."
        with (patch("api.player_output.ui_api.count_dialog") as prompt,
              patch(module + "inv_send"), patch(module + "mes")):
            self.assertTrue(self.bus.publish("held_op3", 22481, session=player, slot=0))
            apply_charges = prompt.call_args.args[2]
            inv[0] = (25733, 1)
            apply_charges(4)
            self.assertEqual(inv[1], (565, 8))
            inv[0] = staff
            self.assertTrue(self.bus.publish("held_op3", 22481, session=player, slot=0))
            inv[1] = (565, 5)
            prompt.call_args.args[2](9)
        self.assertEqual(inv[0][0], 22323)
        self.assertEqual(item_meta(inv[0]), {"sanguinesti-staff-charges": 2})
        self.assertEqual(inv[1], (565, 1))

    def test_eye_reply_cannot_spend_more_than_offered_or_charge_a_replacement(self):
        from api.player_output.ui_api import resume_input

        inv = _get_inv(self.player)
        restricted = item_stack(560, 20, {"unbankable": True})
        inv[:4] = [item_stack(eye.UNCHARGED, 1, {"custom": 7}), restricted, (560, 2), (562, 5)]
        with (patch("api.player_output.ui_api._runclientscript") as prompt,
              patch("content.items.eye_of_ayak.inv_send") as send,
              patch("content.items.eye_of_ayak.mes")):
            self.bus.publish("held_op3", eye.UNCHARGED, session=self.player, slot=0)
            self.assertIn("(0 - 1)", prompt.call_args.args[-1])
            inv[0] = item_stack(eye.UNCHARGED, 1, {"custom": 7})
            resume_input(self.player, "count", 1)
            send.assert_not_called()
            self.bus.publish("held_op3", eye.UNCHARGED, session=self.player, slot=0)
            inv[2] = (560, 10)
            resume_input(self.player, "count", 5)
            resume_input(self.player, "count", 5)
            send.assert_called_once()
        self.assertIsNone(self.player.pending_input)
        self.assertEqual(inv[1:4], [restricted, (560, 8), (562, 4)])
        self.assertEqual(item_meta(inv[0]), {"custom": 7, "eye-of-ayak-charges": 1, eye.MATERIAL_KEY: "runes"})

    def test_warped_top_up_respects_capacity_and_live_eligible_stacks(self):
        inv = _get_inv(self.player)
        inv[:3] = [item_stack(CHARGED, 1, {"warped-sceptre": 19998}), (562, 6), (557, 15)]
        with (patch("api.player_output.ui_api.count_dialog") as prompt,
              patch("content.items.warped_sceptre.inv_send"),
              patch("content.items.warped_sceptre.item_statement")):
            self.bus.publish("held_op4", CHARGED, session=self.player, slot=0)
            self.assertIn("(0 - 2)", prompt.call_args.args[1])
            inv[2] = item_stack(557, 15, {"preset": True})
            inv[3] = (557, 6)
            prompt.call_args.args[2](10)
        self.assertEqual(item_meta(inv[0])["warped-sceptre"], 19999)
        self.assertEqual(inv[1:4], [(562, 4), item_stack(557, 15, {"preset": True}), (557, 1)])
