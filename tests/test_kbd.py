"""KBD admission through the live object handlers, movement queue and area lifecycle."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.combat.combat_commons.types import CombatState
from api.combat.death.npc_death import process_deaths
from api.instances.instance_manager import InstanceManager
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import if_close_modals, resume_input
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
        self.regions = world.instance_regions = Mock()
        self.manager = world.instance_manager = self.server.instance_manager = InstanceManager(self.server)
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

    def pay(self, p, choice=1, access=1):
        self.lever(p, 5)
        for row in (1, access, choice):
            self.assertTrue(p.ui.contains_modal(219))
            dialogs._continue_chat(219, p, 1, row)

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
                self.assertFalse(is_delayed(player))
                self.ticks(2)
                if_close_modals(player)

    def test_defend_pose_during_cast_does_not_hide_the_landing_clear(self):
        from api.combat.combat_commons import ANIM_PRIO_DEFEND
        from api.player_output.output import _play_player_anim

        p = self.p
        self.pay(p)
        self.ticks(3)
        state = p.player_info_state
        state.prepare_tick()
        state.clear_pending()
        _play_player_anim(p, p.combat, 424, ANIM_PRIO_DEFEND)
        self.assertIsNone(state.pending_seq)
        self.ticks(3)
        self.assertEqual(state.pending_seq, (-1, 0))
        _play_player_anim(p, p.combat, 424, ANIM_PRIO_DEFEND)
        self.assertEqual(state.pending_seq, (424, 0))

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
            self.assertFalse(is_delayed(player) or self.manager.sessions)

    def test_landing_charges_once_after_spawn_and_saves_outside(self):
        p = self.p
        self.pay(p)
        self.lever(p, 5)
        dialogs._continue_chat(219, p, 1, 1)
        self.assertTrue(is_delayed(p))
        self.ticks(2)
        self.assertIsNotNone(self.locs.capture_loc(*ENTRANCE, 88))
        self.ticks(3)
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertFalse(self.manager.sessions or self.saves.save_all(p))
        self.ticks(1)
        self.assertEqual(self.inv[0], (COINS, FEE))
        self.assertNotIn(INV_BANK, p.invs)
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), LAIR)
        self.assertFalse(p.private_area.identity_regions)
        self.assertTrue(p.private_area.spec.multiway)
        self.assertIsNone(p.pending_chat)
        self.assertFalse(self.saves.save_all(p))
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
        self.assertEqual((drop.despawn_tick, other.despawn_tick), (-1, 300))
        self.manager.record_damage(first, p, 10)
        self.kill(first)
        self.kill(self.public)
        self.ticks(15)
        self.assertFalse(self.manager.npcs.is_live(one, first))
        self.assertIsNone(self.npcs.get(self.public.index))
        self.assertIs(self.npcs.get(second.index), second)
        self.ticks(1)
        self.assertIs(self.npcs.get(self.public.index), self.public)
        new, = self.manager.npcs.members(one.id)
        self.assertIs(new, first)
        self.assertTrue(self.manager.npcs.is_live(one, new))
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
        self.ticks(6)
        self.assertFalse(self.manager.sessions)
        self.assertEqual(self.inv[0], (COINS, FEE - 1))
        self.inv[0] = (COINS, FEE)
        self.lever(self.p, 5)
        self.p.cur_z += 1
        dialogs._continue_chat(219, self.p, 1, 1)
        self.assertFalse(is_delayed(self.p))
        self.assertEqual(self.inv[0], (COINS, FEE))

    def test_backpack_only_and_spawn_failure_preserves_payment(self):
        bank = get_inv(self.p, INV_BANK)
        bank[0] = (COINS, FEE)
        self.inv[0] = (COINS, FEE - 1)
        self.pay(self.p)
        self.ticks(6)
        self.assertIsNone(self.p.private_area)
        self.assertEqual(bank[0], (COINS, FEE))
        self.assertEqual(self.inv[0], (COINS, FEE - 1))
        self.inv[0] = (COINS, FEE)
        self.pay(self.p)
        with patch.object(self.manager.npcs, "spawn_at", return_value=None):
            self.ticks(6)
        self.assertEqual(self.inv[0], (COINS, FEE))
        self.assertFalse(self.manager.sessions or self.manager.owner_index)
        self.assertEqual((self.p.cur_x, self.p.cur_z, self.p.cur_level), ENTRANCE)

    def test_existing_fee_debt_recovers_once_even_if_inventory_was_full(self):
        save = {"kbd_fee_owed": FEE}
        p = self.p
        for i in range(len(self.inv)):
            self.inv[i] = (20, 1)
        self.saves.load_all(p, save)
        self.saves.after_varps(p, save)
        self.assertEqual(self.saves.save_all(p), save)
        self.inv[0] = None
        self.saves.after_varps(p, save)
        self.saves.after_varps(p, save)
        self.assertEqual(self.inv[0], (COINS, FEE))
        self.assertFalse(self.saves.save_all(p))

    def test_confirmation_rechecks_busy_health_and_funds(self):
        from api.config.refs import varbits

        for state in ("busy", "health", "coins"):
            p = self.player()
            inv = _get_inv(p)
            inv[0] = (COINS, FEE)
            self.lever(p, 5)
            for _ in range(2):
                dialogs._continue_chat(219, p, 1, 1)
            if state == "busy":
                p.varps.set_varbit(varbits.busy, 1)
            elif state == "health":
                p.hp = 0
            else:
                inv[0] = (COINS, FEE - 1)
            dialogs._continue_chat(219, p, 1, 1)
            self.ticks(6)
            self.assertFalse(is_delayed(p) or self.manager.sessions)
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
        self.assertFalse(self.manager.npcs.is_live(room, self.manager.npcs.members(room.id)[0]))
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
        self.assertFalse(self.manager.sessions)
        self.assertEqual(self.p.player_info_state.pending_seq, (-1, 0))
        self.assertFalse(self.saves.save_all(self.p))
        self.assertEqual(self.inv[0], (COINS, 2 * FEE))
        self.assertEqual((self.p.cur_x, self.p.cur_z, self.p.cur_level), ENTRANCE)

    def test_peek_counts_public_visitors_only(self):
        q, visitor = self.player(), self.player()
        self.pay(self.p)
        self.lever(q)
        self.ticks(6)
        with patch.object(self.manager, "_mes") as message:
            self.lever(visitor, 2)
            message.assert_called_once_with(visitor, "There is 1 player in the lair.")

    def test_name_join_requires_access_and_capacity_on_arrival(self):
        self.pay(self.p, access=2)
        self.ticks(6)
        room = self.p.private_area
        visitor = self.player()

        def request():
            self.lever(visitor, 5)
            dialogs._continue_chat(219, visitor, 1, 2)
            resume_input(visitor, "string", self.p.username)

        request()
        room.spec.max_players = 1
        self.ticks(6)
        self.assertIsNone(visitor.private_area)
        room.spec.max_players = 5
        request()
        room.access = "private"
        self.ticks(6)
        self.assertIsNone(visitor.private_area)
        room.access = "friends"
        request()
        self.ticks(6)
        self.assertIs(visitor.private_area, room)
        self.assertTrue(same_area(visitor, self.p))
        self.assertFalse(same_area(visitor, self.public))
        self.assertEqual(inv_count(_get_inv(visitor), COINS), 0)
        self.manager.handle_logout(self.p, self.server.tick)
        self.assertFalse(room.destroyed)
        self.manager.handle_logout(visitor, self.server.tick)
        self.assertTrue(room.destroyed)
        self.assertFalse(self.manager.owner_index or self.manager.sessions)

    def test_code_join_rechecks_access_then_shares_only_the_chosen_room(self):
        owner = self.p
        self.pay(owner, access=3)
        self.ticks(6)
        room = owner.private_area
        guest = self.player()

        def join():
            self.lever(guest, 5)
            dialogs._continue_chat(219, guest, 1, 3)
            resume_input(guest, "string", room.access_code)

        join()
        room.access_code = "ABCD" if room.access_code != "ABCD" else "EFGH"
        self.ticks(6)
        self.assertIsNone(guest.private_area)
        join()
        self.ticks(6)
        self.assertIs(guest.private_area, room)
        self.assertEqual(len(self.manager.npcs.members(room.id)), 1)
        self.assertEqual(inv_count(_get_inv(guest), COINS), 0)
        self.lever(owner, exit=True)
        self.ticks(6)
        self.assertIsNone(owner.private_area)
        self.assertIs(guest.private_area, room)
        self.lever(owner, 5)
        dialogs._continue_chat(219, owner, 1, 1)
        self.ticks(6)
        self.assertIs(owner.private_area, room)
        self.assertEqual(self.inv[0], (COINS, FEE))
        self.regions.allocate.assert_not_called()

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
        self.assertEqual(loot.despawn_tick, -1)
        self.assertTrue(loot.visible_to(p.username, room))
        self.assertFalse(loot.visible_to("another", room) or loot.visible_to(p.username))
        drop_from_inv(SimpleNamespace(server=self.server, equipment=Mock()), p, 0)
        dropped, = self.ground.find_at(*LAIR, area=room)
        self.assertFalse(self.ground.tick(305))
        self.assertEqual(self.ground.tick(306), [dropped])
        self.manager.handle_logout(p, self.server.tick)
        self.assertNotIn(loot.uid, self.ground._by_uid)
        self.assertIsNone(self.ground.add(COINS, 1, *LAIR, area=room))
