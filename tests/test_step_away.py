from engine.world import current_world
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.combat_scripts.pvn_combat_script import PvNCombatScript
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.instances.instance_region import InstanceRegionManager
from api.inv_plugin.held_op_script import HeldOpScript
from api.skills import production_task, skill_xp
from api.stats.stats import STAT_FIREMAKING, STAT_HUNTER, init_stats
from content.skills.firemaking.campfire import CampfirePlugin
from content.skills.firemaking.firemaking import FiremakingPlugin
from content.skills.hunter.hunter import HunterPlugin, _Trap
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import INV_WORN, _get_inv, get_inv, inv_count
from engine.game.loc_world import LocWorld
from engine.game.movement import process_movement, step_away, telejump
from engine.game.player_queue import is_delayed, process_queues
from engine.game.npc_type_decoder import NpcTypeData
from engine.game.npc_world import NpcWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.interact.interaction_state import InteractionState
from engine.map.map_loader import GameMapLoader
from engine.process.player_input_process import PlayerInputProcess
from engine.routefinder.collision_flags import BLOCK_PLAYERS, BLOCK_TILE
from engine.routefinder.collision_map import CollisionFlagMap
from net import client_encoders
from net.player_info import PlayerInfoState
from tests.bank_fixture import BankTestCase


WEST, EAST, SOUTH, NORTH = (3203, 3204), (3205, 3204), (3204, 3203), (3204, 3205)


def step_cases(order):
    """Exercise every fallback and a fully surrounded player for both blocker types."""
    for flag in (BLOCK_TILE, BLOCK_PLAYERS):
        for count, destination in enumerate((*order, (-1, -1))):
            yield order[:count], flag, destination


