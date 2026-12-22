from collections import deque
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import call, patch

from api.player_output.interfaces import IfEvent
from api.config.gameframe_loader import GameframeLoader
from api.player_output.ui_api import if_close_sub
from content.interfaces.combat_tab import CombatTabPlugin
from content.interfaces.gameframe import move_gameframe
from engine.process.player_logout_process import PlayerLogoutProcess
from net import interface_output, player_codecs, script_codecs
from net.browser_server import _UI_PACKET_TYPES
from net.browser_widget_actions import BrowserWidgetActions
from net.client_encoders import if_buttonx
from net.interface_codecs import set_events
from net.protocol import encode_if_open_sub
from net.protocol_defs_r243 import ServerProt
from tests.bank_fixture import BankPacketTestCase
from content.skills.sailing import sailing_gangplank as gangplank, sailing_spyglass as spyglass, sailing_sidepanel as panel
from content.skills.sailing.sailing_defs import RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE, BoatSupplementalStats


class SailingSidepanelTests(TestCase):
    def expected(self, session, end, *, preview=False, npc=True):
        calls = [
            call(session, panel.COMP_SIDEPANEL_SWITCH_BUTTON, 11, 11, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_FACILITIES_CLICKLAYER, 0, end,
                 IfEvent.Op1 if preview else IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4),
        ]
        if npc:
            calls.append(call(session, panel.COMP_SIDEPANEL_FACILITIES_NPC_TARGET, 0, end, IfEvent.TgtNpc))
        return calls + [
            call(session, panel.COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER, 0, end, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_CREW_ASSIGN_BACK, 0, 11, IfEvent.Op1),
            call(session, panel.COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER, 0, 1, IfEvent.TgtPlayer),
            call(session, panel.COMP_SIDEPANEL_CREW_RADIO_BUTTONS, 0, 3, IfEvent.Op1),
        ]

    def test_board_stats_keep_fitted_armour_and_supplemental_defences_separate(self):
        stats = BoatSupplementalStats(
            stab_def=11, slash_def=12, crush_def=13, magic_def=14,
            heavy_ranged_def=15, std_ranged_def=16, light_ranged_def=17, defence=18,
        )
        session = SimpleNamespace(sailing_boat_type=replace(RAFT_TYPE, stats=stats))
        fitted = SimpleNamespace(boost_ticks=21, acceleration=22, armour=23, base_speed=24, speed_cap=25)
        with (patch.object(gangplank, "_set_varp") as varp,
              patch.object(gangplank, "_set_varbit") as varbit,
              patch.object(gangplank, "_flush_varps") as flush):
            gangplank._board_stats_block(session, fitted)
        self.assertEqual(varp.call_args_list, [
            call(session, gangplank.VP_SIDEPANEL_BOAT_DEFENCE, 1),
            call(session, gangplank.VP_SIDEPANEL_STAB_DEF, stats.stab_def),
            call(session, gangplank.VP_SIDEPANEL_SLASH_DEF, stats.slash_def),
            call(session, gangplank.VP_SIDEPANEL_CRUSH_DEF, stats.crush_def),
            call(session, gangplank.VP_SIDEPANEL_HEAVY_RANGE, stats.heavy_ranged_def),
            call(session, gangplank.VP_SIDEPANEL_STD_RANGE, stats.std_ranged_def),
            call(session, gangplank.VP_SIDEPANEL_LIGHT_RANGE, stats.light_ranged_def),
            call(session, gangplank.VP_SIDEPANEL_MAGIC_DEF, stats.magic_def),
            call(session, gangplank.VP_SIDEPANEL_BOAT_ARMOUR, fitted.armour),
            call(session, gangplank.VP_SIDEPANEL_BOAT_DEFENCE, stats.defence),
        ])
        varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_BASESPEED, fitted.base_speed)
        varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_SPEEDCAP, fitted.speed_cap)
        varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_ACCELERATION, fitted.acceleration)
        flush.assert_called_once_with(session)

    def test_boarding_and_guest_use_the_owners_range(self):
        session = SimpleNamespace(username="Guest", sailing_boat_type=RAFT_TYPE)
        for boat, end in ((RAFT_TYPE, 16), (SKIFF_TYPE, 40), (SLOOP_TYPE, 52)):
            owner = SimpleNamespace(username="Owner", sailing_boat_type=boat)
            with (self.subTest(boat=boat.key),
                  patch.object(panel, "run_client_script") as script,
                  patch.object(panel, "if_open_overlay"),
                  patch.object(panel, "if_set_events") as events):
                panel.open_sidepanel(session, owner)
                script.assert_any_call(session, panel.CS2_SCRIPT8776, "Owner", 1, "", 1)
                self.assertEqual(events.call_args_list, [
                    call(session, panel.SLOT_STONE0, -1, -1, IfEvent.Op1),
                    *self.expected(session, end),
                ])

    def test_initial_preview_uses_selected_hull_not_raft_range(self):
        for boat, end in ((RAFT_TYPE, 16), (SKIFF_TYPE, 40), (SLOOP_TYPE, 52)):
            session = SimpleNamespace(username="Skipper", _shipyard_boat_type=boat)
            with (self.subTest(boat=boat.key),
                  patch.object(panel, "run_client_script"),
                  patch.object(panel, "if_open_overlay"),
                  patch.object(panel, "if_set_events") as events):
                panel.open_sidepanel(session, preview=True)
                self.assertEqual(events.call_args_list, [
                    call(session, panel.SLOT_STONE0, -1, -1, IfEvent.Op1),
                    *self.expected(session, end, preview=True),
                ])

    def test_disembark_narrows_mask_without_resending_npc_targets(self):
        session = object()
        with patch.object(panel, "if_set_events") as events:
            panel.set_sidepanel_events(session, SLOOP_TYPE, preview=True, include_npc_target=False)
            self.assertEqual(events.call_args_list, self.expected(session, 52, preview=True, npc=False))


class SailingPanelPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        gangplank.register_sailing_panel(self.bus)
        self.player.ui.open_overlay(593, 161, 76)
        self.player.logged_in = True
        self.player._gameframe = GameframeLoader()

    def board(self):
        self.player.sailing_boat_type = SLOOP_TYPE
        self.player.sailing_boat = SimpleNamespace(at_helm=True, max_speed=192, target_speed=0)
        self.player.sailing_region = object()
        self.player.varps.set_varbit(panel.VB_SIDEPANEL_VISIBLE, 1)
        panel.open_sidepanel(self.player)

    def test_travel_fade_masks_only_the_map_and_restores_it_after_interruption(self):
        player = self.player
        player.varps.set_varbit(gangplank.VB_MINIMAP_STATE, 3)
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with gangplank.travel_fade(player):
                self.assertEqual(player.varps.get_varbit(gangplank.VB_MINIMAP_STATE), 2)
                raise RuntimeError("cancel")
        self.assertEqual(player.varps.get_varbit(gangplank.VB_MINIMAP_STATE), 3)
        # Script 948 must run on the mounted group. Leave the HP overlay alone.
        mount = encode_if_open_sub(174, 161, 1, 1)
        self.assertEqual([packet for packet in self.output if packet[0] in {
            mount[0], ServerProt.IF_SETHIDE, player_codecs.minimap(2)[0],
            script_codecs.run_client_script(948)[0],
        }], [
            mount, script_codecs.run_client_script(948, 0, 255, 0, 0, 15), player_codecs.minimap(2),
            mount, script_codecs.run_client_script(948, 0, 0, 0, 255, 15), player_codecs.minimap(3),
        ])

    def test_sailing_replaces_combat_then_shore_remounts_default_controls(self):
        self.board()
        select = script_codecs.run_client_script(915, 0)
        mount = encode_if_open_sub(937, 161, 76, 1)
        self.assertLess(self.output.index(select), self.output.index(mount))
        self.output.clear()
        gangplank._restore_shore_ui(self.player)
        self.assertEqual(self.output[:4], [
            interface_output.close_sub(161, 76), encode_if_open_sub(593, 161, 76, 1),
            interface_output.set_hide(593, 23, False), interface_output.set_hide(593, 28, False),
        ])
        self.assertFalse(self.player.ui.contains_overlay(937))
        self.assertTrue(self.player.ui.contains_overlay(593))

    def test_closed_panel_ignores_crew_tab(self):
        self.button((937, 35), 1)
        self.assertEqual(self.player.varps.get_varbit(19152), 0)

    def test_switches_check_static_and_generated_children_after_frame_moves(self):
        self.board()
        for frame, child, stone in ((548, 81, 64), (164, 73, 52), (161, 76, 59)):
            with self.subTest(frame=frame):
                move_gameframe(self.player, frame)
                target = frame << 16 | child
                ui = self.player.ui
                for op, sub in ((1, -1), (1, 10), (1, 12), (2, 11)):
                    self.button((937, 1), op, sub)
                self.assertEqual(ui.overlays[target], 937)
                self.assertTrue(ui.has_event(937, 20, 52, IfEvent.Op1))
                self.assertFalse(ui.has_event(937, 20, 53, IfEvent.Op1))
                self.button((937, 1), 1, 11)
                self.assertEqual(ui.overlays[target], 593)
                self.assertEqual(self.output[-1], (
                    ServerProt.IF_SETEVENTS_V2, set_events(frame, stone, -1, -1, IfEvent.Op1)))
                self.assertNotIn(937, ui.events)
                self.assertEqual(self.player.varps.get_varbit(panel.VB_SIDEPANEL_VISIBLE), 0)
                self.button((593, 48), 1, 11)
                self.button((593, 48), 2)
                self.assertEqual(ui.overlays[target], 593)
                self.button((593, 48), 1)
                self.assertEqual(ui.overlays[target], 937)
                self.assertEqual(self.player.varps.get_varbit(panel.VB_SIDEPANEL_VISIBLE), 1)

    def test_tick_rechecks_panel_after_earlier_switch_and_logout(self):
        self.board()
        for child, tab in ((34, 1), (35, 2), (33, 0)):
            self.button((937, child), 1)
            self.assertEqual(self.player.varps.get_varbit(19152), tab)
        self.button((937, 35), 1, 0)
        self.button((937, 35), 2)
        self.player.incoming_packets = deque()
        for child, slot in ((1, 11), (35, -1), (25, 2)):
            (opcode, _), payload = if_buttonx(937 << 16 | child, 1, slot, -1)
            self.player.incoming_packets.append((opcode, payload))
        self.inputs.process(self.player)
        self.assertTrue(self.player.ui.contains_overlay(593))
        self.assertEqual(self.player.varps.get_varbit(19152), 0)
        self.assertEqual(self.player.sailing_boat.target_speed, 0)
        self.button((593, 48), 1)
        PlayerLogoutProcess({}, None).queue_logout(self.player)
        self.button((937, 35), 1)
        self.assertEqual(self.player.varps.get_varbit(19152), 0)
        self.assertFalse(self.player.ui.overlays)
        self.assertFalse(self.player.ui.events)

    def test_helm_requires_live_grant_and_speed_operation(self):
        from content.skills.sailing import sailing_helm as helm
        self.board()
        boat = self.player.sailing_boat
        self.player.varps.set_varbit(helm.VB_SIDEPANEL_MOVE_MODE, helm.MOVE_MODE_HELM_IDLE)
        with patch.object(helm, "_animate_sail_transition"):
            self.button((937, 25), 2, 2)
            self.button((937, 25), 1, 3)
            self.player.ui.set_events(937, 25, 2, 2, 0)
            self.button((937, 25), 1, 2)
            self.assertEqual(boat.target_speed, 0)
            panel.set_sidepanel_events(self.player, SLOOP_TYPE)
            self.button((937, 25), 1, 2)
            self.assertEqual(boat.target_speed, 96)
            gangplank._restore_shore_ui(self.player)
            self.button((937, 25), 1, 2)
            self.assertEqual(boat.target_speed, 96)
            self.assertTrue(self.player.ui.contains_overlay(593))

    def test_guest_and_preview_use_their_own_permissions(self):
        self.player.sailing_boat_type = RAFT_TYPE
        owner = SimpleNamespace(username="Captain", sailing_boat_type=SKIFF_TYPE)
        self.player.sailing_guest_boat = SimpleNamespace(guests=[self.player], rider_session=owner)
        panel.open_sidepanel(self.player, owner)
        self.button((937, 1), 1, 11)
        self.button((593, 48), 1)
        self.assertTrue(self.player.ui.has_event(937, 25, 40, IfEvent.Op4))
        self.player.sailing_guest_boat = None
        self.player._shipyard_boat_type = RAFT_TYPE
        panel.open_sidepanel(self.player, preview=True)
        self.button((937, 1), 1, 11)
        self.assertTrue(self.player.ui.contains_overlay(937))
        self.assertFalse(self.player.ui.has_event(937, 25, 17, IfEvent.Op1))
        self.assertFalse(self.player.ui.has_event(937, 25, 2, IfEvent.Op2))
        self.button((937, 34), 1)
        self.assertEqual(self.player.varps.get_varbit(19152), 1)

    def test_spyglass_closes_and_restores_current_tab(self):
        self.board()
        for group in (937, 593):
            if group == 593:
                self.button((937, 1), 1, 11)
            spyglass._close_cutscene_tabs(self.player)
            self.assertFalse(self.player.ui.contains_overlay(group))
            self.button((937, 35), 1)
            self.assertEqual(self.player.varps.get_varbit(19152), 0)
            spyglass._reopen_all_tabs(self.player)
            self.assertTrue(self.player.ui.contains_overlay(group))
            self.assertEqual(self.player.ui.has_event(937, 25, 52, IfEvent.Op1), group == 937)

    def test_picker_state_survives_move_and_expires_on_replacement(self):
        from api.combat.combat_manager.magic_rune_manager import MagicRuneManager
        from api.combat.combat_weapon.combat_equipment import EquipmentDefs
        from api.spells.magic_spell_registry import MagicSpellRegistry
        from api.spells_autocast.autocast_weapons import init_autocast_weapons
        from api.spells_runes.magic_rune_repos import init_rune_repositories
        from api.stats.stats import init_stats

        defs = self.server.entity_defs
        self.server.dumps_loader = self.loader
        spells = self.server.magic_spell_registry = MagicSpellRegistry().init(self.loader, defs)
        self.server.magic_rune_manager = MagicRuneManager(
            entity_defs=defs, **init_rune_repositories(self.loader, defs))
        self.server.autocast_weapons = init_autocast_weapons(spells, EquipmentDefs(defs), defs)
        self.player.stats = init_stats()
        self.player.worn = self.worn
        self.worn[3] = (1381, 1)
        self.backpack[0] = (558, 10)
        CombatTabPlugin().startup(self.bus, self.server)
        move_gameframe(self.player, 548)
        self.button((593, 23), 1)
        self.assertEqual(self.player.ui.overlays[548 << 16 | 81], 201)
        move_gameframe(self.player, 161)
        for op, slot in ((1, -1), (2, 0), (1, 59)):
            self.button((201, 1), op, slot)
        self.assertTrue(self.player.ui.contains_overlay(201))
        self.button((201, 1), 1, 0)
        self.assertTrue(self.player.ui.contains_overlay(593))
        self.button((593, 28), 1)
        self.button((201, 1), 1, 1)
        self.assertEqual(self.player.saved_autocast["staff"], (1, False))
        self.button((593, 23), 1)
        self.board()
        self.button((201, 1), 1, 1)
        self.button((593, 23), 1)
        self.button((593, 32), 1)
        self.assertEqual(self.player.varps.get_varp(172), 0)
        self.assertTrue(self.player.ui.contains_overlay(937))
        self.assertNotIn(201, self.player.ui.overlay_data)
        self.assertNotIn(201, self.player.ui.events)

    def test_browser_mirror_replays_panel_replacement(self):
        mirror = BrowserWidgetActions()

        def replay():
            for prot, payload in self.output:
                if kind := _UI_PACKET_TYPES.get(prot[0]):
                    mirror.record(kind, payload)
            self.output.clear()

        self.board()
        replay()
        switch = (937 << 16) | 1
        self.assertTrue(mirror.allows_action(switch, 1, 11, self.bus, self.player))
        for slot in (-1, 10, 12):
            self.assertFalse(mirror.allows_action(switch, 1, slot, self.bus, self.player))
        self.assertFalse(mirror.allows_action(937 << 16 | 25, 1, -1, self.bus, self.player))
        self.button((937, 1), 1, 11)
        replay()
        self.assertFalse(mirror.allows_action(switch, 1, 11, self.bus, self.player))
        self.assertTrue(mirror.allows_action(593 << 16 | 48, 1, -1, self.bus, self.player))
        if_close_sub(self.player, panel.SLOT_SIDE0)
        replay()
        self.assertFalse(mirror.overlays)

    def test_guest_save_after_logout_does_not_remount_combat(self):
        from unittest.mock import Mock
        from net.player_session import PlayerSession

        guest = PlayerSession("Passenger", 1, None, None, None, self.player.writer,
                              packet_writer=self.player.packet_writer, player_info_state=Mock(), ui=self.player.ui)
        guest.varps = self.player.varps
        guest.sailing_return_coords = (3050, 3193, 0)
        owner, _ = self.new_player("Captain")
        owner.sailing_boat_type = SKIFF_TYPE
        record = guest.sailing_guest_boat = SimpleNamespace(guests={guest}, rider_session=owner)
        panel.open_sidepanel(guest, owner)
        PlayerLogoutProcess({}, None).queue_logout(guest)
        self.output.clear()
        gangplank.SailingPersistence().save(guest)
        self.assertFalse(record.guests)
        self.assertEqual((guest.cur_x, guest.cur_z, guest.cur_level), guest.sailing_return_coords)
        self.assertFalse(guest.ui.overlays)
        self.assertEqual(self.output, [])
