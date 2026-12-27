"""Fight Caves through the registered entrance, actor delivery, logout and save pipeline."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.combat.combat_commons.types import CombatState
from api.combat.death.npc_death import process_deaths
from api.combat.death.player_death import player_death, finish_death
from api.instances.instance_manager import InstanceManager
from api.npc.npc_info import NpcInfoState, encode_npc_info_for
from api.player_output.interfaces import InterfaceState
from content.bosses.jad import instance as cave
from content.interfaces.welcome_screen import should_show
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import _get_inv, inv_count
from engine.game.loc_world import LocWorld
from engine.game.movement import telejump
from engine.game.npc_world import NpcWorld
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.routefinder.collision_map import CollisionFlagMap
from engine.world import WorldState, current_world, world_scope
from net.browser_server import browser_npc_slots, visible_browser_npc
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession
from net.protocol_defs_r243 import ServerProt


class FightCaves(TestCase):
    def setUp(self):
        self.enterContext(world_scope(WorldState()))
        self.enterContext(patch("engine.game.inv._STACKABLE", {cave.TOKKUL}))
        self.enterContext(patch.object(cave, "random", Mock(randint=lambda *_: 1)))
        world = current_world()
        self.bus = world.bus = EventBus()
        collision = CollisionFlagMap()
        self.npcs = world.npc_world = NpcWorld(collision)
        self.saves = PersistenceRegistry()
        items = {k: SimpleNamespace(stackable=k == cave.TOKKUL, certtemplate=-1, raw={})
                 for k in (cave.TOKKUL, cave.FIRE_CAPE)}
        self.ground = world.ground_objs = GroundObjRegistry(items)
        self.server = SimpleNamespace(
            _players=world._players, npc_world=self.npcs, loc_world=LocWorld(collision, {}), bus=self.bus,
            persistence_registry=self.saves, ground_objs=self.ground, tick=0,
            entity_defs=SimpleNamespace(objs=items), combat_system=Mock(),
        )
        self.server.drop_table_registry = Mock()
        self.server.drop_table_registry.roll.return_value = []
        self.regions = world.instance_regions = Mock()
        self.manager = world.instance_manager = self.server.instance_manager = InstanceManager(self.server)
        self.script = cave.JadInstanceScript()
        self.script.startup(self.bus, self.server)
        self.logout = PlayerLogoutProcess(world._players, Mock(), bus=self.bus)
        self.p = self.player()

    def player(self, name="Owner"):
        index = len(self.server._players) + 1
        p = PlayerSession(name, index, None, None, None, Mock(), fully_ready=True,
                          packet_writer=Mock(), player_info_state=PlayerInfoState(index),
                          npc_info_state=NpcInfoState())
        self.server._players[index] = p
        p.cur_x, p.cur_z, p.cur_level = cave.EXIT_COORD
        p.ui = InterfaceState(self.bus)
        p.combat = CombatState()
        p.stats = {}
        p.varps = Mock(flush_changed=lambda: (), varps={})
        bits = {}
        p.varps.get_varbit.side_effect = lambda key: bits.get(key, 0)
        p.varps.set_varbit.side_effect = bits.__setitem__
        return p

    def tick(self, n=1):
        for _ in range(n):
            self.server.tick += 1
            self.manager.tick_reclaim(self.server.tick)

    def enter(self, player):
        self.bus.publish("loc_op1", 11833, session=player, info={})
        self.assertEqual((player.cur_x, player.cur_z), cave.ENTER_COORD)
        self.assertEqual(player.npc_info_state.render_distance, 64)
        self.assertFalse(player.private_area.identity_regions)
        self.assertFalse(player.private_area.identity_regions)
        self.regions.allocate.assert_not_called()
        return player.private_area

    def exit(self, player):
        self.bus.publish("loc_op1", 11834, session=player, info={})

    def actors(self, player):
        return self.manager.npcs.members(player.private_area.id)

    def kill(self, npc):
        npc.dead = True
        npc.hp = 0
        process_deaths(self.server, {npc.type_id: SimpleNamespace(respawn_ticks=2)}, (), [npc])

    def resume(self, data):
        p = self.player()
        p.login_is_new = False
        self.saves.load_all(p, data)
        self.assertFalse(should_show(p, dict(x=p.cur_x, z=p.cur_z, level=0), False))
        self.bus.publish_unbound("session_engine_login", session=p)
        return p

    def check_retired(self, player):
        self.assertIsNone(player.private_area)
        self.assertEqual(player.npc_info_state.render_distance, 15)
        self.assertFalse(self.manager.sessions or self.manager._scheduled or self.manager.owner_index)
        self.assertFalse(self.npcs.npcs or self.npcs._respawn_queue)
        self.regions.free.assert_not_called()

    def test_every_wave_on_one_map_and_complete_once(self):
        p = self.p
        area = self.enter(p)
        rotation = 1
        for wave in range(1, 64):
            self.tick(4)
            self.assertFalse(self.actors(p))
            self.tick()
            self.assertIs(p.private_area, area)
            self.assertEqual(p.fight_cave.wave, wave)
            actors = self.actors(p)
            self.assertEqual([n.type_id for n in actors], cave.wave_monsters(wave))
            for npc in actors:
                self.assertEqual((npc.cur_x, npc.cur_z), cave.spawn_tile(rotation))
                self.assertIs(npc.private_area, area)
                rotation += npc.type_id not in cave.ALT_IDS
                self.kill(npc)
            for half in self.actors(p):
                self.assertEqual(half.type_id, cave.TZ_KEK_SPAWN)
                self.kill(half)
        self.assertEqual(self.saves.save_all(p)["fight_cave"]["result"], "won")
        self.tick(3)
        self.exit(p)
        self.tick(10)
        self.check_retired(p)
        self.assertEqual(inv_count(_get_inv(p), cave.FIRE_CAPE), 1)
        self.assertEqual(inv_count(_get_inv(p), cave.TOKKUL), 8032)
        self.assertFalse(self.saves.save_all(p))

    def test_concurrent_native_and_browser_observers_at_same_tiles(self):
        guest = self.player("Other")
        guest.npc_info_state.render_distance = 23
        for p in (self.p, guest):
            self.enter(p)
        self.tick(5)
        for p, other in ((self.p, guest), (guest, self.p)):
            npc, = self.actors(p)
            foreign, = self.actors(other)
            _, prot = encode_npc_info_for(p, self.npcs)
            self.assertEqual(prot, ServerProt.NPC_INFO_LARGE_V6)
            self.assertEqual(p.npc_info_state.high_res, [npc.index])
            self.assertEqual(list(browser_npc_slots(p, self.server, {})), [(0, npc.index, npc.type_id, npc)])
            self.assertIsNone(visible_browser_npc(p, self.server, foreign.index))
        self.kill(self.actors(guest)[0])
        self.exit(guest)
        self.assertEqual(guest.npc_info_state.render_distance, 23)
        self.tick(6)
        self.assertEqual(len(self.actors(self.p)), 1)
        self.exit(self.p)
        self.check_retired(self.p)

    def test_split_sees_owner_and_failed_listener_cannot_leak_parent(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 3
        self.tick(5)
        parent, = self.actors(p)
        x, z = parent.cur_x, parent.cur_z
        self.bus.subscribe_unbound("npc_death", Mock(side_effect=RuntimeError("listener")))
        with self.assertLogs("rsprox.combat", level="ERROR"):
            self.kill(parent)
        self.assertIsNone(self.manager.npcs.instance_id(parent))
        self.assertEqual([(n.type_id, n.cur_x, n.cur_z) for n in self.actors(p)],
                         [(3120, x, z), (3120, x + 1, z)])
        self.exit(p)
        self.check_retired(p)

    def test_healer_poll_stops_on_respawn(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 63
        self.tick(5)
        jad, = self.actors(p)
        jad.max_hp, jad.hp = 250, 100
        self.tick()
        self.assertEqual([n.type_id for n in self.actors(p)[1:]], [3128] * 4)
        jad.hp = jad.max_hp
        self.tick()
        self.assertFalse(p.fight_cave.healers_spawned)
        self.npcs.despawn(jad, 1)
        self.npcs.process_world_main(self.npcs.tick + 1)
        self.npcs.process_tick()
        jad.max_hp, jad.hp = 250, 100
        self.tick()
        self.assertEqual(len(self.actors(p)), 5)
        self.assertFalse(self.manager._scheduled)

    def test_exit_and_reentry_cancel_retired_callbacks(self):
        old = self.enter(self.p)
        self.tick()
        self.exit(self.p)
        self.check_retired(self.p)
        current = self.enter(self.p)
        self.assertIsNot(current, old)
        self.tick(4)
        self.server.combat_system.engage_npc.assert_not_called()
        self.tick()
        self.assertEqual(len(self.actors(self.p)), 1)
        self.assertFalse(self.manager.npcs.members(old.id))

    def test_retired_due_wave_cannot_spawn_after_another_callback_exits(self):
        self.manager.schedule(5, lambda: self.exit(self.p))
        self.enter(self.p)
        self.tick(5)
        self.check_retired(self.p)
        self.server.combat_system.engage_npc.assert_not_called()

    def test_pause_then_resume_next_wave_and_repeated_disconnect(self):
        p = self.p
        self.enter(p)
        self.tick(5)
        p.combat.last_combat = 5
        self.logout.request_logout(p, 5)
        self.assertTrue(p.logged_in)
        self.assertEqual(p.varps.get_varbit(1548), 1)
        self.kill(self.actors(p)[0])
        self.tick(12)
        self.assertFalse(self.actors(p))
        self.logout.request_logout(p, 17)
        self.logout.process()
        self.check_retired(p)
        data = self.saves.save_all(p)
        self.assertEqual(data["fight_cave"], dict(wave=2, rotation=2, result=None))
        for _ in range(2):
            p = self.resume(data)
            self.assertEqual((p.cur_x, p.cur_z, p.cur_level), cave.RESUME_COORD)
            self.tick(11)
            self.assertEqual([(n.cur_x, n.cur_z) for n in self.actors(p)], [(2401, 5085), (2385, 5104)])
            self.kill(self.actors(p)[0])
            self.logout.request_logout(p, self.server.tick)
            self.logout.request_logout(p, self.server.tick)
            self.tick()
            self.logout.process()
            self.check_retired(p)
            self.assertEqual(self.saves.save_all(p), data)

    def test_interrupted_victory_before_and_after_death_event(self):
        pet = self.enterContext(patch("content.pets.pet.award_pet_item"))
        self.server.drop_table_registry.roll.return_value = [(13225, 1)]
        for finished in (False, True):
            pet.reset_mock()
            self.server.drop_table_registry.roll.reset_mock()
            p = self.player()
            self.enter(p)
            p.fight_cave.wave = 63
            self.tick(5)
            jad, = self.actors(p)
            jad.dead = True
            if finished:
                self.kill(jad)
            self.logout.queue_logout(p)
            self.logout.process()
            self.check_retired(p)
            restored = self.resume(self.saves.save_all(p))
            self.bus.publish_unbound("session_engine_login", session=restored)
            self.tick(11)
            self.check_retired(restored)
            self.assertFalse(self.saves.save_all(restored))
            self.assertEqual(inv_count(_get_inv(restored), 6570), 1)
            self.assertEqual(inv_count(_get_inv(restored), 6529), 8032)
            if finished:
                self.server.drop_table_registry.roll.assert_not_called()
                pet.assert_not_called()
            else:
                self.server.drop_table_registry.roll.assert_called_once_with(3127)
                pet.assert_called_once_with(restored, self.server, 13225)

    def test_death_ends_attempt_and_pays_partial_reward_once(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 31
        self.tick(5)
        p.hp = 0
        player_death(p, p.combat)
        finish_death(self.server, p, p.combat)
        self.check_retired(p)
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), cave.EXIT_COORD)
        self.assertEqual(p.hp, p.max_hp)
        self.assertFalse(self.saves.save_all(p))
        self.assertEqual(inv_count(_get_inv(p), 6529), 992)
        self.assertFalse(inv_count(_get_inv(p), 6570))

    def test_teleport_abandons_without_resuming_or_paying(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 20
        telejump(p, 3222, 3218, 0)
        self.manager.sync_area(p)
        self.check_retired(p)
        self.assertFalse(self.saves.save_all(p))
        self.assertFalse(inv_count(_get_inv(p), 6529))

    def test_ground_rescue_and_full_backpack_preserve_ownership(self):
        p = self.p
        area = self.enter(p)
        p.fight_cave.wave = 63
        self.tick(5)
        jad, = self.actors(p)
        for slot in range(len(_get_inv(p))):
            _get_inv(p)[slot] = (6570, 1)
        self.ground.add(42, 3, 2400, 5088, area=area, tick=2, despawn_ticks=100, meta={"uses": 5})
        other = self.ground.add(42, 7, 2400, 5088)
        taken = self.ground.add(43, 1, 2400, 5088, area=area)
        self.ground.delete(taken)
        self.ground.schedule_drop(10, p.username, 44, 2400, 5088, 0, None, area=area)
        self.kill(jad)
        self.tick(3)
        self.ground.tick(10)
        self.check_retired(p)
        items = self.ground.find_at(*cave.EXIT_COORD)
        self.assertCountEqual([(o.obj_id, o.count) for o in items], [(42, 3), (44, 1), (6570, 1), (6529, 8032)])
        for item in items:
            self.assertTrue(item.visible_to(p.username))
            self.assertFalse(item.visible_to("other"))
        obj = next(o for o in items if o.obj_id == 42)
        self.assertEqual((obj.meta, obj.despawn_tick), ({"uses": 5}, 102))
        self.assertEqual(self.ground.find_at(2400, 5088, 0), [other])

    def test_invalid_checkpoint_does_not_create_run_or_reward(self):
        for wave, rotation, result in ((True, 1, None), (64, 0, None), (1, -1, None), (2, 0, "won")):
            self.saves.load_all(self.p, {"fight_cave": dict(wave=wave, rotation=rotation, result=result)})
            self.bus.publish_unbound("session_engine_login", session=self.p)
            self.check_retired(self.p)
            self.assertFalse(self.saves.save_all(self.p))

    def test_teleport_during_win_cannot_lose_or_duplicate_claim(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 63
        self.tick(5)
        self.kill(self.actors(p)[0])
        telejump(p, 3222, 3218, 0)
        self.manager.sync_area(p)
        self.tick(4)
        self.check_retired(p)
        self.assertFalse(self.saves.save_all(p))
        self.assertEqual(inv_count(_get_inv(p), 6570), 1)
        self.assertEqual(inv_count(_get_inv(p), 6529), 8032)

    def test_spawn_shortage_retries_entire_wave_at_original_rotation(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 2
        spawn = self.npcs.spawn
        with patch.object(self.npcs, "spawn", side_effect=lambda kind, *a, **k:
                          None if kind == 3117 else spawn(kind, *a, **k)):
            self.tick(5)
        self.assertFalse(self.actors(p) or self.npcs.npcs)
        self.assertEqual(p.fight_cave.rotation, 1)
        self.tick(2)
        self.assertEqual([(n.cur_x, n.cur_z) for n in self.actors(p)], [(2379, 5070), (2401, 5085)])
        self.server.combat_system.engage_npc.assert_called()

    def test_failed_split_retries_without_starting_next_wave(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 3
        self.tick(5)
        with patch.object(self.npcs, "spawn", return_value=None):
            self.kill(self.actors(p)[0])
            self.tick(4)
        self.assertEqual(p.fight_cave.wave, 3)
        self.tick(2)
        left, right = self.actors(p)
        self.kill(left)
        self.tick(6)
        self.assertEqual(self.actors(p), (right,))
        self.kill(right)
        self.tick(5)
        self.assertEqual(p.fight_cave.wave, 4)

    def test_logout_during_death_cannot_restart_lost_attempt(self):
        p = self.p
        self.enter(p)
        p.fight_cave.wave = 8
        self.tick(5)
        p.hp = 0
        player_death(p, p.combat)
        self.logout.queue_logout(p)
        self.logout.process()
        saved = self.saves.save_all(p)
        self.assertEqual(saved["fight_cave"]["result"], "lost")
        restored = self.resume(saved)
        self.check_retired(restored)
        self.assertEqual(inv_count(_get_inv(restored), 6529), 72)
        self.assertFalse(self.saves.save_all(restored))

    def test_ordinary_combat_logout_still_blocked_and_shortcuts_go_to_lobby(self):
        from api.cheat.commands import TELE_PLACES

        for place in ("fight", "fight_cave"):
            self.assertEqual(TELE_PLACES[place], (2441, 5171))
        self.p.combat.last_combat = 100
        self.logout.request_logout(self.p, 101)
        self.assertTrue(self.p.logged_in)

    def test_first_login_packet_uses_validated_checkpoint_instead_of_lobby(self):
        from api.account.loader.account_loader import AccountLoader

        repo = Mock()
        loader = AccountLoader(repo, persistence_registry=self.saves)
        for wave, rotation, result, expected in (
                (2, 4, None, cave.RESUME_COORD), (63, 4, "won", cave.EXIT_COORD),
                (12, 4, "lost", cave.EXIT_COORD), (64, 0, None, cave.EXIT_COORD),
                (True, 0, None, cave.EXIT_COORD), (3, -1, None, cave.EXIT_COORD)):
            repo.load.return_value = dict(cur_x=2438, cur_z=5168, cur_level=0,
                                          fight_cave=dict(wave=wave, rotation=rotation, result=result))
            save = loader.load("owner")
            self.assertEqual((save["cur_x"], save["cur_z"], save["cur_level"]), expected)
            self.assertEqual(repo.load.return_value["cur_z"], 5168)
        from content.pets.pet import PetPersistence

        self.saves.register(PetPersistence())
        repo.load.return_value = dict(cur_x=3222, cur_z=3218, cur_level=0, pet={})
        self.assertEqual(loader.load("ordinary"), repo.load.return_value)