class StepAwayTest(BankTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(current_world(), "zone_updates"))
        self.server.tick = 100
        self.server.varbit_store = self.store
        self.server.combat_system = SimpleNamespace(equip_ctx=SimpleNamespace(server=self.server))

    def setup_tile(self, blocked=(), flag=BLOCK_TILE):
        self.ground = self.enterContext(patch.object(current_world(), "ground_objs", GroundObjRegistry()))
        self.bus = self.server.bus = EventBus()
        HeldOpScript().startup(self.bus, self.server)
        collision = CollisionFlagMap()
        collision.set(3204, 3204, 0, 0)
        for tile in blocked:
            collision.set(*tile, 0, flag)
        self.server.loc_world = LocWorld(collision, {})
        interactions = InteractionDispatcher(SimpleNamespace(locs={}), None)
        interactions.bus = self.bus
        interactions.loc_world = self.server.loc_world
        self.inputs = PlayerInputProcess(Mock(), interactions, self.bus, self.loader, Mock())
        player, _ = self.new_player("walker")
        player._collision_ref = collision
        player.cur_x = player.cur_z = 3204
        player.player_info_state = PlayerInfoState(1)
        player.combat = CombatState()
        player.stats = init_stats()
        player.worn = get_inv(player, INV_WORN)
        return player

    def assert_step(self, player, dest):
        self.assertEqual((player.target_x, player.target_z), dest)
        start = (player.cur_x, player.cur_z)
        loader = SimpleNamespace(collision=self.server.loc_world.collision)
        loader.find_path = partial(GameMapLoader.find_path, loader)
        process_movement(player, loader)
        self.assertEqual((player.cur_x, player.cur_z), start if dest == (-1, -1) else dest)
        self.assertEqual((player.target_x, player.target_z), (-1, -1))

    def send(self, player, packet):
        (opcode, _), payload = packet
        self.inputs._handle_client_packet(player, opcode, payload)

    def light_logs(self, player):
        FiremakingPlugin().startup(self.bus, self.server)
        _get_inv(player)[:2] = [(1511, 1), (590, 1)]
        player._fm_last_light_tick = 99
        self.send(player, client_encoders.if_buttont(149 << 16, 0, 1, 1511, 590))
        self.assertIsNone(_get_inv(player)[0])
        self.assertIsNotNone(self.ground.find(1511, player.cur_x, player.cur_z, receiver=player.username))

    def test_interrupted_ignition_never_consumes_a_replacement_log(self):
        for cause in ("move", "cancel", "pickup"):
            with self.subTest(cause=cause):
                player = self.setup_tile()
                self.light_logs(player)
                log = self.ground.find(1511, 3204, 3204, receiver=player.username)
                if cause == "move":
                    player.cur_x += 1
                elif cause == "cancel":
                    production_task.interrupt(player)
                else:
                    self.assertTrue(self.ground.delete(log))
                    log = self.ground.add(1511, 1, 3204, 3204,
                                  receiver=player.username, tick=100)
                self.bus.publish_unbound("player_tick", session=player, tick=100)
                player.cur_x = 3204
                for tick in (101, 102):
                    self.bus.publish_unbound("player_tick", session=player, tick=tick)
                self.assertIsNone(player._fm_task)
                self.assertIs(self.ground.find(1511, 3204, 3204, receiver=player.username), log)
                self.assertEqual(player.stats[STAT_FIREMAKING][1], 0)
                self.assertEqual(list(self.server.loc_world.dynamic_locs_at(3204, 3204, 0)), [])

    def reset_trap(self, *, net=False, fire_first=False):
        player = self.setup_tile()
        player.prev_x, player.prev_z = player.cur_x, player.cur_z
        hunter = HunterPlugin()
        player.stats[STAT_HUNTER][0] = 60
        if fire_first:
            self.light_logs(player)
        hunter.startup(self.bus, self.server)
        kind = hunter._net_by_young[9341] if net else hunter._kinds["box_trap"]
        prey = kind if net else hunter._prey_by_npc[2910]
        self.server.loc_world.loc_add(*NORTH, 0, prey.full_id, 10, 0)
        trap = _Trap(player.username, "net" if net else "portable", kind,
                     *NORTH, 0, 10, 0, [(*NORTH, prey.full_id)], [NORTH])
        trap.state, trap.prey = "collapsed", prey
        hunter._index_trap(trap)
        self.send(player, client_encoders.oploc(2, prey.full_id, *NORTH))
        process_interaction(player, None, self.bus, 100)
        self.assertIsNotNone(player.interaction)
        self.server.tick = player.action_delay
        with (patch.object(skill_xp, "stat_advance", wraps=skill_xp.stat_advance) as award,
              patch("content.pets.pet.try_skilling_pet") as pet):
            process_interaction(player, None, self.bus, self.server.tick)
            if net:
                pet.assert_not_called()
            else:
                pet.assert_called_once_with(player, self.server, STAT_HUNTER, 10033)
            award.assert_called_once_with(player, STAT_HUNTER, prey.d.xp)
        self.assertEqual(trap.state, "removed")
        self.assertGreater(player.stats[STAT_HUNTER][1], 0)
        self.assertEqual(inv_count(_get_inv(player), prey.item_id if net else 10033), 1)
        return player, hunter, player._hunter_relay.due_tick

    def test_ignition_replaces_box_and_net_reset_on_same_deadline(self):
        for net in (False, True):
            with self.subTest(net=net):
                player, hunter, due = self.reset_trap(net=net)
                inv = _get_inv(player)
                rewards = list(inv)
                xp = player.stats[STAT_HUNTER][1]
                FiremakingPlugin().startup(self.bus, self.server)
                self.server.tick = due - 1
                player._fm_last_light_tick = due - 2
                inv[20:22] = [(1511, 1), (590, 1)]
                rewards[21] = (590, 1)
                self.send(player, client_encoders.if_buttont(149 << 16, 20, 21, 1511, 590))
                self.assertEqual(player._fm_task.due_tick, due)
                self.assertIsNone(player._hunter_relay)
                with patch.object(skill_xp, "stat_advance", wraps=skill_xp.stat_advance) as award:
                    for tick in (due, due, due + 1, due + 3):
                        self.server.tick = tick
                        self.bus.publish_unbound("player_tick", session=player, tick=tick)
                    award.assert_called_once_with(player, STAT_FIREMAKING, 40.0)
                self.assertIsNone(self.ground.find(1511, 3204, 3204, receiver=player.username))
                self.assertGreater(player.stats[STAT_FIREMAKING][1], 0)
                self.assertEqual(player.stats[STAT_HUNTER][1], xp)
                self.assertEqual(list(inv), rewards)
                self.assertFalse(hunter._at)

    def test_reset_replaces_ignition_and_lays_once(self):
        player, hunter, due = self.reset_trap(fire_first=True)
        self.assertIsNone(player._fm_task)
        for tick in (due, due, due + 3, due + 4):
            self.server.tick = tick
            self.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.assertIsNotNone(self.ground.find(1511, 3204, 3204, receiver=player.username))
        self.assertEqual(player.stats[STAT_FIREMAKING][1], 0)
        self.assertEqual(inv_count(_get_inv(player), 10008), 0)
        trap, = hunter._by_owner[player.username]
        self.assertEqual((trap.x, trap.z), NORTH)

    def test_reset_cannot_spend_a_replacement_item(self):
        player, hunter, due = self.reset_trap()
        inv = _get_inv(player)
        slot = list(inv).index((10008, 1))
        inv[slot] = (1511, 1)
        self.bus.publish_unbound("player_tick", session=player, tick=due)
        self.assertEqual(inv[slot], (1511, 1))
        inv[slot] = (10008, 1)
        self.bus.publish_unbound("player_tick", session=player, tick=due + 1)
        self.assertEqual(inv[slot], (10008, 1))
        self.assertFalse(hunter._at)

    def test_net_reset_cannot_rebind_to_an_identical_sapling_before_payment(self):
        player, hunter, due = self.reset_trap(net=True)
        world = self.server.loc_world
        world.loc_add(*NORTH, 0, 9341, 10, 0)
        self.bus.publish_unbound("player_tick", session=player, tick=due)
        self.assertIsNone(player._hunter_relay)
        self.assertIsNone(getattr(player, "_hunter_build", None))
        self.assertNotIn((*NORTH, 0), hunter._at)
        self.assertEqual([inv_count(_get_inv(player), item) for item in (954, 303)], [1, 1])

    def test_net_reset_commits_materials_until_build_or_refund(self):
        for raced in (False, True):
            with self.subTest(raced=raced):
                player, hunter, due = self.reset_trap(net=True)
                inv = _get_inv(player)
                self.bus.publish_unbound("player_tick", session=player, tick=due)
                self.assertIsNotNone(player._hunter_build)
                self.assertEqual([inv_count(inv, item) for item in (954, 303)], [0, 0])
                player.cur_x += 1
                production_task.interrupt(player)
                if raced:
                    self.server.loc_world.remove_loc(*NORTH, 0, 9341, 10, 0)
                for tick in (due + 1, due + 2):
                    self.bus.publish_unbound("player_tick", session=player, tick=tick)
                self.assertIsNone(player._hunter_build)
                self.assertEqual((*NORTH, 0) in hunter._at, not raced)
                self.assertEqual([inv_count(inv, item) for item in (954, 303)], [int(raced)] * 2)

    def test_logout_cancels_reset_before_teardown(self):
        from engine.process.player_logout_process import PlayerLogoutProcess

        player, hunter, due = self.reset_trap()
        logout = PlayerLogoutProcess({player.player_index: player}, Mock(), bus=self.bus)
        logout.queue_logout(player)
        self.assertIsNone(player._hunter_relay)
        logout.process()
        self.bus.publish_unbound("player_tick", session=player, tick=due)
        self.assertEqual(inv_count(_get_inv(player), 10008), 1)
        self.assertFalse(hunter._by_owner)

    def test_reset_relay_requires_the_original_standing_tile(self):
        from content.skills.hunter.hunter_defs import RESET_RELAY_TICKS
        for moved in (False, True):
            with self.subTest(moved=moved):
                player = self.setup_tile()
                hunter = HunterPlugin()
                hunter.startup(self.bus, self.server)
                _get_inv(player)[0] = (10006, 1)
                self.send(player, client_encoders.if_buttonx(149 << 16, 2, 0, 10006))
                self.bus.publish_unbound("player_tick", session=player, tick=103)
                trap, = hunter._by_owner[player.username]
                trap.state = "collapsed"
                info = dict(x=trap.x, z=trap.z)
                interaction = player.interaction = InteractionState("loc", 2, "loc_op2", 1)
                interaction.keep_alive = Mock(wraps=interaction.keep_alive)
                hunter._op_reset(player, info, 104, interaction)
                interaction.keep_alive.assert_called_once()
                due = player.action_delay
                hunter._op_reset(player, info, due, interaction)
                self.assertIsNotNone(player._hunter_relay)
                if moved:
                    player.cur_z += 1
                with patch.object(hunter, "_begin_lay") as begin:
                    for tick in (due + RESET_RELAY_TICKS, due + RESET_RELAY_TICKS + 1):
                        self.bus.publish_unbound("player_tick", session=player, tick=tick)
                    self.assertEqual(begin.call_count, int(not moved))
                self.assertIsNone(player._hunter_relay)

    def test_west_reopens_only_after_last_player_blocker_leaves(self):
        player = self.setup_tile()
        collision = player._collision_ref
        world = NpcWorld(collision, npc_types={
            1: NpcTypeData(1, block_walk=1),
            2: NpcTypeData(2, block_walk=2),
        })
        world.spawn(1, *WEST, 0)
        first = world.spawn(2, *WEST, 0)
        last = world.spawn(2, *WEST, 0)
        world.delete(first)
        step_away(player, collision)
        self.assert_step(player, EAST)
        telejump(player, 3204, 3204)
        world.delete(last)
        step_away(player, collision)
        self.assert_step(player, WEST)

    def test_fire_tries_north_before_south_and_still_lights_when_blocked(self):
        for blocked, flag, dest in step_cases((WEST, EAST, NORTH, SOUTH)):
            with self.subTest(blocked=blocked, flag=flag):
                player = self.setup_tile(blocked, flag)
                self.light_logs(player)
                self.bus.publish_unbound("player_tick", session=player, tick=101)
                self.assert_step(player, dest)
                self.assertEqual(self.server.loc_world.live_loc_is(3204, 3204, 0, 5249)[0], 10)
                self.assertGreater(player.stats[STAT_FIREMAKING][1], 0)
                self.assertIsNone(self.ground.find(1511, 3204, 3204, receiver=player.username))

    def test_fire_expiry_does_not_follow_a_reused_instance_slot(self):
        player = self.setup_tile()
        world = self.server.loc_world
        loader = Mock(static_locs=world.static_locs, loc_angles=world.loc_angles, collision=world.collision)
        regions = InstanceRegionManager(loader)
        regions.loc_world = world
        region = regions.allocate([12850])
        tile = region.to_instance(3204, 3204)
        player.cur_x, player.cur_z = tile
        self.light_logs(player)
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        self.assertEqual(world.live_loc_is(*tile, 0, 5249)[0], 10)
        regions.free(region)
        replacement = regions.allocate([12850])
        self.assertEqual(replacement.to_instance(3204, 3204), tile)
        world.place_loc(*tile, 0, 5249, 10, 1)
        world.process_reverts(500, {})
        self.assertIsNone(self.ground.find(592, *tile))
        self.assertEqual(world.live_loc_is(*tile, 0, 5249), (10, 1))
        regions.free(replacement)

    def test_fire_expires_once_and_leaves_ashes(self):
        player = self.setup_tile()
        world = self.server.loc_world
        world.begin_cycle(101)
        self.light_logs(player)
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        world.process_reverts(300, {})
        self.assertIsNone(self.ground.find(592, 3204, 3204))
        world.process_reverts(301, {})
        self.assertEqual(world.live_loc_is(3204, 3204, 0, 5249), (None, None))
        self.assertIsNotNone(self.ground.find(592, 3204, 3204))
        world.process_reverts(302, {})
        self.assertEqual(self.ground.find(592, 3204, 3204).count, 1)

    def test_converting_and_extending_a_fire_only_expires_the_last_placement(self):
        player = self.setup_tile()
        world = self.server.loc_world
        world.begin_cycle(101)
        self.light_logs(player)
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        self.server.dumps_loader = self.loader
        camp = CampfirePlugin()
        camp.startup(self.bus, self.server)
        _get_inv(player)[0] = (1511, 1)
        tile = 3204, 3204, 0
        self.bus.publish("loc_u_obj", 1511, session=player, info=dict(id=5249, x=3204, z=3204, obj=1511))
        loc = camp._fire_to_campfire_id[5249]
        self.assertEqual(world.live_loc_is(*tile, loc), (10, 1))
        self.assertEqual(camp._campfire_remaining(*tile), 102)
        world.begin_cycle(201)
        from content.skills.firemaking.campfire_defs import CAMPFIRE_MAX_TICKS
        world.capture_loc(*tile, loc).extend(110, CAMPFIRE_MAX_TICKS)
        self.assertEqual(camp._campfire_remaining(*tile), 112)
        world.process_reverts(301, {})
        self.assertIsNone(self.ground.find(592, *tile))
        self.assertEqual(world.live_loc_is(*tile, loc), (10, 1))
        world.process_reverts(313, {})
        self.assertEqual(self.ground.find(592, *tile).count, 1)
        self.assertIsNone(world.remaining_ticks(*tile, 10))

    def test_tenders_share_extensions_but_cannot_spend_on_an_identical_new_fire(self):
        first = self.setup_tile()
        second, _ = self.new_player("tender")
        second.cur_x, second.cur_z, second.cur_level = 3205, 3204, 0
        second.stats = init_stats()
        second.combat = CombatState()
        second.player_info_state = PlayerInfoState(2)
        self.server.dumps_loader = self.loader
        camp = CampfirePlugin()
        camp.startup(self.bus, self.server)
        loc = camp._fire_to_campfire_id[5249]
        tile = (*NORTH, 0)
        world = self.server.loc_world
        world.begin_cycle(100)
        fire = world.place_loc(*tile, loc, 10, 1, duration=5)
        info = dict(id=loc, x=NORTH[0], z=NORTH[1], obj=1511)
        for player in (first, second):
            _get_inv(player)[:3] = [(590, 1), (1511, 1), (1511, 1)]
            self.bus.publish("loc_u_obj", 1511, session=player, info=info)
        with patch("api.skills.skill_xp.stat_advance") as xp:
            for player in (first, second):
                self.bus.publish_unbound("player_tick", session=player, tick=101)
            self.assertTrue(fire.active)
            self.assertEqual(xp.call_count, 2)
            self.assertEqual(camp._campfire_remaining(*tile), 5 + 2 * camp._logs[1511].log_ticks)
            world.place_loc(*tile, loc, 10, 1, duration=10)
            for player in (first, second):
                for tick in range(102, 112):
                    self.bus.publish_unbound("player_tick", session=player, tick=tick)
                self.assertIsNone(player._campfire_tend_task)
                self.assertEqual(_get_inv(player)[2], (1511, 1))
            self.assertEqual(xp.call_count, 2)
            self.assertEqual(camp._campfire_remaining(*tile), 10)

    def test_registered_gathering_and_stalls_restore_the_original_placement(self):
        from api.skills.skill_registry import SkillRegistry
        from content.skills.thieving.thieving import ThievingStallsPlugin
        from content.skills.woodcutting.woodcutting import WoodcuttingPlugin

        for plugin, event, verb in ((WoodcuttingPlugin(), "loc_op1_text", "chop down"),
                                    (ThievingStallsPlugin(), "loc_op2_text", "steal-from")):
            with self.subTest(action=verb):
                player = self.setup_tile()
                server = self.server
                server.skill_registry = SkillRegistry()
                server.npc_world = NpcWorld()
                server.tick = 100
                with patch.object(plugin, "_register_bonuses"):
                    plugin.startup(self.bus, server)
                player.stats[plugin.STAT][0] = 99
                if isinstance(plugin, WoodcuttingPlugin):
                    entry = next(e for e in plugin._nodes.values() if e.node.deplete_chance == 0)
                    _get_inv(player)[0] = (1351, 1)
                    empty = entry.depleted_id
                else:
                    entry = next(iter(plugin._nodes.values()))
                    empty = entry.empty_id
                world = server.loc_world
                tile = 3205, 3204, 0
                world.loc_angles[*tile, entry.loc_id] = (10, 3)
                info = dict(id=entry.loc_id, x=3205, z=3204)
                interaction = player.interaction = InteractionState("loc", plugin.OPS[0], event, hash(verb))
                self.bus.publish(event, hash(verb), session=player, info=info, interaction=interaction)
                self.assertGreater(player.action_delay, server.tick)
                server.tick = player.action_delay
                world.begin_cycle(server.tick)
                with patch("api.skills.gathering_loc.stat_random", return_value=True), patch(
                        "content.pets.pet.try_skilling_pet"):
                    self.bus.publish(event, hash(verb), session=player, info=info, interaction=interaction)
                self.assertEqual(world.live_loc_is(*tile, empty), (10, 3))
                due = server.tick + world.remaining_ticks(*tile, 10)
                world.process_reverts(due - 1, {})
                self.assertEqual(world.live_loc_is(*tile, empty), (10, 3))
                world.process_reverts(due, {})
                self.assertEqual(world.live_loc_is(*tile, entry.loc_id), (10, 3))

    def test_temporary_swap_is_idempotent_and_cannot_restore_over_replacement(self):
        self.setup_tile()
        world = self.server.loc_world
        tile = 3204, 3204, 0
        world.loc_angles[*tile, 1276] = (10, 3)
        self.assertTrue(world.swap_if_live(*tile, 1276, 1342, duration=5))
        self.assertFalse(world.swap_if_live(*tile, 1276, 1342, duration=10))
        world.process_reverts(5, {})
        self.assertEqual(world.live_loc_is(*tile, 1276), (10, 3))
        self.assertTrue(world.swap_if_live(*tile, 1276, 1342, duration=5))
        world.place_loc(*tile, 1342, 10, 3)
        world.process_reverts(10, {})
        self.assertEqual(world.live_loc_is(*tile, 1342), (10, 3))

    def test_changing_floor_during_ignition_leaves_logs_on_original_tile(self):
        player = self.setup_tile()
        self.light_logs(player)
        player.cur_level = 1
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        player.cur_level = 0
        self.bus.publish_unbound("player_tick", session=player, tick=102)
        self.assertIsNotNone(self.ground.find(1511, 3204, 3204, receiver=player.username))
        self.assertEqual(list(self.server.loc_world.dynamic_locs_at(3204, 3204, 0)), [])
        self.assertEqual(player.stats[STAT_FIREMAKING][1], 0)
        self.assertEqual((player.target_x, player.target_z), (-1, -1))

    def test_dismantle_waits_for_each_trap_deadline(self):
        for style in ("pitfall", "net"):
            with self.subTest(style=style):
                player = self.setup_tile()
                hunter = HunterPlugin()
                hunter.startup(self.bus, self.server)
                pit = style == "pitfall"
                kind = hunter._pit_by_base[19259] if pit else next(iter(hunter._net_by_young.values()))
                trap = _Trap(player.username, style, kind, *NORTH, 0, 10, 0, [], [NORTH])
                if pit:
                    hunter._pits[(*NORTH, 0, player.username)] = trap
                    dismantle = hunter._op_pit_dismantle
                else:
                    hunter._index_trap(trap)
                    dismantle = hunter._op_dismantle
                info = dict(x=NORTH[0], z=NORTH[1])
                interaction = player.interaction = InteractionState("loc", 1, "loc_op1", 1)
                interaction.keep_alive = Mock(wraps=interaction.keep_alive)
                dismantle(player, info, 100, interaction)
                due = player.action_delay
                self.assertGreater(due, 100)
                for tick in range(101, due):
                    dismantle(player, info, tick, interaction)
                self.assertNotEqual(trap.state, "removed")
                dismantle(player, info, due, interaction)
                self.assertEqual(interaction.keep_alive.call_count, due - 100)
                self.assertEqual(trap.state, "removed")

    def test_net_reset_uses_the_actual_resume_tick_once(self):
        from content.skills.hunter.hunter_defs import RESET_RELAY_TICKS
        player = self.setup_tile()
        hunter = HunterPlugin()
        hunter.startup(self.bus, self.server)
        kind = next(iter(hunter._net_by_young.values()))
        trap = _Trap(player.username, "net", kind, *NORTH, 0, 10, 0, [], [NORTH])
        trap.state = "collapsed"
        hunter._index_trap(trap)
        info = dict(x=NORTH[0], z=NORTH[1])
        interaction = player.interaction = InteractionState("loc", 2, "loc_op2", 1)
        hunter._op_reset(player, info, 100, interaction)
        due = player.action_delay
        hunter._op_reset(player, info, due, interaction)
        late = due + RESET_RELAY_TICKS + 1
        with patch.object(hunter, "_begin_net") as begin:
            for tick in (due, late, late + 1):
                self.bus.publish_unbound("player_tick", session=player, tick=tick)
            begin.assert_called_once_with(player, kind, *NORTH, 0, late, quiet=True)

    def test_paid_pit_build_stays_anchored_and_refunds_once_on_replacement(self):
        for change in ("move", "remove", "replace"):
            with self.subTest(change=change):
                player = self.setup_tile()
                player.stats[STAT_HUNTER][0] = 31
                hunter = HunterPlugin()
                hunter.startup(self.bus, self.server)
                inv = _get_inv(player)
                inv[:2] = [(946, 1), (1511, 1)]
                world = self.server.loc_world
                base = next(iter(hunter._pit_by_base))
                tile = (*NORTH, 0)
                world.loc_add(*tile, base, 10, 0)
                info = dict(id=hunter._pit_empty_id, base_id=base, x=NORTH[0], z=NORTH[1])
                self.bus.publish("loc_op3", hunter._pit_empty_id, session=player, tick=100, info=info)
                self.assertIsNone(inv[1])
                player.cur_level = 1
                if change == "remove":
                    world.loc_del(*tile, base, 10, 0)
                elif change == "replace":
                    world.loc_add(*tile, base, 10, 0)
                for tick in (101, 102, 103):
                    self.bus.publish_unbound("player_tick", session=player, tick=tick)
                self.assertIsNone(player._hunter_build)
                self.assertEqual((*tile, player.username) in hunter._pits, change == "move")
                self.assertEqual(inv[1], None if change == "move" else (1511, 1))
                self.assertIsNone(inv[2])

    def test_pit_jump_only_starts_pursuit_after_landing_on_the_same_trap(self):
        for change in ("none", "teleport", "replace pit"):
            with self.subTest(change=change):
                player = self.setup_tile()
                hunter = HunterPlugin()
                hunter.startup(self.bus, self.server)
                trap = _Trap(player.username, "pitfall", None, *NORTH, 0, 10, 0, [], ())
                key = (*NORTH, 0, player.username)
                hunter._pits[key] = trap
                player.player_index = 1
                self.server.npc_world = NpcWorld()
                beast = self.server.npc_world.spawn(2908, 3204, 3202, 0)
                _get_inv(player)[0] = (10029, 1)
                self.bus.publish("npc_op1", 2908, session=player, tick=98, info={"npc": beast})
                self.bus.publish("loc_op1", 19228, session=player, tick=100, info={"x": 3204, "z": 3205})
                self.assertFalse(is_delayed(player))
                self.assertEqual(player.action_delay, 103)
                if change == "teleport":
                    telejump(player, 3200, 3200)
                elif change == "replace pit":
                    hunter._pits[key] = _Trap(player.username, "pitfall", None, *NORTH, 0, 10, 0, [], ())
                process_queues(player)
                if change == "none":
                    self.assertEqual((player.cur_x, player.cur_z), (3204, 3207))
                    self.assertIs(player._hunter_pursuit["trap"], trap)
                    self.assertIsNone(beast.target_index)
                else:
                    self.assertEqual(player.cur_z, 3200 if change == "teleport" else 3204)
                    self.assertIsNone(getattr(player, "_hunter_pursuit", None))
                    self.assertEqual(beast.target_index, 1)

    def test_pit_pursuit_cannot_take_over_a_reused_slot(self):
        player = self.setup_tile()
        player.player_index = 1
        world = self.server.npc_world = NpcWorld()
        hunter = HunterPlugin()
        hunter.startup(self.bus, self.server)
        trap = _Trap(player.username, "pitfall", hunter._pit_by_base[19259], *NORTH, 0, 10, 0, [], ())
        hunter._pits[(*NORTH, 0, player.username)] = trap
        beast = world.spawn(2908, 3204, 3202, 0)
        _get_inv(player)[0] = (10029, 1)
        self.bus.publish("npc_op1", 2908, session=player, tick=98, info={"npc": beast})
        self.bus.publish("loc_op1", 19228, session=player, tick=100, info={"x": 3204, "z": 3205})
        process_queues(player)
        self.assertIs(player._hunter_pursuit["trap"], trap)
        world.delete(beast)
        world._next_index = beast.index
        other = world.spawn(2908, 3204, 3202, 0)
        self.assertEqual(other.index, beast.index)
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        self.assertIsNone(player._hunter_pursuit)
        self.assertIsNone(player._hunter_teased)
        self.assertEqual((other.cur_x, other.cur_z), (3204, 3202))
        self.assertIsNone(other.target_index)

    def test_logout_releases_only_the_original_hunters_tease(self):
        for replace in (False, True):
            with self.subTest(replace=replace):
                player = self.setup_tile()
                player.player_index = 7
                world = self.server.npc_world = NpcWorld()
                HunterPlugin().startup(self.bus, self.server)
                beast = world.spawn(2908, 3204, 3202, 0)
                _get_inv(player)[0] = (10029, 1)
                self.bus.publish("npc_op1", 2908, session=player, tick=98, info={"npc": beast})
                owner = player
                if replace:
                    owner, _ = self.new_player("replacement")
                    owner.player_index = 7
                    owner.player_info_state = PlayerInfoState(7)
                    owner.combat = CombatState()
                    _get_inv(owner)[0] = (10029, 1)
                    self.bus.publish("npc_op1", 2908, session=owner, tick=99, info={"npc": beast})
                self.assertEqual(beast.target_index, 7)
                self.bus.publish_unbound("session_logout", session=player)
                self.assertIsNone(player._hunter_teased)
                self.assertEqual(beast.target_index, 7 if replace else None)
                self.assertIs(beast.target_combat, owner.combat.identity if replace else None)

    def test_snare_cannot_catch_a_respawned_bird(self):
        player = self.setup_tile()
        world = self.server.npc_world = NpcWorld()
        hunter = HunterPlugin()
        hunter.startup(self.bus, self.server)
        hunter.rng = Mock(randrange=Mock(return_value=0), random=Mock(return_value=0))
        _get_inv(player)[0] = (10006, 1)
        self.send(player, client_encoders.if_buttonx(149 << 16, 2, 0, 10006))
        self.bus.publish_unbound("player_tick", session=player, tick=103)
        trap, = hunter._by_owner[player.username]
        bird = world.spawn(5549, trap.x, trap.z, 0, stationary=True)
        for tick in range(104, 121):
            self.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.assertEqual(trap.engagement["phase"], "animated")
        world.despawn(bird, 1)
        world.process_world_main(1)
        world.process_tick()
        self.bus.publish_unbound("player_tick", session=player, tick=121)
        self.assertIs(world.get(bird.index), bird)
        self.assertEqual(trap.state, "active")
        self.assertIsNone(trap.prey)
        self.assertFalse(hunter._engaged)
        for tick in range(122, 125):
            self.bus.publish_unbound("player_tick", session=player, tick=tick)
        self.assertIsNone(world.get(bird.index))
        self.assertEqual(trap.state, "collapsed")
        self.assertEqual(trap.prey.npc_id, bird.type_id)
        self.assertFalse(hunter._engaged)

    def test_snare_tries_south_before_north_and_still_sets_when_blocked(self):
        for blocked, flag, dest in step_cases((WEST, EAST, SOUTH, NORTH)):
            with self.subTest(blocked=blocked, flag=flag):
                player = self.setup_tile(blocked, flag)
                HunterPlugin().startup(self.bus, self.server)
                _get_inv(player)[0] = (10006, 1)
                self.send(player, client_encoders.if_buttonx(149 << 16, 2, 0, 10006))
                self.bus.publish_unbound("player_tick", session=player, tick=103)
                self.assert_step(player, dest)
                self.assertEqual(self.server.loc_world.live_loc_is(3204, 3204, 0, 9345)[0], 10)

    def test_changing_floor_abandons_snare_setup(self):
        player = self.setup_tile()
        HunterPlugin().startup(self.bus, self.server)
        _get_inv(player)[0] = (10006, 1)
        self.send(player, client_encoders.if_buttonx(149 << 16, 2, 0, 10006))
        player.cur_level = 1
        self.bus.publish_unbound("player_tick", session=player, tick=103)
        self.assertIsNone(player._hunter_lay)
        self.assertIsNotNone(self.ground.find(10006, 3204, 3204, receiver=player.username))
        self.assertEqual(list(self.server.loc_world.dynamic_locs_at(3204, 3204, 0)), [])
        self.assert_step(player, (-1, -1))

    def test_deadfall_rechecks_live_boulder_and_refunds_a_lost_race(self):
        for replaced in (False, True):
            with self.subTest(replaced=replaced):
                player = self.setup_tile()
                player.stats[STAT_HUNTER][0] = 23
                HunterPlugin().startup(self.bus, self.server)
                inv = _get_inv(player)
                inv[:2] = [(946, 1), (1511, 1)]
                world = self.server.loc_world
                tile = (3204, 3203, 0)
                world.loc_add(*tile, 19215, 10, 2)
                self.bus.publish("loc_op1", 19215, session=player, tick=100,
                                 info={"id": 19215, "x": tile[0], "z": tile[1]})
                self.assertIsNone(_get_inv(player)[1])
                if replaced:
                    world.loc_add(*tile, 9341, 10, 0)
                for tick in (101, 102):
                    self.bus.publish_unbound("player_tick", session=player, tick=tick)
                if replaced:
                    self.assertEqual(world.live_loc_is(*tile, 9341), (10, 0))
                    self.assertEqual(_get_inv(player)[1], (1511, 1))
                else:
                    self.assertEqual(world.live_loc_is(*tile, 19217), (10, 2))
                    self.assertIsNone(_get_inv(player)[1])

    def test_net_build_steps_only_a_player_standing_on_the_net(self):
        for start, blocked, dest in (
            ((3204, 3204), (), WEST),
            ((3204, 3204), (WEST,), EAST),
            ((3204, 3204), (WEST, EAST, SOUTH, NORTH), (-1, -1)),
            ((3205, 3203), (), (-1, -1)),
        ):
            with self.subTest(start=start, blocked=blocked):
                player = self.setup_tile(blocked, BLOCK_PLAYERS)
                player.cur_x, player.cur_z = player.prev_x, player.prev_z = start
                player.stats[STAT_HUNTER][0] = 29
                HunterPlugin().startup(self.bus, self.server)
                _get_inv(player)[:2] = [(954, 1), (303, 1)]
                world = self.server.loc_world
                world.loc_add(3204, 3203, 0, 9341, 10, 0)
                self.send(player, client_encoders.oploc(1, 9341, 3204, 3203))
                process_interaction(player, None, self.bus, 100)
                self.bus.publish_unbound("player_tick", session=player, tick=101)
                self.assertEqual(world.live_loc_is(3204, 3204, 0, 9343)[0], 10)
                self.assert_step(player, dest)

    def test_overlapping_attack_tries_south_before_north_without_swinging(self):
        self.server.magic_spell_registry = SimpleNamespace(combat_spells=lambda: ())
        self.server.combat_system = SimpleNamespace(
            equipment=EquipmentDefs(self.server.entity_defs), autocast_slot_to_child={}, seq_durations={},
            npc_combat=None)
        for blocked, flag, dest in step_cases((WEST, EAST, SOUTH, NORTH)):
            with self.subTest(blocked=blocked, flag=flag):
                player = self.setup_tile(blocked, flag)
                PvNCombatScript().startup(self.bus, self.server)
                world = self.server.npc_world = NpcWorld(self.server.loc_world.collision)
                world.spawn(42, 3204, 3204, 0, stationary=True)
                npc = world.get(1)
                player.combat.target_index = npc.index
                self.assertTrue(self.bus.publish("npc_op2_text", hash("attack"), session=player,
                                                 npc=npc, info={"npc": npc}))
                self.assert_step(player, dest)
                self.assertFalse(player.combat.pending_hits)

    def test_replacing_a_ground_item_cannot_complete_the_old_action(self):
        for item in (1511, 10006):
            with self.subTest(item=item):
                player = self.setup_tile()
                if item == 1511:
                    self.light_logs(player)
                else:
                    HunterPlugin().startup(self.bus, self.server)
                    _get_inv(player)[0] = (item, 1)
                    self.send(player, client_encoders.if_buttonx(149 << 16, 2, 0, item))
                old = self.ground.find(item, 3204, 3204, receiver=player.username)
                self.assertTrue(self.ground.delete(old))
                new = self.ground.add(item, 1, 3204, 3204, receiver=player.username)
                self.bus.publish_unbound("player_tick", session=player, tick=103)
                self.assertIs(self.ground.find(item, 3204, 3204, receiver=player.username), new)
                self.assertEqual(list(self.server.loc_world.dynamic_locs_at(3204, 3204, 0)), [])
                self.assert_step(player, (-1, -1))

    def test_frozen_firemaker_lights_without_stepping(self):
        player = self.setup_tile()
        self.light_logs(player)
        player.combat.frozen_until = 102
        self.bus.publish_unbound("player_tick", session=player, tick=101)
        self.assertGreater(player.stats[STAT_FIREMAKING][1], 0)
        self.assert_step(player, (-1, -1))
