"""KBD admission through the live object handlers, movement queue and area lifecycle."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.bank.bank_storage import set_tab_size, tab_size
from api.combat.combat_commons.types import CombatState
from api.combat.death.npc_death import process_deaths
from api.instances.instance_manager import InstanceManager
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import if_close_modals
from content.bosses.kbd import spec
from content.bosses.kbd.instance import (
    COINS, ENTRANCE, FEE, KING, LAIR, OUTSIDE, SPAWN, KbdInstanceScript,
)
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import INV_BANK, _get_inv, get_inv, inv_count
from engine.game.loc_world import LocWorld
from engine.game.movement import clear_route, telejump
from engine.game.npc_world import NpcWorld
from engine.game.player_queue import is_delayed, process_queues
from engine.routefinder.collision_map import CollisionFlagMap
from engine.world import WorldState, current_world, same_area, world_scope
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession


class KingBlackDragon(TestCase):
    def setUp(self):
        self.enterContext(world_scope(WorldState()))
        self.enterContext(patch("engine.game.inv._STACKABLE", {COINS}))
        world = current_world()
        self.bus = world.bus = EventBus()
        self.collision = CollisionFlagMap()
        self.locs = LocWorld(self.collision, {})
        self.locs.loc_angles = {(*ENTRANCE, 1816): (4, 3), (*LAIR, 1817): (4, 3)}
        self.npcs = NpcWorld(self.collision)
        self.public = self.npcs.spawn(KING, *SPAWN, 0)
        self.saves = PersistenceRegistry()
        coins = SimpleNamespace(stackable=True, certtemplate=-1, raw={})
        self.ground = world.ground_objs = GroundObjRegistry({COINS: coins})
        self.server = SimpleNamespace(
            _players=world._players, npc_world=self.npcs, loc_world=self.locs, bus=self.bus,
            persistence_registry=self.saves, ground_objs=self.ground, tick=0,
            entity_defs=SimpleNamespace(objs={COINS: coins}),
        )
        self.regions = Mock()
        self.manager = world.instance_manager = self.server.instance_manager = InstanceManager(
            self.regions, self.server)
        self.script = KbdInstanceScript()
        self.script.startup(self.bus, self.server)
        self.p = self.player()
        self.inv = _get_inv(self.p)
        self.inv[0] = (COINS, 2 * FEE)

    def player(self):
        index = len(self.server._players) + 1
        p = PlayerSession(f"visitor{index}", index, None, None, None, Mock(), fully_ready=True,
                          packet_writer=Mock(), player_info_state=PlayerInfoState(index))
        self.server._players[index] = p
        p.cur_x, p.cur_z, p.cur_level = ENTRANCE
        p.ui = InterfaceState(self.bus)
        p.combat = CombatState()
        p.varps = Mock(flush_changed=lambda: (), varps={})
        bits = {}
        p.varps.get_varbit.side_effect = lambda key: bits.get(key, 0)
        p.varps.set_varbit.side_effect = bits.__setitem__
        p._collision_ref = self.collision
        return p

    def ticks(self, n):
        for _ in range(n):
            self.server.tick += 1
            tick = self.server.tick
            self.locs.process_reverts(tick, ())
            self.npcs.process_world_main(tick)
            self.npcs.process_tick()
            for p in self.server._players.values():
                process_queues(p)
            self.manager.tick_reclaim(tick)

    def lever(self, p, op=1, *, exit=False):
        x, z, _ = LAIR if exit else ENTRANCE
        self.bus.publish(f"loc_op{op}", 1817 if exit else 1816, session=p, info=dict(x=x, z=z))

    def pay(self, p, choice=1):
        self.lever(p, 5)
        self.assertTrue(p.ui.contains_modal(219))
        dialogs._continue_chat(219, p, 1, choice)

    def kill(self, boss):
        boss.hp, boss.dead = 0, True
        process_deaths(self.server, {KING: SimpleNamespace(respawn_ticks=16)}, (), [boss])

    def test_pull_release_reaches_both_clients_and_public_observer(self):
        from net.browser_server import browser_player_position
        from net.player_masks import encode_sequence

        observer = self.player()
        observer.cur_x, observer.cur_z, observer.cur_level = LAIR
        for paid in (False, True):
            player = self.player()
            _get_inv(player)[0] = (COINS, FEE)
            info = player.player_info_state
            for leaving in (False, True):
                if paid and not leaving:
                    self.pay(player)
                else:
                    self.lever(player, exit=leaving)
                for tick, expected in enumerate((2140, None, 714, None, None, -1), 1):
                    self.ticks(1)
                    self.assertEqual(info.pending_seq, None if expected is None else (expected, 0),
                                     (paid, leaving, tick))
                    info.prepare_tick()
                    if tick == 6:
                        self.assertEqual(encode_sequence(info.pending_seq), b"\xff\xff\x00")
                        self.assertTrue(info.render_teleport)
                    info.clear_pending()
                    if tick >= 3:
                        for viewer in (None, observer):
                            if viewer and (leaving or paid):
                                continue
                            snapshot = browser_player_position(player, 0, observer=viewer)
                            self.assertEqual(snapshot["action"]["seqId"], -1 if tick == 6 else 714)
                self.assertFalse(is_delayed(player) or player.combat.teleporting)
                self.ticks(2)
                if_close_modals(player)

    def test_cast_cancellation_releases_only_its_own_animation(self):
        for replaced in (False, True):
            player = self.player()
            _get_inv(player)[0] = (COINS, FEE)
            self.pay(player)
            self.ticks(3)
            state = player.player_info_state
            state.prepare_tick()
            state.clear_pending()
            if replaced:
                state.set_sequence(836)
            clear_route(player)
            self.ticks(4)
            self.assertEqual(state.pending_seq, (836 if replaced else -1, 0))
            self.assertEqual(inv_count(_get_inv(player), COINS), FEE)
            self.assertFalse(player.combat.teleporting or is_delayed(player) or self.manager.sessions)

    def test_landing_order_double_click_and_warning(self):
        p = self.p
        event = Mock()
        self.bus.subscribe_unbound("diary_task", lambda **_: event(p.private_area, p.pending_chat))
        self.pay(p)
        self.lever(p, 5)
        dialogs._continue_chat(219, p, 1, 1)
        self.assertEqual(self.inv[0], (COINS, FEE))
        self.assertNotIn(INV_BANK, p.invs)
        self.assertTrue(is_delayed(p))
        self.ticks(1)
        self.assertTrue(p.combat.teleporting)
        self.assertEqual(p.player_info_state.pending_seq, (2140, 0))
        self.ticks(1)
        self.assertIsNotNone(self.locs.capture_loc(*ENTRANCE, 88))
        self.ticks(1)
        self.assertEqual(p.player_info_state.pending_seq, (714, 0))
        self.ticks(2)
        self.assertFalse(self.manager.sessions)
        event.assert_not_called()
        self.ticks(1)
        self.assertFalse(p.combat.teleporting or is_delayed(p))
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), LAIR)
        room = p.private_area
        self.assertIsNone(room.region)
        self.assertTrue(room.spec.multiway)
        event.assert_called_once_with(room, p.pending_chat)
        self.assertFalse(p.pending_chat.continued)
        self.assertEqual(p.varps.get_varbit(6323), 1)
        self.ticks(1)
        iface, child = dialogs.MESSAGEBOX_CONTINUE
        dialogs._continue_chat(iface, p, child, -1)
        self.assertFalse(p.pending_chat.continued)
        self.ticks(1)
        self.assertTrue(p.pending_chat.continued)
        dialogs._continue_chat(iface, p, child, -1)
        self.assertIsNone(p.pending_chat)
        self.assertEqual(self.saves.save_all(p), {"wilderness_kbd_entry": True})
        save = p.to_save_dict()
        self.assertEqual((save["cur_x"], save["cur_z"], save["cur_level"]), OUTSIDE)
        self.regions.allocate.assert_not_called()

    def test_public_pair_and_two_personal_lairs_respawns_drops_and_exit(self):
        p, q, a, b = self.p, self.player(), self.player(), self.player()
        _get_inv(q)[0] = (COINS, FEE)
        self.lever(a)
        self.lever(b)
        self.pay(p)
        self.pay(q)
        self.ticks(8)
        for visitor in (a, b):
            self.assertIsNone(visitor.private_area)
            self.assertTrue(same_area(visitor, self.public))
            self.assertEqual(visitor.to_save_dict()["cur_z"], LAIR[1])
        one, two = p.private_area, q.private_area
        first, = self.manager.npcs.members(one.id)
        second, = self.manager.npcs.members(two.id)
        self.assertEqual((first.cur_x, first.cur_z), SPAWN)
        self.assertEqual((second.cur_x, second.cur_z), SPAWN)
        self.assertFalse(same_area(p, second) or same_area(q, first) or same_area(a, first))
        self.assertTrue(same_area(p, first) and same_area(q, second))
        drop = self.ground.add(COINS, 3, *LAIR, area=one)
        other = self.ground.add(COINS, 5, *LAIR, area=two, despawn_ticks=300)
        self.assertEqual((drop.despawn_tick, other.despawn_tick), (3000, 300))
        self.manager.record_damage(first, p, 10)
        self.kill(first)
        self.kill(self.public)
        self.ticks(15)
        self.assertFalse(self.manager.npcs.members(one.id))
        self.assertIsNone(self.npcs.get(self.public.index))
        self.assertIs(self.npcs.get(second.index), second)
        self.ticks(1)
        self.assertIs(self.npcs.get(self.public.index), self.public)
        new, = self.manager.npcs.members(one.id)
        self.assertIsNot(new, first)
        self.assertEqual(self.manager.kill_bests, {(p.username, "kbd"): 2})
        self.assertFalse(one.damage_contributions.damage_by_player(p.username))
        self.kill(new)
        if_close_modals(p)
        self.lever(p, exit=True)
        self.ticks(2)
        self.assertIsNotNone(one.loc_world.capture_loc(*LAIR, 88))
        self.assertIsNotNone(two.loc_world.capture_loc(*LAIR, 1817))
        self.assertIsNotNone(self.locs.capture_loc(*LAIR, 1817))
        self.ticks(4)
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), OUTSIDE)
        self.assertTrue(one.destroyed)
        self.assertNotIn(drop.uid, self.ground._by_uid)
        self.assertIn(other.uid, self.ground._by_uid)
        self.manager.handle_logout(q, self.server.tick)
        self.assertTrue(two.destroyed)
        self.lever(a, exit=True)
        self.ticks(17)
        self.assertEqual((a.cur_x, a.cur_z, a.cur_level), OUTSIDE)
        self.assertFalse(self.manager.sessions or self.manager._scheduled or self.ground._by_uid)
        self.assertEqual(list(self.npcs.npcs.values()), [self.public])
        self.regions.allocate.assert_not_called()

    def test_decline_shortfall_and_moved_confirmation(self):
        self.pay(self.p, 2)
        self.assertEqual(self.inv[0], (COINS, 100000))
        self.inv[0] = (COINS, FEE - 1)
        self.pay(self.p)
        self.assertFalse(is_delayed(self.p))
        self.assertEqual(self.inv[0], (COINS, FEE - 1))
        self.inv[0] = (COINS, FEE)
        self.lever(self.p, 5)
        self.p.cur_z += 1
        dialogs._continue_chat(219, self.p, 1, 1)
        self.assertFalse(is_delayed(self.p))
        self.assertEqual(self.inv[0], (COINS, FEE))

    def test_split_payment_refund_on_spawn_failure(self):
        p = self.p
        self.inv[0] = (COINS, 123)
        bank = get_inv(p, INV_BANK)
        bank[0] = (COINS, FEE - 123)
        set_tab_size(p, 1, 1)
        self.pay(p)
        self.assertFalse(inv_count(bank, COINS) or inv_count(self.inv, COINS))
        with patch.object(self.manager.npcs, "spawn_at", return_value=None):
            self.ticks(6)
        self.assertEqual(inv_count(self.inv, COINS), 123)
        self.assertEqual(inv_count(bank, COINS), FEE - 123)
        self.assertEqual(tab_size(p, 1), 1)
        self.assertFalse(self.manager.sessions or self.saves.save_all(p))
        self.assertEqual(p.player_info_state.pending_teleport, (False, 0, 1, 0))

    def test_cancel_refund_and_mid_pull_save_recover_only_once(self):
        p = self.p
        self.pay(p)
        self.ticks(3)
        save = self.saves.save_all(p)
        self.assertEqual(save, {"kbd_fee_owed": FEE})
        clear_route(p)
        self.ticks(6)
        self.assertFalse(p.combat.teleporting or self.manager.sessions)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertFalse(self.saves.save_all(p))
        q = self.player()
        self.saves.load_all(q, save)
        self.saves.after_varps(q, save)
        self.saves.after_varps(q, save)
        self.assertEqual(inv_count(_get_inv(q), COINS), FEE)
        self.assertFalse(self.saves.save_all(q))

    def test_confirmation_rechecks_busy_health_and_funds(self):
        from api.config.refs import varbits

        for state in ("busy", "health", "coins"):
            p = self.player()
            inv = _get_inv(p)
            inv[0] = (COINS, FEE)
            self.lever(p, 5)
            if state == "busy":
                p.varps.set_varbit(varbits.busy, 1)
            elif state == "health":
                p.hp = 0
            else:
                inv[0] = (COINS, FEE - 1)
            dialogs._continue_chat(219, p, 1, 1)
            self.assertFalse(is_delayed(p))
            self.assertEqual(inv[0], (COINS, FEE - (state == "coins")))

    def test_destroy_during_start_does_not_spawn_or_charge(self):
        def end(instance_id, **kwargs):
            self.manager.destroy(self.manager.sessions[instance_id])

        self.bus.subscribe_unbound("instance_started", end)
        self.pay(self.p)
        self.ticks(6)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertFalse(self.manager.sessions)
        self.assertEqual(list(self.npcs.npcs.values()), [self.public])

    def test_transfer_during_join_cannot_overwrite_destination_or_keep_debit(self):
        def move(player, **kwargs):
            telejump(player, 3222, 3218, 0)

        self.bus.subscribe_unbound("instance_player_join", move)
        self.pay(self.p)
        self.ticks(6)
        self.assertEqual((self.p.cur_x, self.p.cur_z), (3222, 3218))
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertIsNone(self.p.private_area)
        self.assertFalse(self.manager.sessions)
        self.assertEqual(list(self.npcs.npcs.values()), [self.public])

    def test_death_during_pull_and_after_landing_cancels_pending_work(self):
        p = self.p
        self.pay(p)
        p.combat.dying_ticks = 2
        self.ticks(6)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        p.combat.dying_ticks = -1
        self.pay(p)
        self.ticks(6)
        self.bus.publish_unbound("player_death_finish", session=p)
        self.ticks(4)
        self.assertFalse(self.manager.sessions or self.manager._scheduled)
        self.assertEqual(self.inv[0], (COINS, FEE))

    def test_teleport_cleanup_after_respawn(self):
        self.pay(self.p)
        self.ticks(6)
        room = self.p.private_area
        self.kill(*self.manager.npcs.members(room.id))
        self.ticks(15)
        self.assertFalse(self.manager.npcs.members(room.id))
        self.ticks(1)
        boss, = self.manager.npcs.members(room.id)
        telejump(self.p, *OUTSIDE)
        self.manager.sync_area(self.p)
        self.assertTrue(room.destroyed)
        self.assertIsNone(self.npcs.get(boss.index))

    def test_same_map_spell_ends_private_visit_without_readmitting(self):
        from engine.game.teleport import land_teleport
        self.pay(self.p)
        self.ticks(6)
        room = self.p.private_area
        self.assertTrue(land_teleport(self.p, 2270, 4681, 0))
        self.manager.sync_area(self.p)
        self.assertTrue(room.destroyed)
        self.assertIsNone(self.p.private_area)

    def test_logout_in_flight_releases_hold_and_returns_coins(self):
        from engine.process.player_logout_process import PlayerLogoutProcess
        self.pay(self.p)
        self.ticks(3)
        self.p.player_info_state.clear_pending()
        logout = PlayerLogoutProcess(self.server._players, Mock())
        logout.queue_logout(self.p)
        self.ticks(5)
        self.assertFalse(self.p.combat.teleporting or self.manager.sessions)
        self.assertEqual(self.p.player_info_state.pending_seq, (-1, 0))
        self.assertFalse(self.saves.save_all(self.p))
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertEqual((self.p.cur_x, self.p.cur_z, self.p.cur_level), OUTSIDE)

    def test_lair_diary_restores_and_reentry_does_not_duplicate_credit(self):
        self.lever(self.p)
        self.ticks(6)
        q = self.player()
        self.saves.load_all(q, self.saves.save_all(self.p))
        q.varps.set_varbit(6323, 1)
        self.lever(q)
        self.ticks(6)
        self.assertEqual(q.varps.get_varbit(6323), 1)
        self.assertEqual(q.cur_z, LAIR[1])

    def test_protection_matrix_and_shock_drain(self):
        for shield, prayer, fire, special in (
            (False, False, (65, 50, 0), 50), (False, True, (20, 5, 0), 15),
            (True, False, (15, 0, 0), 10), (True, True, (15, 0, 0), 10),
        ):
            for tier in range(3):
                self.assertEqual(spec.breath_max(False, shield, prayer, tier), fire[tier])
                self.assertEqual(spec.breath_max(True, shield, prayer, tier), special)
        p = self.p
        p.stats = {i: [i + 1, 0] for i in range(24)}
        p.worn = [None] * 14
        effect = SimpleNamespace(npc=self.public, session=p, tick=20, run=Mock())
        with patch.object(spec.random, "randint", return_value=1), patch.object(
                spec.random, "randrange", return_value=0) as roll:
            spec.breath(effect, spec.SHOCK)
            roll.assert_called_once_with(2)
            self.assertEqual([p.stats[i][0] for i in range(6)], [1, 1, 1, 4, 3, 4])
            p.worn[5] = (1540, 1)
            spec.breath(effect, spec.ICE)
            roll.assert_called_with(8)
            self.assertEqual(p.combat.frozen_until, 30)
            spec.breath(effect, spec.POISON)
            effect.run.assert_called_with(spec.Poison(damage=8))
        effect.run.reset_mock()
        with patch.object(spec.random, "randint", return_value=0):
            spec.breath(effect, spec.POISON)
        self.assertEqual(effect.run.call_count, 2)

    def test_real_swing_queues_first_breath_and_absorbs_one_charge(self):
        from api.bosses.runtime.boss_combat import npc_swing_spec, register
        from api.combat.combat_commons.dragonfire_protection import shield_charges
        from content.items.dragonfire_shield import DragonfireShield
        self.server.combat_system = Mock()
        DragonfireShield().startup(self.bus, self.server)
        p = self.p
        p.worn = [None] * 14
        p.worn[5] = (11284, 1)
        p.cur_x, p.cur_z = SPAWN[0], SPAWN[1] - 6
        defs = SimpleNamespace(attack_style="melee", attack_range=1)
        register(None, spec.spec, "kbd", [KING], {KING: defs})
        entry = current_world().encounters.lookup(KING)
        self.assertEqual(defs.attack_range, 8)
        with patch("api.bosses.runtime.boss_fx._broadcast_proj_anim") as sent, patch(
                "content.items.dragonfire_shield.after_equipment_change"), patch.object(
                spec.random, "randint", return_value=4):
            npc_swing_spec(None, p, p.combat, self.public, defs, 100, entry)
        projectile = sent.call_args.args[1]
        self.assertEqual((projectile.source_index, projectile.target_index, projectile.end_time),
                         (self.public.index + 1, -p.player_index - 1, 100))
        self.assertIs(sent.call_args.kwargs["target"], p)
        self.assertEqual(self.public.anim_id, 84)
        self.assertEqual(shield_charges(p.worn[5]), 1)
        self.assertEqual(p.worn[5][0], 11283)
        hit, = p.combat.incoming_hits
        self.assertEqual((hit.damage, hit.land_tick), (4, 104))
        self.assertEqual(self.public.action_delay, 104)

    def test_bank_only_multiple_tabs_over_capacity_and_failed_start(self):
        p = self.p
        self.inv[0] = None
        p.bank_capacity = 1
        bank = get_inv(p, INV_BANK)
        bank[0], bank[1], bank[2] = (COINS, 100), (COINS, FEE - 100), (20, 1)
        set_tab_size(p, 1, 1)
        set_tab_size(p, 2, 1)
        before = bank.slots.copy(), bank.modified.copy()
        with patch("content.generic.locs.levers.obstacle_runner.run", return_value=None), self.assertLogs(
                "content.bosses.kbd.instance", "ERROR"):
            self.pay(p)
        self.assertEqual((bank.slots, bank.modified), before)
        self.assertEqual((tab_size(p, 1), tab_size(p, 2)), (1, 1))
        self.assertEqual(inv_count(bank, COINS), FEE)
        self.assertEqual(inv_count(bank, 20), 1)
        self.assertFalse(self.saves.save_all(p) or self.manager.sessions)
        self.pay(p)
        self.ticks(6)
        self.assertTrue(p.private_area)
        self.assertEqual(inv_count(bank, COINS), 0)
        self.assertEqual(inv_count(bank, 20), 1)

    def test_reset_replays_only_the_down_lever_and_preserves_placement_identity(self):
        zone = ENTRANCE[0] >> 3, ENTRANCE[1] >> 3, 0
        updates = current_world().zone_updates
        for _ in range(2):
            original = self.locs.capture_loc(*ENTRANCE, 1816)
            self.lever(self.player())
            self.ticks(2)
            down, = dict(self.locs.visual_changes(zone)).values()
            self.assertEqual(down["id"], 88)
            updates.clear_pending()
            self.ticks(4)
            self.assertEqual([data["loc_id"] for key, op, data in updates.pending
                              if key == zone and op == "loc_add"], [1816])
            self.assertFalse(original.active)
            self.assertTrue(self.locs.capture_loc(*ENTRANCE, 1816).active)
            self.assertFalse(dict(self.locs.visual_changes(zone)))
            self.assertFalse(dict(self.locs.visual_changes()))

        # A server placement has no equivalent in the map loaded on reset.
        self.locs.place_loc(*ENTRANCE, 1817, 4, 3)
        self.locs.swap_if_live(*ENTRANCE, 1817, 88, duration=4)
        self.ticks(4)
        restored, = dict(self.locs.visual_changes(zone)).values()
        self.assertEqual(restored["id"], 1817)

    def test_teleport_validator_and_down_lever_reject_stale_prompts(self):
        current_world().teleport_validators.append(lambda *args: "You cannot teleport.")
        self.pay(self.p)
        current_world().teleport_validators.clear()
        self.lever(self.p, 5)
        self.lever(self.player())
        self.ticks(2)
        dialogs._continue_chat(219, self.p, 1, 1)
        self.ticks(4)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertFalse(self.manager.sessions)
        self.assertIsNotNone(self.locs.capture_loc(*ENTRANCE, 1816))

    def test_teleport_away_mid_pull_never_saves_the_lever_destination(self):
        self.pay(self.p)
        self.ticks(2)
        telejump(self.p, 3222, 3218, 0)
        self.manager.handle_logout(self.p, self.server.tick)
        self.ticks(6)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertEqual((self.p.cur_x, self.p.cur_z), (3222, 3218))
        self.assertFalse(self.manager.sessions or self.saves.save_all(self.p))

    def test_public_player_drop_reveals_after_one_minute_and_expires_after_three(self):
        from api.inv_plugin.combat_equipment_ops import drop_from_inv

        self.lever(self.p)
        self.ticks(6)
        drop_from_inv(SimpleNamespace(server=self.server, equipment=Mock()), self.p, 0)
        stack, = self.ground.find_at(*LAIR)
        self.assertTrue(stack.visible_to(self.p.username))
        self.assertFalse(stack.visible_to("another"))
        self.ground.tick(106)
        self.assertTrue(stack.visible_to("another"))
        self.assertFalse(self.ground.tick(305))
        self.assertEqual(self.ground.tick(306), [stack])

    def test_real_death_hook_and_inventory_drop_use_separate_expiry_and_ownership(self):
        from weakref import ref

        from api.combat.death.npc_death_hooks import NpcDeathHooks
        from api.inv_plugin.combat_equipment_ops import drop_from_inv
        from content.drops.npc_drop_table_kill_hook import NpcDropTableKillHook

        self.server.npc_death_hooks = NpcDeathHooks()
        self.server.npc_death_hooks.add_kill_hook(NpcDropTableKillHook(self.server))
        self.server.drop_table_registry = Mock()
        self.server.drop_table_registry.roll.return_value = [(COINS, 100)]
        p = self.p
        self.pay(p)
        self.ticks(6)
        room = p.private_area
        boss, = self.manager.npcs.members(room.id)
        boss.killer_ref, boss.dead, boss.hp = ref(p), True, 0
        process_deaths(self.server, {KING: SimpleNamespace(respawn_ticks=16)}, (p,), [boss])
        self.server.drop_table_registry.roll.assert_called_once_with(KING)
        loot, = self.ground.find_at(*SPAWN, 0, area=room)
        self.assertEqual(loot.despawn_tick, 3006)
        self.assertTrue(loot.visible_to(p.username, room))
        self.assertFalse(loot.visible_to("another", room) or loot.visible_to(p.username))
        drop_from_inv(SimpleNamespace(server=self.server, equipment=Mock()), p, 0)
        dropped, = self.ground.find_at(*LAIR, area=room)
        self.assertFalse(self.ground.tick(305))
        self.assertEqual(self.ground.tick(306), [dropped])
        self.assertEqual(self.ground.tick(3006), [loot])
        self.manager.handle_logout(p, self.server.tick)
        self.assertIsNone(self.ground.add(COINS, 1, *LAIR, area=room))

    def test_offline_overflow_saves_debt_and_pays_once_to_owner(self):
        from api.config.refs import varbits
        p = self.p
        self.inv[0] = (COINS, FEE)
        self.pay(p)
        self.ticks(2)
        for i in range(len(self.inv)):
            self.inv[i] = (20, 1)
        p.varps.set_varbit(varbits.ironman, 2)
        p.logged_in = False
        clear_route(p)
        data = self.saves.save_all(p)
        self.assertEqual(data, {"kbd_fee_owed": FEE})
        self.assertFalse(self.ground._by_uid)
        p.logged_in = True
        self.saves.load_all(p, data)
        self.saves.after_varps(p, data)
        self.saves.after_varps(p, data)
        stack, = self.ground.find_at(*OUTSIDE)
        self.assertEqual((stack.receiver, stack.count), (p.username, FEE))
        self.assertFalse(self.saves.save_all(p))
