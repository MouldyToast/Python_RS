"""Private shrine lifecycle and original BossSpec rotation traces."""

import hashlib
import json
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch
from weakref import ref

from api.bosses.runtime.boss_combat import register
from api.bosses.runtime.effect_interpreter import EffectInterpreter
from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.combat.combat_commons.types import CombatState, PendingHit
from api.combat.combat_scripts.combat_nvp import _npc_swing
from api.combat.death.npc_death import process_deaths
from api.combat.death.npc_death_hooks import NpcDeathHooks
from api.combat.death.player_death import player_death, finish_death
from api.instances.instance_manager import InstanceManager
from api.instances.instance_npcs import InstanceNpcs
from api.npc.npc_info import NpcInfoState, encode_npc_info_for
from api.parsers.multiloc_builder import build_multiloc_table
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from content.bosses.vorkath import mechanics as vorkath_mechanics
from content.bosses.vorkath import spec as vorkath_spec
from content.bosses.zulrah import mechanics as zulrah_mechanics
from content.bosses.zulrah import spec as zulrah_spec
from content.bosses.zulrah.instance import (
    BOARD_ONLY_BOAT, BOAT, BOAT_MULTILOC, EXIT_SCROLL, HIGH_PRIESTESS, LANDING, PIER,
    PRIESTESS, SNAKEBOSS_INFO, ZulrahInstanceScript, inside_shrine,
)
from content.drops.npc_drop_table_kill_hook import NpcDropTableKillHook
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.game.movement import telejump
from engine.game.npc_world import NpcWorld
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_state import InteractionState
from engine.routefinder.collision_map import CollisionFlagMap
from engine.world import WorldState, current_world, world_scope
from net.browser_server import visible_browser_npc
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession
from tests.fixtures import loaded_dumps, packed_scenery
from tools.browser_test_config import TEST_CACHE


