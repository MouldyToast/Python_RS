from collections import deque
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState, MagicAttackStyle
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, magic_attack
from api.config.refs import varbits
from api.inv_plugin.held_op_script import HeldOpScript
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.stats.stats import STAT_MAGIC, xp_for_level
from content.combat.spec_attacks import try_spec_attack
from content.items import accursed_sceptre as sceptre
from content.items import eye_of_ayak as eye
from content.items import warped_sceptre as warped
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, interface_output
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol import encode_game_click
from net.protocol_defs_r243 import ClientProt, ServerProt
from engine.events.event_bus import EventBus
from engine.game.inv import INV_WORN, _get_inv, get_inv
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
        self.server.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        sceptre.AccursedSceptrePlugin().startup(self.bus, self.server)
        self.server.combat_system.equip_ctx.server.bus = self.bus
        HeldOpScript().startup(self.bus, self.server)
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
            for replace in ("statement", "metadata", "confirmation", None):
                with self.subTest(replace=replace):
                    inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 1})
                    self.bus.publish("held_op3", sceptre.THAMMARONS_U, session=player, slot=0)
                    self.assertTrue(player.ui.contains_modal(193))
                    if replace == "statement":
                        inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 2})
                    elif replace == "metadata":
                        item_meta(inv[0])["serial"] = 2
                    dialogs.handle_resume_pausebutton(self.bus, player, (193, 0, 0), {})
                    self.assertEqual(player.ui.contains_modal(584), replace in ("confirmation", None))
                    if replace == "confirmation":
                        inv[0] = item_stack(sceptre.THAMMARONS_U, 1, {"serial": 2})
                    for _ in range(2):
                        dialogs.handle_resume_pausebutton(self.bus, player, (584, 0, 1), {})
                    if replace:
                        self.assertEqual(item_meta(inv[0]), {"serial": 2})
                    else:
                        self.assertEqual(inv[0], (sceptre.ETHER, sceptre.DISMANTLE_ETHER))
                    self.assertIsNone(inv[1])

    def setup_charging(self, *stackable):
        player = self.player = SimpleNamespace(
            username="test", combat=CombatState(), invs={}, hp=80, varps=Mock(flush_changed=lambda: ()),
            cur_x=3100, cur_z=3600, cur_level=0, logged_in=True, ui=InterfaceState(self.bus),
            writer=Mock(), packet_writer=Mock(),
        )
        player.incoming_packets = deque()
        player.player_info_state = PlayerInfoState(1)
        player.running = False
        player.interaction = None
        get_inv(player, INV_WORN)
        self.bits = {}
        player.varps.get_varbit = lambda key: self.bits.get(key, 0)
        player.varps.set_varbit = self.bits.__setitem__
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), self.bus, None,
                                         Mock(), packet_registry=self.server.packet_registry)
        stacks = {sceptre.ETHER, 562, 557, 560, eye.DEMON_TEAR, *stackable}
        self.enterContext(patch("engine.game.inv._stackable_ids", return_value=stacks))
        return _get_inv(player)

    def send(self, *packets):
        for prot, payload in packets:
            self.player.incoming_packets.append((prot[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def choose(self, option):
        interface, child = dialogs.CHATMENU_OPTIONS
        packet = client_encoders.resume_pause_button(interface << 16 | child, option)
        self.send(packet, packet)
        self.assertFalse(self.player.ui.contains_modal(219))
        self.assertFalse(self.player.ui.contains_modal(interface))

    def test_eye_choices_recheck_the_original_item_and_inventory(self):
        eye.EyeOfAyakPlugin().startup(self.bus, self.server)
        for obj in (eye.CHARGED, eye.UNCHARGED):
            for change in ("metadata", "replace", "inventory", "no", "walk", "delay", "logout", "move", "valid"):
                with self.subTest(obj=obj, change=change):
                    inv = self.setup_charging()
                    player = self.player
                    key = eye.EyeOfAyak.charges_key
                    meta = {key: 3, eye.MATERIAL_KEY: "runes"} if obj == eye.CHARGED else {"serial": 1}
                    inv[0] = item = item_stack(obj, 1, meta)
                    self.send(client_encoders.if_buttonx(149 << 16, 6, 0, obj))
                    self.assertTrue(player.ui.contains_modal(219))
                    if change == "metadata":
                        item_meta(item)[key] = 1
                    elif change == "replace":
                        inv[0] = None
                        inv[0] = item_stack(obj, 1, meta)
                    elif change == "inventory":
                        player.invs = {}
                        _get_inv(player)[0] = item
                    elif change == "walk":
                        self.send(encode_game_click(MoveGameClick(3101, 3600, 0)))
                    elif change == "delay":
                        player._delay_ticks = 1
                    elif change == "logout":
                        PlayerLogoutProcess({}, Mock()).queue_logout(player)
                    elif change == "move":
                        inv[4], inv[0] = item, None
                    before = list(inv)
                    self.choose(2 if change == "no" else 1)
                    if change not in ("valid", "move"):
                        self.assertEqual(list(inv), before)
                        self.assertEqual(list(_get_inv(player)), before)
                    elif obj == eye.CHARGED:
                        self.assertEqual(inv[4 if change == "move" else 0], (eye.UNCHARGED, 1))
                        self.assertIn((560, 6), inv)
                        self.assertIn((562, 3), inv)
                    else:
                        self.assertEqual([entry for entry in inv if entry], [(eye.DEMON_TEAR, 10_000)])

    def test_well_rechecks_each_scythe_dialogue_step(self):
        from content.items import scythe_of_vitur as scythe

        scythe.ScytheOfViturPlugin().startup(self.bus, self.server)
        for step in ("select", "lower", "deposit", "proceed", "capacity", "move"):
            with self.subTest(step=step):
                inv = self.setup_charging()
                player = self.player
                self.bits[scythe.WELL_VARBIT] = 1
                inv[0] = item = scythe.with_charges((22486, 1), 300)
                self.bus.publish("loc_op1", 32654, session=player)
                if step == "select":
                    item_meta(item)[scythe.CHARGES_KEY] = 100
                self.choose(1 if step == "lower" else 2)
                self.assertEqual(player.ui.contains_modal(193), step != "select")
                if step in ("lower", "deposit"):
                    item_meta(item)[scythe.CHARGES_KEY] = 100
                self.send(client_encoders.resume_pause_button(193 << 16, 0))
                self.assertIsNone(getattr(player, "pending_input", None))
                proceed = step in ("proceed", "capacity", "move")
                self.assertEqual(player.ui.contains_modal(219), proceed)
                if step == "proceed":
                    item_meta(item)[scythe.CHARGES_KEY] = 100
                elif step == "capacity":
                    self.bits[scythe.WELL_VARBIT] = scythe.WELL_MAX_SETS
                elif step == "move":
                    inv[4], inv[0] = item, None
                before = scythe.well_sets(player)
                if proceed:
                    self.choose(1)
                if step == "move":
                    self.assertEqual(inv[4], (22486, 1))
                    self.assertEqual(scythe.well_sets(player), 4)
                else:
                    self.assertIs(inv[0], item)
                    self.assertEqual(scythe.well_sets(player), before)

    def test_blowpipe_choices_require_the_same_slot_and_nested_state(self):
        from api.combat.ranged.blowpipe import BlowpipeState, SCALES, STATE_KEY
        from content.items.toxic_blowpipe import ToxicBlowpipePlugin

        ToxicBlowpipePlugin().startup(self.bus, self.server)
        for button in (6, 7):
            for change in ("move", "metadata", "full", "valid"):
                with self.subTest(button=button, change=change):
                    inv = self.setup_charging(11230, SCALES)
                    inv[0] = item = BlowpipeState(10, 11230, 3).write((12924, 1))
                    self.send(client_encoders.if_buttonx(149 << 16, button, 0, item[0]))
                    self.assertTrue(self.player.ui.contains_modal(219))
                    if change == "move":
                        inv[2], inv[0] = item, None
                    elif change == "metadata":
                        item_meta(item)[STATE_KEY]["dartAmount"] = 1
                    elif change == "full":
                        inv[1:] = [(4151, 1)] * (len(inv) - 1)
                    before = list(inv)
                    self.choose(1)
                    if change == "valid":
                        self.assertEqual(inv[1], (11230, 3))
                        self.assertEqual(inv[2], (SCALES, 10) if button == 7 else None)
                        self.assertEqual(BlowpipeState.read(inv[0]), BlowpipeState(0 if button == 7 else 10))
                    else:
                        self.assertEqual(list(inv), before)

    def test_shards_require_the_same_backpack_but_allow_stack_changes(self):
        from content.items import venator_bow as bow

        bow.VenatorBowPlugin().startup(self.bus, self.server)
        for change in ("warning", "choice", "stack"):
            with self.subTest(change=change):
                inv = self.setup_charging(bow.SHARD)
                inv[0] = (bow.SHARD, 6)
                self.send(client_encoders.if_buttonx(149 << 16, 2, 0, bow.SHARD))
                self.assertTrue(self.player.ui.contains_modal(229))
                if change == "warning":
                    self.player.invs = {}
                self.send(client_encoders.resume_pause_button(229 << 16 | 4, -1))
                if change == "warning":
                    self.assertFalse(self.player.ui.contains_modal(219))
                else:
                    self.assertTrue(self.player.ui.contains_modal(219))
                    if change == "choice":
                        self.player.invs = {}
                        _get_inv(self.player)[0] = inv[0]
                    else:
                        inv[0] = (bow.SHARD, 5)
                    self.choose(1)
                if change == "stack":
                    self.assertEqual(inv[0], (bow.VENATOR_BOW_UNCHARGED, 1))
                else:
                    self.assertEqual(inv[0], (bow.SHARD, 6))

    def start_activation(self):
        inv = self.setup_charging()
        inv[:2] = [(sceptre.ACCURSED_U, 1), (sceptre.ETHER, 1000)]
        self.send(client_encoders.if_buttont(149 << 16, 1, 0, sceptre.ETHER, sceptre.ACCURSED_U))
        self.assertEqual(self.bits[varbits.busy], 1)
        return inv

    def resume(self, amount):
        self.send((ClientProt.RESUME_P_COUNTDIALOG, amount.to_bytes(4)))

    def aborts(self):
        return sum(call.args[0] == ServerProt.TRIGGER_ONDIALOGABORT
                   for call in self.player.packet_writer.send_raw.call_args_list)

    def test_replacing_ether_prompt_preserves_message_and_inventory(self):
        inv = self.start_activation()
        callback = Mock()
        dialogs.mesbox(self.player, "Replacement", callback)
        self.resume(0)
        self.assertEqual(self.bits[varbits.busy], 0)
        self.assertEqual(self.aborts(), 1)
        dialogs.handle_resume_pausebutton(self.bus, self.player, (*dialogs.MESSAGEBOX_CONTINUE, -1), {})
        callback.assert_called_once_with()
        self.assertEqual(inv[:2], [(sceptre.ACCURSED_U, 1), (sceptre.ETHER, 1000)])

    def test_replacing_busy_item_statement_closes_client_before_count(self):
        self.setup_charging()
        player = self.player
        dialogs.item_statement(player, warped.CHARGED, "Charged", busy=True)
        player.packet_writer.reset_mock()
        ui_api.count_dialog(player, "Amount", Mock())
        self.assertEqual(self.bits[varbits.busy], 0)
        self.assertFalse(player.ui.contains_modal(193))
        packets = player.packet_writer.send_raw.call_args_list
        self.assertEqual(packets[0].args, interface_output.close_sub(*dialogs.CHAT_MODAL))
        self.assertEqual(packets[1].kwargs["context"], "CS2_108")

    def test_shadow_charge_rechecks_selected_staff_and_both_runes(self):
        from api.obj_charges.obj_charges import ObjChargeManager
        from content.items import tumekens_shadow as shadow

        self.server.obj_charges = ObjChargeManager()
        shadow.TumekensShadowChargingPlugin().startup(self.bus, self.server)
        for change in ("replace", "move", "runes", "metadata", "valid"):
            with self.subTest(change=change):
                inv = self.setup_charging()
                staff = item_stack(27277, 1, {"serial": 1})
                inv[:3] = [staff, (562, 10), (566, 4)]
                packet, payload = client_encoders.if_buttont(149 << 16, 1, 0, 562, 27277)
                self.player.incoming_packets.append((packet[0], payload))
                self.inputs.process(self.player)
                self.assertIsNotNone(self.player.pending_input)
                if change == "replace":
                    inv[0] = None
                    inv[0] = item_stack(27277, 1, {"serial": 1})
                elif change == "move":
                    inv[3], inv[0] = staff, None
                elif change == "runes":
                    inv[2] = (566, 2)
                elif change == "metadata":
                    item_meta(staff)["serial"] = 2
                before = list(inv)
                self.resume(2)
                self.resume(2)
                self.assertIsNone(self.player.pending_input)
                self.assertEqual(self.player.obj_charges.get(shadow.VAROBJ, 0), 2 if change == "valid" else 0)
                if change == "valid":
                    self.assertEqual(inv[:3], [(shadow.TUMEKENS_SHADOW, 1), None, None])
                    updates = [call for call in self.player.packet_writer.send_raw.call_args_list
                               if call.args[0] == ServerProt.UPDATE_INV_FULL]
                    self.assertEqual(len(updates), 1)
                else:
                    self.assertEqual(list(inv), before)

    def test_ether_follows_only_the_original_sceptre(self):
        inv = self.start_activation()
        inv[2], inv[0] = inv[0], item_stack(sceptre.ACCURSED_U, 1, {"serial": 2})
        self.resume(0)
        self.assertEqual(item_meta(inv[0]), {"serial": 2})
        self.assertIsNone(inv[1])
        self.assertEqual(inv[2][0], sceptre.CHARGED_BY_UNCHARGED[sceptre.ACCURSED_U])
        self.assertEqual(self.bits[varbits.busy], 0)

    def test_charge_interruption(self):
        for reason in ("main", "walk", "logout", "item", "inventory", "delay"):
            with self.subTest(reason=reason):
                inv = self.start_activation()
                player = self.player
                if reason == "main":
                    ui_api.if_open_main(player, 446)
                elif reason == "walk":
                    prot, payload = encode_game_click(MoveGameClick(3101, 3600, 0))
                    player.incoming_packets.append((prot[0], payload))
                elif reason == "logout":
                    PlayerLogoutProcess({}, Mock()).queue_logout(player)
                elif reason == "item":
                    inv[0] = item_stack(sceptre.ACCURSED_U, 1, {"serial": 2})
                elif reason == "inventory":
                    player.invs = {}
                else:
                    player._delay_ticks = 1
                self.resume(0)
                self.assertEqual(self.bits[varbits.busy], 0)
                self.assertEqual(self.aborts(), int(reason in ("main", "walk")))
                self.assertEqual(inv[1], (sceptre.ETHER, 1000))
                self.assertIsNone(player.pending_input)

    def test_warped_and_ralos_refund_choices_preserve_slot_and_busy_rules(self):
        from content.items import tonalztics_of_ralos as ralos

        warped.WarpedSceptrePlugin().startup(self.bus, self.server)
        ralos.TonalzticsOfRalosPlugin().startup(self.bus, self.server)
        for obj, key in ((warped.CHARGED, warped.WarpedSceptre.charges_key), (ralos.CHARGED, ralos.CHARGES_KEY)):
            for change in ("metadata", "move", "valid"):
                with self.subTest(obj=obj, change=change):
                    inv = self.setup_charging(ralos.SPLINTERS)
                    inv[0] = item = item_stack(obj, 1, {key: 2})
                    self.send(client_encoders.if_buttonx(149 << 16, 7, 0, obj))
                    self.assertTrue(self.player.ui.contains_modal(219))
                    self.assertEqual(self.bits.get(varbits.busy, 0), int(obj == warped.CHARGED))
                    if change == "metadata":
                        item_meta(item)[key] = 1
                    elif change == "move":
                        inv[4], inv[0] = item, None
                    before = list(inv)
                    self.choose(1)
                    if change == "metadata" or (change == "move" and obj == ralos.CHARGED):
                        self.assertEqual(list(inv), before)
                    elif obj == warped.CHARGED:
                        self.assertEqual(inv[4 if change == "move" else 0], (warped.UNCHARGED, 1))
                        self.assertIn((562, 4), inv)
                        self.assertIn((557, 10), inv)
                        self.assertEqual(self.bits[varbits.busy], 1)
                        self.send(client_encoders.resume_pause_button(193 << 16, 0))
                    else:
                        self.assertEqual(inv[:2], [(ralos.UNCHARGED, 1), (ralos.SPLINTERS, 2)])
                    self.assertEqual(self.bits.get(varbits.busy, 0), 0)

    def test_warped_charge_and_refund_transfer_busy_to_item_statement(self):
        inv = self.setup_charging()
        player = self.player
        warped.WarpedSceptrePlugin().startup(self.bus, self.server)
        inv[:3] = [(warped.UNCHARGED, 1), (562, 4), (557, 10)]
        self.bus.publish("held_op4", warped.UNCHARGED, session=player, slot=0)
        old = player.pending_input
        self.resume(2)
        self.assertEqual(inv[0][0], warped.CHARGED)
        self.assertEqual(inv[1:3], [None, None])
        old(2)
        self.assertEqual(self.bits[varbits.busy], 1)
        dialogs.handle_resume_pausebutton(self.bus, player, (193, 0, 0), {})
        self.assertEqual(self.bits[varbits.busy], 0)
        for option in (2, 1):
            self.bus.publish("held_op5", warped.CHARGED, session=player, slot=0)
            self.assertEqual(self.bits[varbits.busy], 1)
            dialogs.handle_resume_pausebutton(self.bus, player, (*dialogs.CHATMENU_OPTIONS, option), {})
            self.assertEqual(self.bits[varbits.busy], int(option == 1))
        self.assertEqual(inv[:3], [(warped.UNCHARGED, 1), (562, 4), (557, 10)])
        dialogs.mesbox(player, "Replacement", None)
        self.assertEqual(self.bits[varbits.busy], 0)
        self.assertEqual(self.aborts(), 0)

    def test_prompt_does_not_clear_an_existing_busy_flag(self):
        inv = self.setup_charging()
        inv[:2] = [(sceptre.ACCURSED_U, 1), (sceptre.ETHER, 1000)]
        self.bits[varbits.busy] = 1
        key = EventBus.compose_key(sceptre.ACCURSED_U, sceptre.ETHER)
        self.bus.publish("held_u", key, session=self.player, first_slot=0, second_slot=1)
        ui_api.clear_chat_dialog(self.player)
        self.assertEqual(self.aborts(), 1)
        self.assertEqual(self.bits[varbits.busy], 1)

    def test_activation_with_zero_charges_then_swap_and_refund_only_paid_deposit(self):
        inv = self.start_activation()
        player = self.player
        module = "content.items.accursed_sceptre."
        with patch(module + "_synth_sound"):
            self.resume(0)
            self.resume(0)
            self.assertEqual(self.bits[varbits.busy], 0)
            self.assertEqual(self.aborts(), 0)
            self.assertIsNone(inv[1])
            self.assertEqual(inv[0][0], sceptre.ACCURSED)
            self.assertEqual(item_meta(inv[0]), {sceptre.DEPOSIT_META: True})
            self.bus.publish("held_op4", sceptre.ACCURSED, session=player, slot=0)
            self.bus.publish("held_op5", sceptre.ACCURSED_A, session=player, slot=0)
            inv[2], inv[0] = inv[0], None
            dialogs.handle_resume_pausebutton(self.bus, player, (584, 0, 1), {})
            self.assertEqual(inv[2], (sceptre.ACCURSED_AU, 1))
            self.assertEqual(inv[0], (sceptre.ETHER, 1000))
            inv[1] = (sceptre.THAMMARONS, 1)
            self.bus.publish("held_op5", sceptre.THAMMARONS, session=player, slot=1)
            dialogs.handle_resume_pausebutton(self.bus, player, (584, 0, 1), {})
            self.assertEqual(item_meta(inv[1]), {sceptre.UNPAID_META: True})
            self.assertEqual(inv[0], (sceptre.ETHER, 1000))
