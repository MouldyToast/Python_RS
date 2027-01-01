"""Same map, same tile, distinct owners. Exercise real registries and observer encoders."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState, IncomingHit, PendingHit
from api.combat.combat_scripts.combat_pvn import _select_target
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.combat.hit.player_hit_processor import apply_incoming_hits
from api.instances.instance_manager import InstanceManager
from api.npc.npc_info import NpcInfoState, encode_npc_info_for
from api.player_output.map_effects import spotanim_map
from api.player_output.output import _send_proj_anim
from content.bosses.vorkath.instance import VorkathInstanceScript
from content.bosses.vorkath.mechanics import BREATH_TRAVEL, VorkathSpecial, dragonfire_bomb
from content.skills.firemaking.fires import place_fire
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.game.movement import occupy_player_tile, telejump
from engine.game.npc_activity import active_indices
from engine.game.npc_world import NpcWorld
from engine.interact.interaction_ops import player_target_present
from engine.process.player_area_processor import process_player_areas
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor, scene_rebuild_for
from engine.process.player_post_tick_process import prepare_player_info
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.routefinder.collision_flags import BLOCK_NPCS, BLOCK_TILE, LOC
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.line_validator import has_line_of_sight, has_line_of_walk
from engine.world import current_world, world_scope, WorldState
from net.browser_server import visible_browser_npc, visible_browser_obj, visible_ground_items
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry
from net.player_session import PlayerSession


X, Z = 2272, 4054


def contexts(player):
    return [call.kwargs.get("context", "") for call in player.packet_writer.send_raw.call_args_list]


class PrivateAreas(TestCase):
    def setUp(self):
        self.enterContext(world_scope(WorldState()))
        world = current_world()
        self.base = CollisionFlagMap()
        for x in range(2258, 2287):
            for z in range(4052, 4079):
                self.base.set(x, z, 0, 0)
        self.npcs = NpcWorld(self.base)
        self.public = self.npcs.spawn(8058, 2269, 4062, 0)
        self.ground = world.ground_objs = GroundObjRegistry({
            995: SimpleNamespace(stackable=True, certtemplate=-1)})
        self.locs = LocWorld(self.base, {99: dict(width=1, length=1, block_walk=2,
                                                 block_range=True, break_route_finding=False)})
        self.server = SimpleNamespace(npc_world=self.npcs, loc_world=self.locs, ground_objs=self.ground,
                                      _players=world._players, bus=EventBus(), tick=100,
                                      entity_defs=SimpleNamespace(objs={}), persistence_registry=Mock(),
                                      combat_system=Mock())
        self.regions = world.instance_regions = Mock()
        self.manager = world.instance_manager = self.server.instance_manager = InstanceManager(self.server)
        self.zones = PlayerZoneUpdateProcessor(self.locs)
        self.build = PlayerBuildAreaProcessor(None)
        self.registry = PlayerRegistry()
        self.script = VorkathInstanceScript()
        self.script.startup(self.server.bus, self.server)
        self.a, self.b, self.outside, self.friend = self.players = [self.player(i) for i in range(1, 5)]
        self.outside.cur_z = Z - 2
        for player in (self.a, self.b, self.outside):
            process_player_areas(player)
        self.one, self.two = self.a.private_area, self.b.private_area
        self.manager.finalize_entry(self.friend, self.one)
        self.first, = self.manager.npcs.members(self.one.id)
        self.second, = self.manager.npcs.members(self.two.id)
        self.regions.allocate.assert_not_called()

    def player(self, index):
        name = f"player{index}"
        info = PlayerInfoState(index, name, self.registry)
        p = PlayerSession(name, index, None, None, None, Mock(), fully_ready=True,
                          packet_writer=Mock(), player_info_state=info)
        self.registry.register(index, info)
        p.npc_info_state = NpcInfoState()
        p.combat = CombatState()
        p.varps = Mock(flush_changed=lambda: ())
        p.varps.get_varp.return_value = 215
        p.cur_x = p.build_center_x = X
        p.cur_z = p.build_center_z = Z
        p._collision_ref = self.base
        self.server._players[index] = p
        return p

    def tick(self, tick):
        self.server.tick = tick
        self.manager.process_tick(tick)

    def test_boundary_membership_does_not_use_copy_admission_or_indexes(self):
        m = self.manager
        self.assertFalse(m.owner_index)
        self.assertIs(m.session_for_member_name(self.friend.username, "vorkath"), self.one)
        self.assertEqual(m.join(self.a, self.one, force_access=True)[0], "failed")
        self.assertEqual(m.create(self.outside, "vorkath", 100)[0], "failed")
        self.regions.allocate.assert_not_called()
        self.assertIs(m.session_for_player(self.a), self.one)
        self.assertIsNone(m.session_for_player(self.outside))

        left, joined = Mock(), Mock()
        self.server.bus.subscribe_unbound("instance_player_leave", left)
        self.server.bus.subscribe_unbound("instance_player_join", joined)
        for _ in range(2):
            m.finalize_entry(self.friend, self.two)
            m.sync_area(self.friend)
        left.assert_called_once()
        joined.assert_called_once()
        self.assertEqual(self.one.occupants, {self.a.username})
        self.assertEqual(self.two.occupants, {self.b.username, self.friend.username})
        self.assertIs(self.two.players[self.friend.username], self.friend)
        self.assertFalse(hasattr(m, "player_index"))

    def test_reused_login_slot_and_name_cannot_inherit_or_evict_another_fight(self):
        m = self.manager
        old = self.b
        replacement = self.player(5)
        del self.server._players[5]
        replacement.username = old.username
        replacement.player_index = old.player_index
        self.server._players[old.player_index] = replacement
        self.assertIsNone(m.session_for_player(replacement))
        m.sync_area(replacement)
        current = replacement.private_area
        self.assertIsNot(current, self.two)
        m.leave(old, current)
        self.tick(101)
        self.assertTrue(self.two.destroyed)
        self.assertFalse(self.two.occupants or self.two.players)
        self.assertIsNone(old.private_area)
        m.handle_logout(old)
        self.assertIs(m.session_for_player(replacement), current)
        self.assertIs(current.players[old.username], replacement)
        self.assertEqual(len(m.npcs.members(current.id)), 1)

    def test_repeated_death_and_logout_retire_one_sleeper_once(self):
        m = self.manager
        ended, left = Mock(), Mock()
        self.server.bus.subscribe_unbound("instance_ended", ended)
        self.server.bus.subscribe_unbound("instance_player_leave", left)
        for _ in range(3):
            m.sync_area(self.b)
        self.assertEqual(m.npcs.members(self.two.id), (self.second,))
        for _ in range(2):
            self.server.bus.publish_unbound("player_death_finish", session=self.b)
        m.handle_logout(self.b)
        ended.assert_called_once()
        left.assert_called_once()
        self.assertFalse(self.two.occupants or self.two.players)
        self.assertFalse(m.npcs.members(self.two.id))
        self.assertIsNone(self.b.private_area)
        self.assertIs(self.npcs.get(self.public.index), self.public)

    def test_same_tick_actor_snapshots_and_stationary_transfer(self):
        for actor in (self.first, self.second, self.public):
            self.assertEqual(actor.last_direction, 6)
            self.assertIsNone(actor.face_angle)
            self.assertFalse(actor.has_extended_info())
        snapshot = self.npcs.prepare_updates([(X, Z, 0, 15)])
        for p in self.players:
            prepare_player_info(p, self.registry)
        self.registry.prepare()
        for p, expected in zip(self.players, (self.first, self.second, self.public, self.first)):
            encode_npc_info_for(p, snapshot)
            self.assertEqual(list(p.npc_info_state.high_res), [expected.index])
            self.assertIs(visible_browser_npc(p, self.server, expected.index), expected)
            self.assertEqual(active_indices(self.npcs, [p]), {expected.index})
        self.assertEqual([n.type_id for n in self.npcs.npcs.values()], [8058, 8059, 8059])
        self.assertEqual([self.a.player_info_state._should_add_to_high_res(p.player_info_state)
                          for p in self.players], [False, False, False, True])
        self.assertFalse(player_target_present(self.a, self.server._players, 2, self.b))
        self.assertFalse(player_target_present(self.a, self.server._players, 2, self.b, require_visible=False))
        self.assertTrue(player_target_present(self.a, self.server._players, 4, self.friend, require_visible=False))
        self.manager.finalize_entry(self.friend, self.two)
        self.assertIsNone(visible_browser_npc(self.friend, self.server, self.first.index))
        encode_npc_info_for(self.friend, snapshot)
        self.assertEqual(list(self.friend.npc_info_state.high_res), [self.second.index])
        prepare_player_info(self.friend, self.registry)
        self.assertFalse(self.a.player_info_state._should_add_to_high_res(self.friend.player_info_state))
        self.assertTrue(self.b.player_info_state._should_add_to_high_res(self.friend.player_info_state))
        self.friend.cur_level = 1
        prepare_player_info(self.friend, self.registry)
        self.assertFalse(self.b.player_info_state._should_add_to_high_res(self.friend.player_info_state))

    def test_effect_audience_and_one_roll_for_bomb(self):
        for p in self.players:
            p.packet_writer.reset_mock()
        spotanim_map(self.a, 131, X, Z)
        _send_proj_anim(self.a, 1481, BREATH_TRAVEL, 120, 0, X, Z + 5, 0, X, Z)
        self.assertEqual([len(contexts(p)) for p in self.players], [2, 0, 0, 2])
        effect = SimpleNamespace(session=self.a, npc=self.first, tick=100, encounter=Mock())
        dragonfire_bomb(effect)
        self.a.cur_x += 1
        self.tick(101)
        self.tick(104)
        self.assertFalse(self.a.combat.incoming_hits)
        with patch("random.randint", return_value=101):
            self.tick(105)
        self.assertEqual([[hit.damage for hit in p.combat.incoming_hits] for p in self.players],
                         [[101], [], [], [50]])

    def test_foreign_attacks_and_stale_impacts(self):
        p = self.a
        n = self.second
        n.hp = n.max_hp = 100
        self.assertFalse(_select_target(None, p, n, 100))
        self.manager.record_damage(n, p, 40)
        self.assertTrue(self.two.damage_contributions.is_empty)
        self.script._poke(p, npc=n)
        self.assertEqual(n.type_id, 8059)
        p.combat.incoming_hits.append(IncomingHit(n, 2, 100))
        p.combat.pending_hits.append(PendingHit(n, 5, 1))
        before = p.hp
        apply_incoming_hits(self.server, p, p.combat, 100)
        apply_pending_hits(self.server, None, None, p, p.combat, 100)
        self.assertEqual((n.hp, p.hp), (100, before))
        p.combat.incoming_hits.append(IncomingHit(self.first, 2, 102))
        p.combat.pending_hits.append(PendingHit(self.first, 5, 2))
        self.manager.finalize_entry(p, self.two)
        self.assertFalse(p.combat.pending_hits or p.combat.incoming_hits)

    def test_item_stacks_browser_pickup_and_expiry(self):
        for p in self.players:
            self.zones.process(p)
        item = self.ground.add(995, 3, X, Z, tick=100, area=self.one)
        self.assertIs(item, self.ground.add(995, 4, X, Z, tick=101, area=self.one))
        other = self.ground.add(995, 2, X, Z, tick=101, area=self.two)
        restricted = self.ground.add(995, 1, X, Z, receiver=self.a.username, tick=100,
                                     despawn_ticks=300, area=self.one)
        public = self.ground.add(995, 9, X, Z)
        self.assertEqual((item.count, item.despawn_tick, restricted.despawn_tick), (7, 18101, 400))
        self.assertEqual([event[2]["obj"].count for event in current_world().zone_updates.pending[:3]],
                         [3, 3, 7])
        self.assertIs(visible_browser_obj(self.a, self.server, restricted.uid, for_action=True), restricted)
        self.assertIsNone(visible_browser_obj(self.a, self.server, item.uid, for_action=True))
        for p in (self.b, self.friend, self.outside):
            self.assertIsNone(visible_browser_obj(p, self.server, restricted.uid, for_action=True))
        for p, target in zip(self.players, (restricted, other, public, item)):
            self.assertEqual([row["uid"] for row in visible_ground_items(self.server, p) if row["take"]],
                             [target.uid])
        self.assertEqual(self.ground.tick(400), [restricted])
        self.assertTrue(self.ground.delete(item))
        self.assertFalse(self.ground.delete(item))
        self.assertEqual(self.ground.find_at(X, Z, area=self.two), [other])
        self.assertEqual(self.ground.find_at(X, Z), [public])

    def test_clip_occupancy_static_fallback_and_private_fire(self):
        own, other = self.one.loc_world.collision, self.two.loc_world.collision
        self.base.add(X + 4, Z, 0, LOC)
        self.assertTrue(own.get_static(X + 4, Z, 0) & BLOCK_TILE)
        occupy_player_tile(self.a)
        self.assertTrue(own.get(X, Z, 0) & BLOCK_NPCS)
        self.assertFalse(other.get(X, Z, 0) & BLOCK_NPCS)
        wall = self.one.loc_world.place_loc(X + 1, Z, 0, 99, 10, 0)
        for test in (has_line_of_walk, has_line_of_sight):
            self.assertFalse(test(own, 0, X, Z, X + 2, Z))
            self.assertTrue(test(other, 0, X, Z, X + 2, Z))
        wall.remove()
        self.assertTrue(has_line_of_walk(own, 0, X, Z, X + 2, Z))
        place_fire(self.server, X, Z, 0, 26185, 10, 0, 3, 592, area=self.one)
        self.assertEqual(self.two.loc_world.live_loc_is(X, Z, 0, 26185), (None, None))
        self.one.loc_world.process_reverts(3, self.players)
        self.assertIsNotNone(self.ground.find(592, X, Z, area=self.one))
        self.assertIsNone(self.ground.find(592, X, Z, area=self.two))
        self.manager.leave(self.a, self.one)
        self.assertFalse(own.get(X, Z, 0) & BLOCK_NPCS)
        self.assertTrue(self.base.get(X, Z, 0) & BLOCK_NPCS)

    def test_stationary_replay_retries_failed_delivery_then_reverts_to_public(self):
        p = self.friend
        for world, loc in ((self.locs, 700), (self.one.loc_world, 701), (self.two.loc_world, 702)):
            world.place_loc(X, Z, 0, loc, 10, 0)
        self.zones.process(p)
        self.assertIn("701@", str(contexts(p)))
        self.assertNotIn("702@", str(contexts(p)))
        previous = p.last_processed_zone
        self.manager.finalize_entry(p, self.two)
        p.packet_writer.send_raw.side_effect = OSError
        with self.assertRaises(OSError):
            self.zones.process(p)
        self.assertIs(p.replayed_area, self.one)
        p.packet_writer.send_raw.side_effect = None
        p.packet_writer.reset_mock()
        self.zones.process(p)
        self.assertEqual(p.last_processed_zone, previous)
        self.assertIn("702@", str(contexts(p)))
        self.assertNotIn("701@", str(contexts(p)))
        self.manager.leave(p, self.two)
        p.packet_writer.reset_mock()
        self.zones.process(p)
        self.assertIn("700@", str(contexts(p)))
        self.assertNotIn("702@", str(contexts(p)))

    def test_scene_selector_pin_window_and_delivery(self):
        area, p = self.one, self.a
        self.assertIsNone(scene_rebuild_for(area, False, True))
        self.assertEqual(scene_rebuild_for(area, True, True), "normal")
        self.assertIsNone(scene_rebuild_for(None, True, False))
        self.assertEqual(scene_rebuild_for(None, False, True), "normal")
        self.build.process(p)
        self.assertFalse(contexts(p))
        area.identity_regions = (9023,)
        area.scene_version += 1
        p.packet_writer.send_raw.side_effect = OSError
        with self.assertRaises(OSError):
            self.build.process(p)
        self.assertEqual(p.root_scene[1], 0)
        p.packet_writer.send_raw.side_effect = None
        self.build.process(p)
        self.assertEqual(contexts(p)[-1], "REBUILD_REGION_DYNAMIC")
        self.manager.finalize_entry(p, self.two)
        self.build.process(p)
        self.assertEqual(contexts(p)[-1], "REBUILD_REGION")
        self.two.pinned_base = (2224, 4000)
        p.packet_writer.reset_mock()
        self.build.process(p)
        self.assertEqual(contexts(p), ["REBUILD_REGION"])
        self.two.pinned_base = None
        self.build.process(p)
        self.assertEqual(len(contexts(p)), 2)
        for axis in ("cur_x", "cur_z"):
            for offset in (16, 87, 15, 88):
                p.cur_x = p.build_center_x = X
                p.cur_z = p.build_center_z = Z
                p.packet_writer.reset_mock()
                setattr(p, axis, (getattr(p, axis) // 8 - 6) * 8 + offset)
                self.build.process(p)
                self.assertEqual(len(contexts(p)), int(offset in (15, 88)))

    def test_recovery_retry_pending_respawn_and_teardown(self):
        m = self.manager
        self.assertEqual(m.login_position(X, Z, 0), (X, Z - 2, 0))
        self.assertEqual(m.login_position(X, Z, 1), (X, Z, 1))
        self.outside.cur_z = Z
        self.outside.varps.get_varp.return_value = 0
        m.sync_area(self.outside)
        self.assertIsNone(self.outside.private_area)
        self.assertEqual(self.outside.cur_z, 4053)
        self.outside.cur_z = Z
        self.outside.varps.get_varp.return_value = 215
        with patch.object(self.npcs, "spawn", return_value=None):
            m.sync_area(self.outside)
        retry = self.outside.private_area
        self.assertFalse(m.npcs.members(retry.id))
        m.sync_area(self.outside)
        self.assertEqual(len(m.npcs.members(retry.id)), 1)
        self.server.bus.publish_unbound("player_death_finish", session=self.outside)
        self.assertTrue(retry.destroyed)
        callback = Mock()
        m.schedule(1, callback, session=self.one)
        self.ground.schedule_drop(101, self.a.username, 995, X, Z, 0, None, area=self.one)
        self.ground.add(995, 1, X, Z, area=self.one)
        self.one.loc_world.place_loc(X, Z, 0, 701, 10, 0, duration=1)
        self.npcs.despawn(self.first, 2)
        m.handle_logout(self.a)
        self.assertFalse(self.one.destroyed)
        self.assertEqual((self.a.cur_x, self.a.cur_z), (X, Z - 2))
        self.friend.logged_in = False
        m.process_tick(100)
        m.destroy(self.one)
        self.tick(102)
        self.npcs.process_world_main(102)
        self.ground.tick(102)
        callback.assert_not_called()
        self.assertFalse(self.ground._by_uid or self.one.loc_world._revert_queue)
        self.assertFalse(current_world().zone_updates.pending)
        self.assertIsNone(self.npcs.get(self.first.index))
        self.assertIs(self.npcs.get(self.second.index), self.second)
        self.assertFalse(m.npcs.members(self.one.id))
        telejump(self.b, 3200, 3200, 0)
        m.sync_area(self.b)
        self.assertFalse(m.sessions)
        self.regions.free.assert_not_called()

    def test_spawn_freeze_cancels_on_exit(self):
        effect = SimpleNamespace(session=self.b, npc=self.second, tick=100, encounter=Mock())
        special = VorkathSpecial(effect, self.manager, self.two)
        with patch("content.bosses.vorkath.mechanics.send_npc_projectile", return_value=60):
            special.ice_and_spawn()
        self.assertTrue(effect.encounter.invulnerable)
        with patch("content.bosses.vorkath.mechanics.mes") as message:
            self.two.on_attack(self.b, self.first, 101)
            message.assert_not_called()
            self.two.on_attack(self.b, self.second, 101)
            message.assert_called_once_with(self.b, "The dragon is currently immune to your attacks.")
        self.tick(102)
        self.assertGreater(self.b.combat.frozen_until, 102)
        self.manager.handle_logout(self.b)
        self.assertFalse(effect.encounter.invulnerable)
        self.assertIsNone(self.two.on_attack)
        self.assertFalse(self.b.combat.frozen_until)
        self.tick(110)
        self.assertFalse(self.manager.npcs.members(self.two.id))

    def test_breath_protection_is_captured_at_launch_and_local_at_impact(self):
        from content.bosses.vorkath.mechanics import dragon_breath
        from net.social_codecs import game_message
        effect = SimpleNamespace(session=self.a, npc=self.first, tick=100,
                                 equipment=None, defs=None, run=Mock(), encounter=Mock())
        self.a.varps.get_varbit.return_value = 1
        self.a.worn = [None] * 14
        self.a.worn[5] = (1540, 1)
        with patch("content.bosses.vorkath.mechanics.npc_style_rolls", return_value=(1, 1, 1)):
            dragon_breath(effect, 1470, 1472, 129)
        self.a.varps.get_varbit.return_value = 0
        self.a.worn[5] = None
        self.assertNotIn("MESSAGE_GAME", contexts(self.a))
        self.tick(110)
        self.assertEqual([c.args for c in self.a.packet_writer.send_raw.call_args_list
                          if c.kwargs["context"] == "MESSAGE_GAME"], [
            game_message("Your prayers resist some of the dragon's venomous breath!", 105),
            game_message("Your shield absorbs most of the dragon's venomous breath!", 105),
            game_message("Your super antifire potion helps to protect you from the dragon's venomous breath!", 105),
        ])
        self.assertNotIn("MESSAGE_GAME", contexts(self.b))

    def test_crumble_spawn_accuracy_boundary(self):
        from content.skills.magic.crumble_undead import CrumbleUndeadAttack
        spell = SimpleNamespace(manager=Mock())
        target = SimpleNamespace(type_id=8063, hp=32)
        with patch("content.skills.magic.crumble_undead.offensive_magic_bonus", side_effect=[-63, -64, -65]):
            spell.manager.roll_splash.side_effect = [True, False]
            for expected in (32, None, 32):
                self.assertEqual(CrumbleUndeadAttack._roll_damage(spell, self.a, target, None, None), expected)
            self.assertEqual(spell.manager.roll_splash.call_count, 2)

    def test_turn_reply_and_quest_form(self):
        from api.bosses.runtime.boss_combat import register
        from content.bosses.vorkath.spec import spec

        register(None, spec, "vorkath", npc_ids=[8060, 8061])
        self.assertFalse(_select_target(None, self.a, self.first, 100))
        self.b.varps.get_varp.return_value = 125
        self.b.ungael_trip = True
        for p, npc in ((self.a, self.first), (self.b, self.second)):
            self.script._poke(p, npc=npc)
        self.tick(101)
        self.tick(108)
        self.assertEqual([(n.type_id, n.hp) for n in (self.first, self.second)], [(8061, 750), (8060, 460)])
        with patch("content.bosses.vorkath.instance._npc_swing") as swing:
            self.tick(109)
            self.one.on_attack(self.a, self.first, 109)
            self.assertEqual(swing.call_count, 1)
            self.assertIs(swing.call_args.args[3], self.first)
            self.tick(114)
            self.assertEqual(swing.call_count, 2)
            self.assertIs(swing.call_args.args[3], self.second)
            self.assertEqual(current_world().encounters.current(self.second)._basic_attack_count, 1)

    def test_private_fire_and_item_transients_only_reach_members(self):
        for p in self.players:
            self.zones.process(p)
            p.packet_writer.reset_mock()
        place_fire(self.server, X, Z, 0, 26185, 10, 0, 3, 592, area=self.one)
        self.ground.add(995, 1, X, Z, area=self.one)
        self.one.loc_world.play_loc_sound(X, Z, 0, 120, self.players)
        for p in self.players:
            self.zones.process(p)
        self.assertEqual(contexts(self.a), contexts(self.friend))
        self.assertIn("26185@", str(contexts(self.a)))
        self.assertIn("OBJ_ADD", str(contexts(self.a)))
        self.assertFalse(contexts(self.b) or contexts(self.outside))

    def test_distant_entry_plane_replay_and_follower(self):
        from engine.interact.interaction_state import NpcTarget
        p = self.outside
        pet = self.npcs.spawn(8029, X, Z, 0, stationary=True)
        p._pet = SimpleNamespace(target=NpcTarget(pet))
        p.build_center_x, p.build_center_z = 3222, 3218
        p.cur_z = Z
        self.manager.sync_area(p)
        self.build.process(p)
        self.assertEqual(contexts(p)[-1], "REBUILD_REGION")
        self.assertEqual((p.build_center_x, p.build_center_z), (X, Z))
        self.assertIs(pet.private_area, p.private_area)
        self.assertNotIn(pet, self.npcs.npcs_in_range(X, Z, 0))
        self.zones.process(p)
        p.packet_writer.reset_mock()
        p.cur_level = 1
        self.build.process(p)
        self.assertFalse(contexts(p))
        self.zones.process(p)
        self.assertEqual(p.last_processed_zone, (X >> 3, Z >> 3, 1))
        self.assertTrue(contexts(p))
        self.manager.sync_area(p)
        self.assertIsNone(pet.private_area)
        self.assertIn(pet, self.npcs.npcs_in_range(X, Z, 0))

    def test_failed_creation_and_repeated_release(self):
        p = self.outside
        p.cur_z = Z
        with patch.object(self.manager, "_start_session", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.manager.open_area(p, "vorkath")
        self.assertIsNone(p.private_area)
        self.assertEqual(len(self.manager.sessions), 2)
        self.manager.sync_area(p)
        area = p.private_area
        close = Mock()
        self.server.bus.subscribe_unbound("instance_ended", close)
        self.manager.destroy(area)
        self.manager.destroy(area)
        self.assertIsNone(p.private_area)
        close.assert_called_once()

    def test_acid_grid_volley_lifetime_and_respawn_guard(self):
        effect = SimpleNamespace(session=self.a, npc=self.first, tick=100, encounter=Mock())
        special = VorkathSpecial(effect, self.manager, self.one)
        self.first.defn = SimpleNamespace(size=7)
        self.first.hp = self.first.max_hp = 750
        with patch("content.bosses.vorkath.mechanics._ground_projectile") as shot:
            special.acid_barrage()
            tiles = [c.args[4] for c in shot.call_args_list]
            self.assertEqual(len(tiles), len(set(tiles)))
            self.assertIn((X, Z), tiles)
            self.assertFalse(any(2269 <= x < 2276 and 4062 <= z < 4069 for x, z in tiles))
            shot.reset_mock()
            for tick in range(101, 129):
                self.tick(tick)
                self.assertEqual(shot.call_count, max(0, tick - 103))
            self.assertEqual(effect.encounter.damage_scale, 1.0)
            self.assertEqual(self.first.action_delay, 133)
            self.assertFalse(any(entry.get("id") == 32000 and not entry.get("deleted")
                                 for entry in self.one.loc_world._changes.values()))
            self.assertFalse(self.two.loc_world._changes)
            self.assertFalse(self.b.combat.incoming_hits)

    def test_attacks_already_in_flight_survive_spawn_immunity(self):
        from api.bosses.runtime.boss_combat import register
        from content.bosses.vorkath.spec import spec
        register(None, spec, "vorkath", npc_ids=[8060, 8061])
        npc = self.first
        self.npcs.change_type(npc, 8061)
        npc.hp = npc.max_hp = 750
        registry = current_world().encounters
        fight = registry.of(npc, registry.lookup(npc.type_id))
        combat = self.a.combat
        defs = {8061: SimpleNamespace(defend_sound=-1)}
        combat.pending_hits.append(PendingHit(npc, 8, 1))
        fight.invulnerable = True
        apply_pending_hits(self.server, defs, None, self.a, combat, 101)
        self.assertEqual(npc.hp, 742)
        combat.pending_hits.append(PendingHit(npc, 10, 1))
        fight.invulnerable = False
        apply_pending_hits(self.server, defs, None, self.a, combat, 102)
        self.assertEqual(npc.hp, 742)

    def test_retirement_releases_area_and_unpublished_actions(self):
        import gc
        from weakref import ref
        player = self.outside
        player.cur_z = Z
        self.manager.sync_area(player)
        reference = ref(player.private_area)
        self.build.process(player)
        self.zones.process(player)
        self.script._poke(player, npc=self.manager.npcs.members(player.private_area.id)[0])
        self.manager.handle_logout(player)
        self.build.process(player)
        self.zones.process(player)
        self.assertFalse(self.manager._scheduled)
        gc.collect()
        self.assertIsNone(reference())