class Shrine:
    def __init__(self, patches, rotation):
        self.tick = 0
        self.trace = []
        self.world = NpcWorld()
        self.world.spawn(2042, 2266, 3073, 0, stationary=True)
        self.npc = self.world.get(1)
        self.npc.hp = self.npc.max_hp = 500
        self.player = SimpleNamespace(
            hp=99, logged_in=True, cur_x=2267, cur_z=3076, cur_level=0, username="tester",
            player_index=1, combat=CombatState(), interaction=None,
        )
        self.instance = SimpleNamespace(id=1, region=None, destroyed=False,
                                        spec=SimpleNamespace(boundary=inside_shrine))
        self.player.private_area = self.instance
        self.manager = Mock(spec=InstanceManager)
        self.manager.npcs = Mock()
        self.manager._scheduled = []
        self.manager._tick.side_effect = lambda: self.tick
        self.manager.schedule.side_effect = InstanceManager.schedule.__get__(self.manager)
        self.manager.session_for_id.side_effect = lambda instance_id: (
            self.instance if instance_id == self.instance.id else None
        )
        self.manager.session_for_player.return_value = self.instance
        self.manager.npcs._world = self.world
        self.manager.npcs._sessions = {self.instance.id: self.instance}
        self.manager.npcs.is_live.side_effect = InstanceNpcs.is_live.__get__(self.manager.npcs)
        self.manager.npcs.instance_id.return_value = 1
        self.manager.npcs.members.return_value = [self.npc]
        self.manager.npcs.spawn_at.side_effect = self.spawn
        self.manager.npcs.remove.side_effect = self.remove
        self.manager.sessions = self.manager.npcs._sessions

        def place_loc(*args):
            self.record("cloud", *args)
            return SimpleNamespace(remove=lambda: self.record("remove_cloud", *args))

        self.instance.loc_world = SimpleNamespace(place_loc=place_loc, collision=self.world.collision)
        combat = SimpleNamespace(
            equipment=None, engage_npc=Mock(), npc_combat=dict.fromkeys(zulrah_mechanics.FORMS.values(), object()),
        )
        self.server = SimpleNamespace(
            npc_world=self.world, combat_system=combat,
            entity_defs=SimpleNamespace(npcs={}),
        )
        registry = EncounterRegistry()
        patches.enter_context(patch.object(current_world(), "encounters", registry))
        self.registry = registry
        register(None, zulrah_spec.spec, "zulrah", npc_ids=zulrah_spec.npc_ids)
        patches.enter_context(patch.object(zulrah_mechanics, "random", return_value=0.6))
        patches.enter_context(patch.object(zulrah_mechanics, "randrange", return_value=0))
        patches.enter_context(patch.object(zulrah_mechanics, "randint", side_effect=lambda low, high: low))
        patches.enter_context(patch.object(zulrah_mechanics, "has_line_of_walk", return_value=False))
        patches.enter_context(patch.object(zulrah_mechanics, "clear_route"))
        patches.enter_context(patch.object(zulrah_mechanics, "delay"))
        self.player.player_info_state = Mock()
        patches.enter_context(patch.object(zulrah_mechanics, "has_line_of_sight",
                                          side_effect=self.line_of_sight))
        patches.enter_context(patch.object(zulrah_mechanics, "try_venom",
                                          side_effect=lambda *_: self.record("venom")))
        for module in (zulrah_mechanics.__name__, EffectInterpreter.__module__):
            patches.enter_context(patch(f"{module}._synth_sound", side_effect=self.sound))
        patches.enter_context(patch.object(zulrah_mechanics, "_send_proj_anim",
                                          side_effect=self.hazard_projectile))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}.send_npc_projectile",
                                    side_effect=self.attack_projectile))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}._play_npc_anim",
                                    side_effect=lambda st, npc, seq, *_, **kw:
                                    setattr(npc, "anim_id", seq)))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}._play_player_anim"))
        patches.enter_context(patch("api.combat.combat_commons.defend_anim_data.player_block_anim"))
        patches.enter_context(patch.object(EffectInterpreter, "_evaluate_damage",
                                          side_effect=lambda _, style: (23, "fixed test roll")))
        picks = iter((rotation, (rotation + 1) % 4))
        self.reselected_at = None

        def pick():
            chosen = next(picks)
            if self.tick:
                self.reselected_at = self.tick
            self.record("rotation", chosen)
            return chosen

        self.fight = zulrah_mechanics.ZulrahFight(
            self.manager, self.server, self.instance, self.player, self.npc, pick
        )

    def record(self, kind, *values):
        self.trace.append((self.tick, kind, *values))

    def sound(self, player, synth, delay=0):
        self.record("sound", synth, delay)

    def line_of_sight(self, *args):
        if self.tick % 7 == 0:
            self.record("blocked")
            return False
        return True

    def hazard_projectile(self, player, graphic, travel, end, *args):
        self.record("hazard", graphic, travel, end, *args)

    def attack_projectile(self, player, npc, graphic, travel, **_):
        end = travel[2] + travel[4]
        self.record("attack", graphic, travel, end)
        return end

    def spawn(self, instance, type_id, x, z):
        npc = self.world.spawn(type_id, x, z, 0, stationary=True)
        self.record("snakeling", type_id, x, z)
        self.manager.npcs.members.return_value.append(npc)
        return npc

    def remove(self, instance, npc):
        self.manager.npcs.members.return_value.remove(npc)
        self.world.delete(npc)
        self.record("remove_npc", npc.type_id)

    def step(self):
        self.tick += 1
        self.server.tick = self.tick
        self.npc.anim_id = None
        InstanceManager.tick_reclaim(self.manager, self.tick)
        for hit in self.player.combat.incoming_hits:
            self.record("hit", hit.hit_type, hit.damage, hit.land_tick)
        self.player.combat.incoming_hits.clear()
        encounter = self.registry.current(self.npc)
        self.record("npc", self.npc.type_id, self.npc.cur_x, self.npc.cur_z,
                    self.npc.anim_id, self.npc.face_index,
                    encounter.invulnerable if encounter else False)


class PrivateShrine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = VarbitStore()
        cls.store.defs.update(loaded_dumps().varbit_defs)

    def setUp(self):
        self.enterContext(world_scope(WorldState()))
        world = current_world()
        self.bus = world.bus = EventBus()
        collision = CollisionFlagMap()
        for x in range(2265, 2271):
            for z in range(3066, 3075):
                collision.set(x, z, 0, 0)
        self.npcs = world.npc_world = NpcWorld(collision)
        self.ground = world.ground_objs = GroundObjRegistry({
            995: SimpleNamespace(stackable=True, certtemplate=-1)})
        defs = SimpleNamespace(hitpoints=500, death_anim=5804, respawn_ticks=10)
        combat = SimpleNamespace(npc_combat=dict.fromkeys(zulrah_spec.npc_ids, defs),
                                 seq_durations={5804: 6}, equipment=None, engage_npc=Mock())
        self.server = SimpleNamespace(
            tick=100, bus=self.bus, _players=world._players, npc_world=self.npcs,
            loc_world=LocWorld(collision, {}), ground_objs=self.ground, combat_system=combat,
            npc_death_hooks=NpcDeathHooks(), drop_table_registry=Mock(), persistence_registry=Mock())
        self.server.npc_death_hooks.add_kill_hook(NpcDropTableKillHook(self.server))
        self.server.drop_table_registry.roll.return_value = [(995, 10)]
        self.regions = world.instance_regions = Mock()
        self.manager = world.instance_manager = self.server.instance_manager = InstanceManager(self.server)
        self.script = ZulrahInstanceScript()
        self.script.startup(self.bus, self.server)
        register(None, zulrah_spec.spec, "zulrah", npc_ids=zulrah_spec.npc_ids)
        self.p = self.player()

    def player(self):
        index = len(self.server._players) + 1
        player = PlayerSession(f"visitor{index}", index, None, None, None, Mock(), fully_ready=True,
                               packet_writer=Mock(), player_info_state=PlayerInfoState(index),
                               npc_info_state=NpcInfoState())
        self.server._players[index] = player
        player.cur_x, player.cur_z, player.cur_level = PIER
        player.combat = CombatState()
        player.ui = InterfaceState(self.bus)
        player.varps = PlayerVarps(self.store)
        player.stats = {}
        return player

    def tick(self, count=1):
        for _ in range(count):
            self.server.tick += 1
            self.manager.tick_reclaim(self.server.tick)

    def reply(self, player, option=-1):
        interface, child = player.pending_chat.component
        dialogs._continue_chat(interface, player, child, option)

    def board(self, player, boat=BOAT, op=1):
        self.bus.publish(f"loc_op{op}", boat, session=player, info=dict(x=2214, z=3056))
        if op == 1:
            self.assertIsNone(player.private_area)
            self.assertEqual(player.pending_chat.component, dialogs.CHATMENU_OPTIONS)
            self.reply(player, 1)
        self.assertIsNone(getattr(player, "pending_chat", None))
        area = player.private_area
        self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (*LANDING, 0))
        self.assertFalse(area.identity_regions)
        self.assertFalse(area.identity_regions)
        self.assertFalse(self.manager.npcs.members(area.id))
        self.regions.allocate.assert_not_called()
        return area

    @unittest.skipUnless(TEST_CACHE, "Requires cache 2796")
    def test_login_exposes_both_actions_on_the_packed_boat(self):
        locs, _ = packed_scenery(TEST_CACHE)
        dispatcher = InteractionDispatcher(None, self.npcs)
        dispatcher._multiloc_table = build_multiloc_table(locs)
        self.assertEqual(dispatcher._resolve_multiloc(self.p, BOAT_MULTILOC), BOARD_ONLY_BOAT)
        self.bus.publish_unbound("session_engine_login", session=self.p)
        boat = dispatcher._resolve_multiloc(self.p, BOAT_MULTILOC)
        self.assertEqual(boat, BOAT)
        self.assertEqual(locs[boat]["ops"], {1: "Board", 2: "Quick-Board"})
        for op in locs[boat]["ops"]:
            self.assertTrue(self.bus.contains(f"loc_op{op}", boat))

    def test_quick_board_on_fresh_and_restored_login_preserves_other_varp_bits(self):
        for saved in (0, 0x01400011, 0x02400011, 0x03400011):
            with self.subTest(saved=saved):
                player = self.player()
                player.varps.set_varp(1117, saved)
                self.bus.publish_unbound("session_engine_login", session=player)
                self.assertEqual(player.varps.get_varbit(SNAKEBOSS_INFO), 3)
                self.assertEqual(player.varps.get_varp(1117), saved | 0x03000000)
                self.board(player, BOAT_MULTILOC, 2)

    def test_board_decline_movement_or_missing_boat_cancels_trip(self):
        player = self.p
        target = Mock()
        for reason in ("decline", "movement", "removed", "logout"):
            with self.subTest(reason=reason):
                player.logged_in = True
                target.target_is_present.return_value = True
                self.bus.publish("loc_op1", BOARD_ONLY_BOAT, session=player, info={}, interaction=target)
                if reason == "movement":
                    player.cur_x -= 1
                elif reason == "removed":
                    target.target_is_present.return_value = False
                elif reason == "logout":
                    player.logged_in = False
                self.reply(player, 2 if reason == "decline" else 1)
                self.assertFalse(self.manager.sessions or self.manager._scheduled)

    def test_priestess_trip_checks_live_speaker_at_confirmation(self):
        p = self.p
        for interrupted in (True, False):
            npc = self.npcs.spawn(PRIESTESS, 2212, 3057, 0)
            self.bus.publish("npc_op1", PRIESTESS, session=p, npc=npc)
            self.reply(p)
            self.assertEqual(p.pending_chat.choices, 4)
            self.reply(p, 1)
            self.assertEqual(p.pending_chat.choices, 2)
            if interrupted:
                self.npcs.delete(npc)
            self.reply(p, 1)
            if interrupted:
                self.assertFalse(self.manager.sessions)
        self.assertEqual((p.cur_x, p.cur_z), LANDING)
        self.assertFalse(self.manager.npcs.members(p.private_area.id))

    def test_optional_conversations_and_collect_do_not_start_a_fight(self):
        p = self.p
        self.bus.publish_unbound("session_engine_login", session=p)
        high = self.npcs.spawn(HIGH_PRIESTESS, 2192, 3055, 0)
        self.bus.publish("npc_op1", HIGH_PRIESTESS, session=p, npc=high)
        for option in (-1, 1, -1, 2, -1):
            self.reply(p, option)
        self.assertIsNone(p.pending_chat)
        npc = self.npcs.spawn(PRIESTESS, 2212, 3057, 0)
        for kills in (0, 1):
            p.zulrah_kills = kills
            self.bus.publish("npc_op1", PRIESTESS, session=p, npc=npc)
            for option in (-1, 2, -1, 3, -1, 4):
                self.reply(p, option)
            self.assertIsNone(p.pending_chat)
        self.bus.publish("npc_op3", PRIESTESS, session=p, npc=npc)
        self.assertEqual(p.pending_chat.component, dialogs.MESSAGEBOX_CONTINUE)
        self.reply(p)
        self.assertEqual(p.varps.get_varbit(SNAKEBOSS_INFO), 3)
        self.assertFalse(self.manager.sessions)

    def test_identical_tiles_isolate_boss_hazards_scroll_and_loot(self):
        p, q = self.p, self.player()
        a, b = self.board(p), self.board(q, BOAT, 2)
        self.assertIsNot(a, b)
        for player in (p, q):
            player.cur_x -= 1
        self.tick()
        fight, other = (self.script.fights[area.id] for area in (a, b))
        for player, own, foreign in ((p, fight, other), (q, other, fight)):
            npc = own.npc
            self.assertEqual((npc.cur_x, npc.cur_z), (2266, 3073))
            encode_npc_info_for(player, self.npcs)
            self.assertEqual(player.npc_info_state.high_res, [npc.index])
            self.assertIsNone(visible_browser_npc(player, self.server, foreign.npc.index))
        fight.cloud(2267, 3072)
        fight.snakeling(2268, 3072)
        add, = fight.snakelings.values()
        self.assertIs(add.private_area, a)
        tile = (2266, 3071, 0, zulrah_mechanics.CLOUD)
        self.assertIsNotNone(a.loc_world.capture_loc(*tile))
        for view in (b.loc_world, self.server.loc_world):
            self.assertIsNone(view.capture_loc(*tile))
        npc = fight.npc
        npc.dead, npc.hp, npc.killer_ref = True, 0, ref(p)
        process_deaths(self.server, self.server.combat_system.npc_combat, [p, q], [npc])
        self.assertTrue(fight.closed)
        self.assertFalse(other.closed)
        self.assertIsNone(a.loc_world.capture_loc(*tile))
        self.assertFalse(self.manager.npcs.members(a.id))
        self.server.drop_table_registry.roll.assert_called_once_with(2042)
        self.assertEqual(p.zulrah_kills, 1)
        drop, = self.ground.find_at(p.cur_x, p.cur_z, area=a)
        self.assertEqual((drop.obj_id, drop.count), (995, 10))
        scroll = (p.cur_x + 1, p.cur_z + 1, 0, EXIT_SCROLL)
        placed = a.loc_world.capture_loc(*scroll)
        self.assertIsNotNone(placed)
        for area in (b, None):
            view = area.loc_world if area else self.server.loc_world
            self.assertIsNone(view.capture_loc(*scroll))
            self.assertFalse(self.ground.find_at(q.cur_x, q.cur_z, area=area))
        self.manager.handle_logout(p, self.server.tick)
        self.assertFalse(placed.active)
        self.assertFalse(self.ground.find_at(drop.x, drop.z, area=a))
        self.assertTrue(self.manager.npcs.is_live(b, other.npc))

    def test_logout_save_death_and_same_tile_reentry_cancel_retired_effects(self):
        p = self.p
        for op in (1, 2):
            area = self.board(p, BOAT_MULTILOC, op)
            save = p.to_save_dict()
            self.assertEqual((save["cur_x"], save["cur_z"], save["cur_level"]), PIER)
            p.cur_x -= 1
            self.tick()
            fight = self.script.fights[area.id]
            fight.spit("clouds", (2268, 3072))
            fight.spit("snakeling", (2267, 3072))
            if op == 1:
                player_death(p, p.combat)
                finish_death(self.server, p, p.combat)
                self.assertEqual((p.cur_x, p.cur_z), (3221, 3218))
                telejump(p, *PIER)
            else:
                p.logged_in = False
                self.tick()
                self.assertEqual((p.cur_x, p.cur_z, p.cur_level), PIER)
                p.logged_in = True
            self.assertTrue(area.destroyed and fight.closed)
            self.assertFalse(self.manager._scheduled or self.script.fights or self.npcs.npcs)
        replacement = self.board(p, BOAT)
        self.tick(70)
        self.assertFalse(self.npcs.npcs or replacement.loc_world._changes or p.combat.incoming_hits)
        self.manager.handle_logout(p, self.server.tick)
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), PIER)
        self.assertFalse(self.manager.sessions or self.manager._scheduled)

    def test_leaving_plane_before_first_step_cancels_spawn(self):
        area = self.board(self.p)
        telejump(self.p, 2268, 3072, 1)
        with patch.object(self.manager.npcs, "spawn_at") as spawn:
            self.tick()
            spawn.assert_not_called()
        self.assertTrue(area.destroyed)
        self.assertFalse(self.script.fights or self.manager._scheduled)

    def test_spawn_failure_recovers_at_pier(self):
        area = self.board(self.p)
        self.p.cur_x -= 1
        with patch.object(self.manager.npcs, "spawn_at", return_value=None):
            self.tick()
        self.assertTrue(area.destroyed)
        self.assertEqual((self.p.cur_x, self.p.cur_z, self.p.cur_level), PIER)
        self.assertFalse(self.manager._scheduled or self.script.fights)

    def test_interrupted_boarding_does_not_replace_another_jump(self):
        def interrupt(player, **_):
            telejump(player, 2200, 3056, 0)

        self.bus.subscribe_unbound("instance_player_join", interrupt)
        self.script.on_enter_object(self.p)
        self.assertEqual(self.p.cur_x, 2200)
        self.assertFalse(self.manager.sessions or self.manager._scheduled)


class ZulrahRotationTest(unittest.TestCase):
    def test_dive_drops_only_the_boss_approach_and_delays_in_flight_hits(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            player, boss = shrine.player, shrine.npc
            player.interaction = InteractionState("npc", 2, "npc_op2", boss.type_id, pathing_target=boss)
            player.target_x, player.target_z = boss.cur_x, boss.cur_z
            player.combat.target_index = boss.index
            player.combat.cast_spell = 172
            hit = PendingHit(boss, 3, 1)
            player.combat.pending_hits.append(hit)
            shrine.fight.dive()
            self.assertIsNone(player.interaction)
            self.assertIsNone(player.combat.target_index)
            self.assertIsNone(player.combat.cast_spell)
            self.assertEqual((player.target_x, player.target_z), (-1, -1))
            self.assertEqual(player.combat.pending_hits, [hit])
            self.assertEqual(hit.delay, 7)

            other = InteractionState("npc", 2, "npc_op2", 1, pathing_target=object())
            player.interaction = other
            player.target_x, player.target_z = 2264, 3071
            shrine.fight.dive()
            self.assertIs(player.interaction, other)
            self.assertEqual((player.target_x, player.target_z), (2264, 3071))

    def test_rotations_match_pre_migration_tick_traces(self):
        # Full event streams from 14d5ab8c, ending 20 ticks after reselection.
        baseline = (
            "2f21f7caecc11b49fb7e6812c508afcf6663208675bed5af3d3f8e5dfdb9a451",
            "2eec413c6d0cf57567ee22064bd85238e745cbb690097229018b65ad7004dd4e",
            "e4045e211aa2f70e1d11d9f4d64e78e24261485d7f42b37ee878b0168b382f3f",
            "82e062f1dce14b8752753845b0d47746c5836aba7481612a02cc26ce9e04a39d",
        )
        for rotation in range(4):
            with self.subTest(rotation=rotation), ExitStack() as patches:
                shrine = Shrine(patches, rotation)
                shrine.fight.start()
                self.assertTrue(shrine.registry.current(shrine.npc).invulnerable)
                while shrine.reselected_at is None or shrine.tick < shrine.reselected_at + 20:
                    shrine.step()
                    self.assertLess(shrine.tick, 500)
                opening_states = [event[-1] for event in shrine.trace if event[1] == "npc"]
                self.assertEqual(opening_states[:4], [True, True, True, False])
                first_hazard = next(event for event in shrine.trace if event[1] == "hazard")
                self.assertEqual(first_hazard[:5],
                                 (11, "hazard", 1045, (368, 20, 40, 0, 50, 0, 0), 90))
                attacks = [event for event in shrine.trace if event[1] == "attack"]
                self.assertEqual({event[2] for event in attacks}, {1044, 1046})
                for tick, _, _, travel, end in attacks:
                    self.assertEqual(travel[:3], (368, 48, 40))
                    self.assertEqual(end, 90)
                    self.assertTrue(any(event[:2] == (tick, "hit") and event[-1] == tick + 3
                                        for event in shrine.trace))
                self.assertTrue(any(event[1] == "blocked" for event in shrine.trace))
                digest = hashlib.sha256(json.dumps(shrine.trace).encode()).hexdigest()
                self.assertEqual(digest, baseline[rotation])

    def test_instance_entry_waits_for_movement_and_starts_once(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            manager = shrine.manager
            shrine.player.private_area = None
            manager.session_for_player.side_effect = lambda p: p.private_area

            def create(player, key, tick):
                player.private_area = shrine.instance
                return "created", shrine.instance, (*LANDING, 0)

            manager.create.side_effect = create
            manager.npcs.spawn_at.side_effect = None
            manager.npcs.spawn_at.return_value = shrine.npc

            def telejump(player, x, z, level):
                player.cur_x, player.cur_z, player.cur_level = x, z, level

            manager._telejump = Mock(side_effect=telejump)
            script = ZulrahInstanceScript()
            script.manager, script.server = manager, shrine.server
            shrine.server.persistence_registry = Mock()
            script.configure(Mock(), shrine.server)
            script.on_enter_object(shrine.player)
            shrine.step()
            manager.npcs.spawn_at.assert_not_called()

            shrine.player.cur_z += 1
            shrine.step()
            manager.npcs.spawn_at.assert_called_once_with(
                shrine.instance, 2042, 2266, 3073
            )
            self.assertEqual(shrine.npc.anim_id, 5071)
            fight = script.fights[shrine.instance.id]
            queue_size = len(manager._scheduled)
            fight.start()
            _npc_swing(None, shrine.player, shrine.player.combat, shrine.npc, None, shrine.tick)
            self.assertEqual(len(manager._scheduled), queue_size)

            for _ in range(11):
                shrine.step()
            self.assertEqual(sum(row[:2] == (13, "hazard") for row in shrine.trace), 2)
            script._ended("zulrah", shrine.instance.id)
            self.assertTrue(fight.closed)
            self.assertIsNone(shrine.registry.current(shrine.npc))

    def test_old_snakeling_cleanup_cannot_delete_a_respawn(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            shrine.fight.snakeling(2266, 3074)
            add = shrine.manager.npcs.members(1)[-1]
            shrine.world.despawn(add, 1)
            shrine.world.process_world_main(1)
            shrine.world.process_tick()
            shrine.fight.close()
            self.assertIs(shrine.world.get(add.index), add)

    def test_cloud_failure_does_not_strand_hazards_or_respawn(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            fight, npc, world = shrine.fight, shrine.npc, shrine.world
            fight.start()
            fight.cloud(2266, 3074)
            fight.cloud(2268, 3074)
            fight.snakeling(2266, 3074)
            (_, broken), (_, other) = fight.clouds.values()
            broken.remove = Mock(side_effect=RuntimeError("cloud failure"))
            other.remove = Mock()
            life = npc.life_id
            with self.assertLogs("rsprox", level="ERROR") as logs:
                world.despawn(npc, 2)
            self.assertIn("cloud failure", logs.output[0])
            other.remove.assert_called_once_with()
            self.assertFalse(fight.clouds or fight.snakelings or world.npcs)
            self.assertIsNone(shrine.registry.current(npc))
            self.assertFalse(world._zone_index or world._region_index)
            world.process_world_main(1)
            world.process_tick()
            self.assertFalse(world.npcs)
            world.process_world_main(2)
            world.process_tick()
            self.assertIs(world.get(npc.index), npc)
            self.assertNotEqual(npc.life_id, life)
            self.assertFalse(world._respawn_queue)

    def test_close_can_cancel_respawn_and_reuse_slot(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            npc, world = shrine.npc, shrine.world

            def replace():
                world.delete(npc)
                world._next_index = npc.index
                world.spawn(239, 6400, 6400, 0)

            shrine.fight.run._on_close = replace
            world.despawn(npc, 1)
            world.process_world_main(1)
            world.process_tick()
            replacement = world.get(npc.index)
            self.assertEqual(replacement.type_id, 239)
            self.assertEqual(list(world.npcs_in_range(6400, 6400, 0)), [replacement])
            self.assertFalse(world._respawn_queue)

    def test_close_failure_does_not_interrupt_death(self):
        from api.combat.death.npc_death import start_death

        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            npc = shrine.npc
            npc.target_index = 1
            shrine.fight.run._on_close = Mock(side_effect=RuntimeError("close failed"))
            with self.assertLogs("rsprox", level="ERROR"):
                start_death({42: 3}, None, None, npc, SimpleNamespace(death_anim=42))
            self.assertIsNone(shrine.registry.current(npc))
            self.assertIsNone(npc.target_index)
            self.assertEqual((npc.anim_id, npc.death_ticks), (42, 3))
            shrine.world.delete(npc)
            shrine.fight.run._on_close.assert_called_once_with()

    def test_world_removal_closes_the_run_before_slot_reuse(self):
        for action in ("despawn", "delete"):
            with self.subTest(action=action), ExitStack() as patches:
                shrine = Shrine(patches, 0)
                shrine.fight.start()
                for _ in range(93):
                    shrine.step()
                npc, world = shrine.npc, shrine.world
                life = npc.life_id
                old = shrine.registry.current(npc)
                old.invulnerable = True
                old.damage_scale = 0.25
                self.assertTrue(shrine.fight.clouds and shrine.fight.snakelings)
                if action == "despawn":
                    world.despawn(npc, 1)
                else:
                    world.delete(npc)
                self.assertIsNone(shrine.registry.current(npc))
                self.assertTrue(shrine.fight.closed)
                self.assertFalse(shrine.fight.clouds)
                self.assertFalse(shrine.fight.snakelings)
                world.process_world_main(1)
                world.process_tick()
                if action == "delete":
                    self.assertIsNone(world.get(npc.index))
                    continue
                self.assertIs(world.get(npc.index), npc)
                self.assertNotEqual(npc.life_id, life)
                self.assertFalse(npc.movement_locked)
                new = shrine.registry.of(npc, shrine.registry.lookup(npc.type_id))
                self.assertIsNot(old, new)
                self.assertFalse(new.invulnerable)
                self.assertEqual(new.damage_scale, 1.0)
                count = len(shrine.trace)
                for _ in range(80):
                    shrine.step()
                self.assertIs(shrine.registry.current(npc), new)
                self.assertTrue(all(row[1] == "npc" for row in shrine.trace[count:]))

    def test_invalidated_encounter_cancels_hazards_and_resumption(self):
        for reason in ("player_death", "dying", "logout", "exit", "boss_death", "despawn", "replaced"):
            with self.subTest(reason=reason), ExitStack() as patches:
                shrine = Shrine(patches, 0)
                fight = shrine.fight
                fight.start()
                for _ in range(93):
                    shrine.step()

                self.assertTrue(fight.clouds)
                self.assertTrue(fight.snakelings)
                if reason == "player_death":
                    shrine.player.hp = 0
                elif reason == "dying":
                    shrine.player.combat.dying_ticks = 1
                elif reason == "logout":
                    shrine.player.logged_in = False
                elif reason == "exit":
                    shrine.player.cur_x = 2200
                elif reason == "boss_death":
                    shrine.npc.hp = 0
                elif reason == "despawn":
                    shrine.world.npcs.pop(shrine.npc.index)
                else:
                    shrine.registry.remove_current(shrine.registry.current(shrine.npc))
                    entry = shrine.registry.lookup(shrine.npc.type_id)
                    replacement = shrine.registry.of(shrine.npc, entry)
                    replacement.invulnerable = True

                count = len(shrine.trace)
                for _ in range(80):
                    shrine.step()
                self.assertTrue(fight.closed)
                self.assertEqual(shrine.manager.npcs.members(1), [shrine.npc])
                events = [row[1] for row in shrine.trace[count:] if row[1] != "npc"]
                self.assertCountEqual(events, ["remove_cloud", "remove_npc", "remove_npc"])
                count = len(shrine.trace)
                fight.close()
                self.assertEqual(len(shrine.trace), count)
                if reason == "replaced":
                    self.assertIs(shrine.registry.current(shrine.npc), replacement)
                    self.assertTrue(replacement.invulnerable)

    def test_vorkath_forced_specials_keep_the_swing_cadence(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            npc, player = shrine.npc, shrine.player
            npc.type_id = 8061
            register(None, vorkath_spec.spec, "vorkath", npc_ids=vorkath_spec.npc_ids)
            spec_entry = shrine.registry.lookup(npc.type_id)
            encounter = shrine.registry.of(npc, spec_entry)
            mechanics = Mock()
            patches.enter_context(patch.object(vorkath_mechanics, "_instance_special",
                                              return_value=mechanics))
            patches.enter_context(patch.object(vorkath_mechanics.random, "choice",
                                              return_value=True))
            original_run = EffectInterpreter.run

            def run_special_only(engine, effect):
                if effect is vorkath_spec.spec.abilities["special"]:
                    original_run(engine, effect)

            patches.enter_context(patch.object(EffectInterpreter, "run",
                                              autospec=True, side_effect=run_special_only))
            for swing in range(14):
                tick = 1 + swing * 5
                _npc_swing(None, player, player.combat, npc, None, tick)
                self.assertEqual(npc.action_delay, tick + 5)
                if swing == 6:
                    self.assertEqual(encounter.last_ability_name, "special")
                    self.assertEqual(encounter.current_phase_name, "ice_next")
                    mechanics.acid_barrage.assert_called_once()
                elif swing == 13:
                    self.assertEqual(encounter.last_ability_name, "special")
                    self.assertEqual(encounter.current_phase_name, "acid_next")
                    mechanics.ice_and_spawn.assert_called_once()
                else:
                    self.assertNotEqual(encounter.last_ability_name, "special")
