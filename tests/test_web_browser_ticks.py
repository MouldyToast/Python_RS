from engine.world import current_world
import json
from collections import deque
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from engine.game.movement import process_movement
from engine.game.ground_obj import GroundObjRegistry
from engine.game.proj_types import PROJ_BOLT, ProjAnim
from net import interface_output, interface_codecs
from api.player_output.output import _broadcast_proj_anim, _send_npc_spotanim, _send_player_spotanim, _synth_sound
from net.social_codecs import game_message
from net.script_codecs import run_client_script
from engine.game.npc_type_decoder import NpcTypeData, decode_npc
from engine.routefinder.collision_map import CollisionFlagMap
from net.browser_server import browser_player_position, relay_input, relay_ticks, visible_browser_obj, visible_ground_items
from net.input_codecs import decode_set_heading
from net.native_client_r243 import NativeClientR243
from net.rebuild_r243 import encode_rebuild_normal_v3, encode_rebuild_region_v2
from net.rebuild import npc_build_base
from net.packet_framing import JagBuf
from net.huffman import HuffmanCodec
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry
from net.player_session import PlayerSession
from net.protocol_defs_r243 import ClientProt, ServerProt
from net.worldentity_codecs import decode_world_entity_option


class BrowserTickTests(unittest.IsolatedAsyncioTestCase):
    def test_riders_keep_their_packet_world_when_deck_coordinates_are_reused(self):
        rider = SimpleNamespace(cur_x=6435, cur_z=35, cur_level=1, player_info_state=SimpleNamespace())
        for world in (1024, 1025):
            rider.worldentity_ride = (world, 3053, 3193, 0)
            for observer in (None, SimpleNamespace()):
                position = browser_player_position(rider, 0, observer=observer)
                self.assertEqual(position["worldViewId"], world)
                self.assertTrue(position["onWorldEntity"])
        rider.worldentity_ride = None
        self.assertNotIn("worldViewId", browser_player_position(rider, 0))

    def test_deck_items_follow_tracked_worlds_and_take_requires_its_deck(self):
        from api.sailing.boat_manager import BoatRecord
        from net.worldentity_info import WorldEntityTracker
        self.addCleanup(current_world().zone_updates.clear_pending)
        registry = GroundObjRegistry()
        game = SimpleNamespace(ground_objs=registry, entity_defs=SimpleNamespace(objs={}))
        item = registry.add(995, 17, 6435, 35, 1)
        tracker = WorldEntityTracker()
        observer = SimpleNamespace(cur_level=0, username="observer", visible_zone_keys=set(), we_tracker=tracker)
        region = SimpleNamespace(contains=lambda x, z: (x, z) == (6435, 35))
        deck = BoatRecord(1024, None, None, region, 1, 1, 1, b"", None, lambda _: ())
        with patch.object(current_world(), "live_boats", {1024: deck}):
            self.assertEqual(list(visible_ground_items(game, observer)), [])
            tracker.allocations[1024] = deck.allocation
            self.assertEqual(next(visible_ground_items(game, observer))["worldViewId"], 1024)
            self.assertIs(visible_browser_obj(observer, game, item.uid), item)
            self.assertIsNone(visible_browser_obj(observer, game, item.uid, for_action=True))
            observer.worldentity_ride = (1024, 3053, 3193, 0)
            observer.cur_level = 1
            self.assertIs(visible_browser_obj(observer, game, item.uid, for_action=True), item)

    async def test_world_entity_options_use_revision_243_index_and_control_transforms(self):
        writes = []
        native = SimpleNamespace(
            _outbound=SimpleNamespace(send_raw=lambda packet, payload: (packet, payload)),
            _writer=SimpleNamespace(write=writes.append, drain=AsyncMock()),
        )
        # rsprox v243 OpWorldEntity1–5Decoder, with an asymmetric index.
        for op, expected in enumerate(("dc0500", "055c00", "05dc00", "dc0580", "00dc05"), 1):
            await NativeClientR243.opworldentity(native, op, 1500)
            packet, payload = writes[-1]
            self.assertEqual(packet, getattr(ClientProt, f"OPWORLDENTITY{op}"))
            self.assertEqual(payload, bytes.fromhex(expected))
            self.assertEqual(decode_world_entity_option(op, payload), 1500)

    async def test_heading_uses_revision_243_alt3_byte(self):
        writes = []
        native = SimpleNamespace(
            _outbound=SimpleNamespace(send_raw=lambda packet, payload: (packet, payload)),
            _writer=SimpleNamespace(write=writes.append, drain=AsyncMock()),
        )
        for heading in range(16):
            await NativeClientR243.set_heading(native, heading)
            packet, payload = writes[-1]
            self.assertEqual(packet, ClientProt.SET_HEADING)
            self.assertEqual(payload, bytes([128 - heading]))
            self.assertEqual(decode_set_heading(payload), heading)

    async def test_public_filter_input_validates_modes_before_native_packet_49(self):
        writer = SimpleNamespace(write=Mock(), drain=AsyncMock())
        native = NativeClientR243(None, writer, [0] * 4, 1)
        native._outbound = Mock()

        async def stream():
            for modes in ((True, 0, 0), (-1, 0, 0), (5, 0, 0), (1, 3, 0), (0, 0, 3), (4, 1, 2)):
                yield json.dumps(dict(type="chat_filter", publicMode=modes[0], privateMode=modes[1],
                                      tradeMode=modes[2]))

        await relay_input(stream(), native, SimpleNamespace(), None)
        self.assertEqual(ClientProt.SET_CHATFILTERSETTINGS, (49, 3))
        native._outbound.send_raw.assert_called_once_with(ClientProt.SET_CHATFILTERSETTINGS, b"\x04\x01\x02")
        writer.drain.assert_awaited_once()

    def test_public_chat_projection_follows_native_observer_visibility(self):
        registry = PlayerRegistry(huffman=HuffmanCodec(bytes([8]) * 256))
        sender, nearby, distant = (
            PlayerInfoState(index, name, registry)
            for index, name in enumerate(("Sender", "Nearby", "Distant"), start=1)
        )
        for player, x in ((sender, 3222), (nearby, 3223), (distant, 3400)):
            player._cur_x, player._cur_z, player._cur_level = x, 3218, 0
            registry.register(player.local_index, player)
            player.browser_chat_updates = {}
        sender.set_chat("Café!", colour=14, effect=1, pattern=b"\x01\x23")
        for player in (sender, nearby, distant):
            player.prepare_tick()
        for player in (sender, nearby, distant):
            player.encode_tick()
        sender.clear_pending()
        expected = {1: [{
            "name": "Sender", "text": "Café!", "serverId": 1, "allocation": 1,
            "colorId": 14, "effectId": 1, "pattern": [1, 35],
        }]}
        self.assertEqual(sender.browser_chat_updates, expected)
        self.assertEqual(nearby.browser_chat_updates, expected)
        self.assertEqual(distant.browser_chat_updates, {})

    async def test_widget_packets_preserve_native_order_and_revision_243_fields(self):
        small = JagBuf()
        small.p1_alt1(-45)
        small.p2_alt3(261)
        large = JagBuf()
        large.p4_alt3(-0x1234567)
        large.p2_alt2(1781)
        packets = [
            (ServerProt.VARP_RESET[0], b""),
            (ServerProt.VARP_SMALL[0], small.to_bytes()),
            (ServerProt.VARP_LARGE[0], large.to_bytes()),
            (ServerProt.IF_OPENTOP[0], interface_output.open_top(378)[1]),
            (ServerProt.IF_SETEVENTS_V2[0], interface_codecs.set_events(378, 72, -1, 257, 0x8000000100120400)),
            (ServerProt.IF_SETTEXT[0], interface_output.set_text(378, 6, 'Café')[1]),
            (ServerProt.MESSAGE_GAME[0], game_message('A café table.')[1]),
            (ServerProt.RUNCLIENTSCRIPT[0], run_client_script(1207, -7, 'é', 123, 'end')[1]),
        ]
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *packets, (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        tick = json.loads(socket.send.await_args.args[0])
        script = """
import assert from "node:assert/strict";
import { decodeServerPacket } from "./web/network/packet/ServerBinaryDecoder.js";
const packets = JSON.parse(process.argv[1]).serverPackets;
const decoded = packets.map(({type, bytes}) => decodeServerPacket(type, Buffer.from(bytes, "base64")));
assert.deepEqual(decoded, [
    { type: "varp_reset", payload: {} },
    { type: "varp", payload: { varpId: 261, value: -45 } },
    { type: "varp", payload: { varpId: 1781, value: -0x1234567 } },
    { type: "widget", payload: { action: "set_root", groupId: 378 } },
    { type: "widget", payload: { action: "set_flags_range", uid: (378 << 16) | 72, fromSlot: -1,
        toSlot: 257, flags: 0x120400, opMask: 0x80000001 | 0 } },
    { type: "widget", payload: { action: "set_text", uid: (378 << 16) | 6, text: "Café" } },
    { type: "message_game", payload: { chatType: 0, from: "", text: "A café table." } },
    { type: "widget", payload: { action: "run_script", scriptId: 1207, args: [-7, "é", 123, "end"] } },
]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(tick)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_native_moves_and_dialogue_updates_reach_widget_lifecycle(self):
        from net.browser_widget_actions import BrowserWidgetActions
        actions = BrowserWidgetActions()
        actions.record("if_open_top", interface_output.open_top(161)[1])
        actions.record("if_open_sub", interface_codecs.open_sub(162, 161, 96, 1))
        packets = [
            interface_output.open_top(164),
            interface_output.move_sub(161, 96, 164, 93),
            interface_output.set_npc_head(231, 2, 1401),
            interface_output.set_player_head(217, 4),
            interface_output.set_anim(217, 4, 567),
            interface_output.set_object(193, 2, 1337, 0x12345678),
        ]
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *((packet[0], body) for packet, body in packets),
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native, widget_actions=actions)
        self.assertEqual(actions.overlays, {(164 << 16) | 93: 162})
        script = """
import assert from "node:assert/strict";
import { decodeServerPacket } from "./web/network/packet/ServerBinaryDecoder.js";
const packets = JSON.parse(process.argv[1]).serverPackets;
const data = packets.map(p => decodeServerPacket(p.type, Buffer.from(p.bytes, "base64"), p).payload);
assert.deepEqual(data, [
    {action: "set_root", groupId: 164, transfers: new Map([[(161 << 16) | 96, (164 << 16) | 93]])},
    {action: "set_npc_head", uid: (231 << 16) | 2, npcId: 1401},
    {action: "set_player_head", uid: (217 << 16) | 4},
    {action: "set_animation", uid: (217 << 16) | 4, animationId: 567},
    {action: "set_item", uid: (193 << 16) | 2, itemId: 1337, quantity: 0x12345678},
]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, socket.send.await_args.args[0]],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_only_adjacent_fade_scripts_are_attached_to_the_browser_mount(self):
        fade = (ServerProt.IF_OPENSUB[0], interface_codecs.open_sub(174, 161, 1, 1))
        out = (ServerProt.RUNCLIENTSCRIPT[0], run_client_script(948, 0, 255, 0, 0, 15)[1])
        reveal = (ServerProt.RUNCLIENTSCRIPT[0], run_client_script(948, 0, 0, 0, 255, 15)[1])
        tab = (ServerProt.RUNCLIENTSCRIPT[0], run_client_script(915, 0)[1])
        tick = (ServerProt.SERVER_TICK_END[0], b"")
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            fade, out, tab, fade, reveal, fade, tab, out, fade, tick, reveal, tick, (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        ticks = [json.loads(call.args[0])["serverPackets"] for call in socket.send.await_args_list]
        script = """
import assert from "node:assert/strict";
import { OsrsClient } from "./web/game/OsrsClient.js";
const events = [];
const client = Object.assign(Object.create(OsrsClient.prototype), {
    worldViewManager: {getWorldView() {}}, enqueueWidgetWork: work => Promise.resolve(work()),
    handleWidgetPayload: payload => events.push(payload),
});
for (const tick of JSON.parse(process.argv[1])) {
    for (const packet of tick) await client.applyServerPacket(packet, 0, 1);
}
const open = {action: "open_sub", groupId: 174, targetUid: (161 << 16) | 1, mode: 1};
const out = {scriptId: 948, args: [0, 255, 0, 0, 15]};
const reveal = {scriptId: 948, args: [0, 0, 0, 255, 15]};
const tab = {action: "run_script", scriptId: 915, args: [0]};
assert.deepEqual(events, [{...open, postScripts: [out]}, tab, {...open, postScripts: [reveal]},
    open, tab, {action: "run_script", ...out}, open, {action: "run_script", ...reveal}]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(ticks)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_bolt_graphic_and_sound_packets_keep_slots_and_client_cycle_delays(self):
        observer = SimpleNamespace(cur_x=3222, cur_z=3218, cur_level=0, player_index=1)
        with patch("api.player_output.output._observers_of", return_value=(observer,)), \
             patch("api.player_output.output._send") as write:
            _send_npc_spotanim(observer, 511, 754, height=128, delay=2, slot=5)
            _send_npc_spotanim(observer, 511, 758, slot=0)
            _send_player_spotanim(observer, 1104, height=96, delay=2, slot=1)
            _synth_sound(observer, 2911, loops=1, delay=2)
        packets = [(call.args[1][0], call.args[2]) for call in write.call_args_list]
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *packets, (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        data = json.loads(socket.send.await_args.args[0])
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
const client = new OsrsClient();
const actor = {id:511,spawn:{}};
client.npcEcs.actors.set(actor.id, actor);
const sounds = [];
client.soundEffectSystem = {playSoundEffect: (...args) => sounds.push(args)};
for (const packet of JSON.parse(process.argv[1]).serverPackets) client.applyServerPacket(packet, 2000, 1);
const manager = client.clientState.gfxManager;
const active = manager.npcs.get(511).slots;
assert.deepEqual(active.get(5), { spotId:754,height:128,startCycle:102 });
assert.deepEqual(active.get(0), { spotId:758,height:0,startCycle:100 });
assert.deepEqual(manager.players.get(1).slots.get(1), {spotId:1104,height:96,startCycle:102});
assert.deepEqual(sounds, [[2911,{soundId:2911,loops:1,delay:2},2000]]);
const cache = { prepare: (id,age) => age >= 4 ? null : age < 0 ? undefined : id };
const frame = now => [...manager.update(now, client.npcEcs.actors, cache)].map(draw => draw.model);
assert.deepEqual(frame(2000), [758]);
assert.deepEqual(frame(2040), [754,758]);
assert.deepEqual(frame(2080), [754]);
client.despawnNpcBinary(511);
client.npcEcs.actors.set(511, {id:511,spawn:{}});
assert.deepEqual(frame(2090), []);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(data)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_projectile_reaches_client_with_rev243_actor_and_flight_fields(self):
        observer = SimpleNamespace(cur_level=2)
        projectile = ProjAnim.from_type(
            PROJ_BOLT._replace(start_height=176, progress=72), spotanim=1995,
            end_time=75, source_index=-142, target_index=512, start_coord=(2, 3222, 3218),
            end_coord=(1, 3226, 3220),
        )
        with patch("api.player_output.output._observers_of", return_value=(observer,)), \
             patch("api.player_output.output._send") as write:
            _broadcast_proj_anim(observer, projectile)
        payload = write.call_args.args[2]
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            (ServerProt.PROJANIM_SPECIFIC_V5[0], payload),
            (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        data = json.loads(socket.send.await_args.args[0])
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
const client = new OsrsClient();
let redraws = 0;
client.renderer = {requestProjectileDraw: () => redraws++};
client.applyServerPacket(JSON.parse(process.argv[1]).serverPackets[0], 2000, 1);
const manager = client.clientState.projectileManager;
const [projectile] = manager.projectiles;
assert.equal(redraws, 1);
assert.deepEqual(projectile.launch, {
    projectileId:1995,
    source:{tileX:3222,tileY:3218,plane:2,actor:{kind:'player',serverId:141}},
    target:{tileX:3226,tileY:3220,plane:1,actor:{kind:'npc',serverId:511}},
    sourceHeight:176,endHeight:146,slope:5,startPos:72,startCycleOffset:41,endCycleOffset:75,
});
const resolve = e => ({x:(e.tileX + .5)*128,y:(e.tileY + .5)*128,ground:0});
assert.equal([...manager.update(140 * 20, resolve)][0].active, false);
const [start] = manager.update(141 * 20, resolve);
assert.equal(start.active, true);
assert.ok(Math.abs(projectile.currentX - ((3222.5 * 128) + 72 * 4 / Math.hypot(4, 2))) < 1e-6);
assert.equal(projectile.currentZ, -176);
assert.deepEqual([...manager.update(176 * 20, resolve)], []);
assert.ok(Math.abs(projectile.currentX - 3226.5 * 128) < .01);
assert.ok(Math.abs(projectile.currentZ + 146) < .01);
const moving = (endpoint, tick) => {
    const position = resolve(endpoint);
    if (endpoint.actor?.kind === 'player') position.y += tick <= 141 ? 16 : 300;
    if (endpoint.actor?.kind === 'npc' && tick > 145) position.y += 128;
    return position;
};
manager.launch(projectile.launch, 2000, moving);
const [movingStart] = manager.update(141 * 20, moving);
const shot = movingStart.projectile;
const launchY = shot.getSource().y;
// The first fractional frame detaches the shot before the next integer boundary.
[...manager.update(141.5 * 20, moving)];
[...manager.update(142 * 20, moving)];
assert.equal(shot.getSource().y, launchY, 'the shot detaches from the shooter');
assert.deepEqual([...manager.update(176 * 20, moving)], []);
assert.ok(Math.abs(shot.currentY - (3220.5 * 128 + 128)) < .01, 'the shot follows its target');
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(data)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_compact_run_corner_preserves_native_packet_and_browser_traversal(self):
        collision = CollisionFlagMap()
        collision.set(3223, 3217, 0, 0x20100)
        collision.set(3224, 3218, 0, 0)
        state = PlayerInfoState(1)
        session = PlayerSession(
            "Runner", 1, None, None, None, Mock(), packet_writer=Mock(),
            player_info_state=state, running=True, ctrl_run=None,
            target_x=3224, target_z=3217, _route=deque([(3224, 3218), (3224, 3217)]),
            cur_x=3223, cur_z=3218, cur_level=0,
        )
        process_movement(session, SimpleNamespace(collision=collision))
        self.assertEqual(session.run_energy_units, 9941)
        self.assertEqual((session.cur_x, session.cur_z), (3224, 3217))
        native = PlayerInfoState(1)
        native.set_walk(1, -1)
        native.prepare_tick()
        state.prepare_tick()
        self.assertEqual(state.encode_tick(), native.encode_tick())
        state.clear_pending()
        local = browser_player_position(session, 0)
        observed = browser_player_position(session, 0, observer=session)
        for snapshot in (local, observed):
            self.assertEqual(snapshot["traversal"], 2)
            self.assertEqual((snapshot["x"], snapshot["z"]), (3224, 3217))
            self.assertNotIn("runCorner", snapshot)
        # TSPS PlayerSession -> PlayerMovementSync: the compact RUN's endpoint
        # and traversal are sufficient for the client to reconstruct its turn.
        script = """
import assert from 'node:assert/strict';
import {receiveUpdate} from './web/game/movement/PlayerMovementSync.js';
import {getCollisionFlagAt} from './web/render/render/collision.js';
const map = {getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200,
    getLocalTileSpan: () => 64,
    getCollisionFlag: (_, x, z) => x === 23 && z === 17 ? 0x20100 : 0};
const meshes = new Map([['50,50', map]]);
const flags = (level, x, z) => getCollisionFlagAt(meshes, level, x, z);
for (const snapshot of JSON.parse(process.argv[1])) {
    const start = receiveUpdate(undefined, {x: 3223, z: 3218, level: 0, orientation: 1536}, 0);
    const player = receiveUpdate(start, snapshot, 600, undefined, flags);
    assert.deepEqual(player.path.queue.map(p => [(p.x - 64) / 128, (p.z - 64) / 128, p.traversal]),
        [[3224, 3218, 2], [3224, 3217, 2]]);
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps([local, observed])],
                       cwd=Path(__file__).resolve().parents[1], check=True)
        state.prepare_tick()
        self.assertNotIn("traversal", browser_player_position(session, 0))
        session.target_x, session.target_z = 3225, 3217
        session._route = deque([(3225, 3217)])
        process_movement(session, SimpleNamespace(collision=collision))
        self.assertEqual(session.run_energy_units, 9941)
        self.assertEqual(state.pending_temp_move_speed, 1)
        state.prepare_tick()
        self.assertEqual(browser_player_position(session, 0)["traversal"], 1)
        state.clear_pending()
        state.set_teleport(0, 0)
        state.prepare_tick()
        self.assertEqual(browser_player_position(session, 0)["gait"], "teleport")

    async def test_bootstrap_omits_npcs_but_regular_empty_snapshot_is_published(self):
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.LOGOUT[0], b""),
        ]))
        session = SimpleNamespace(
            cur_x=3222, cur_z=3218, cur_level=0, player_index=1, invs={},
            player_info_state=SimpleNamespace(_high_res_set={1}),
            npc_info_state=SimpleNamespace(high_res=[]),
        )
        game = SimpleNamespace(ground_objs=SimpleNamespace(_by_uid={}))

        await relay_ticks(socket, native, session, game)

        bootstrap, regular = (json.loads(call.args[0]) for call in socket.send.await_args_list)
        self.assertNotIn("npcs", bootstrap)
        self.assertEqual(regular["npcs"], [])

    async def test_root_npc_packets_use_their_own_world_origin_and_rebuild(self):
        root = ServerProt.SET_ACTIVE_WORLD_V2[0]
        origin = ServerProt.SET_NPC_UPDATE_ORIGIN[0]
        info = ServerProt.NPC_INFO_SMALL_V6[0]
        end = ServerProt.SERVER_TICK_END[0]
        instance = encode_rebuild_region_v2(
            4000, 4104, lambda x, z, plane: (400, 800, 2, 3) if plane == 1 else None)
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(
            npc_build_base=npc_build_base(encode_rebuild_normal_v3(3222, 3218)),
            receive=AsyncMock(side_effect=[
                (root, bytes([0, 0, 2])), (origin, bytes([54, 50])), (info, bytes([0])),
                (root, bytes([0, 5, 1])), (origin, bytes([0, 0])),
                (ServerProt.REBUILD_NORMAL_V3[0], encode_rebuild_normal_v3(0, 0)),
                (info, bytes([0])), (end, b""),
                (root, bytes([0, 0, 3])), (ServerProt.REBUILD_REGION_V2[0], instance),
                (origin, bytes([49, 51])), (info, bytes([0])),
                (ServerProt.REBUILD_NORMAL_V3[0], encode_rebuild_normal_v3(3222, 3218)), (end, b""),
                (ServerProt.LOGOUT[0], b""),
            ]))
        await relay_ticks(socket, native)
        self.assertEqual([json.loads(call.args[0])["buildBase"] for call in socket.send.await_args_list],
                         [[3168, 3168], [3168, 3168]])
        first, second = [json.loads(call.args[0])["serverPackets"] for call in socket.send.await_args_list]
        self.assertEqual(first, [dict(bytes="AA==", large=False, level=2, localTileX=3222, localTileY=3218),
                                 dict(bytes="AA==", large=False, level=1, localTileX=0, localTileY=0, worldViewId=5)])
        self.assertEqual(second[1], dict(bytes="AA==", large=False, level=3, localTileX=4001, localTileY=4107))
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
import { decodeServerPacket } from './web/network/packet/ServerBinaryDecoder.js';
const client = new OsrsClient();
const packets = JSON.parse(process.argv[1]);
const {payload} = decodeServerPacket(packets[0].type, Buffer.from(packets[0].bytes, 'base64'));
assert.deepEqual([payload.regionX, payload.regionY, payload.forceReload], [500, 513, true]);
assert.deepEqual(payload.mapRegions, [50 * 256 + 100]);
assert.equal("xteaKeys" in payload, false);
const region = Buffer.from(packets[0].bytes, 'base64');
assert.equal(region.length, 7 + Math.ceil((676 + 169 * 26) / 8));
assert.throws(() => decodeServerPacket("rebuild_region", Buffer.concat([region, Buffer.alloc(16)])), RangeError);
const badCount = Buffer.from(region);
badCount.writeUInt16BE(2, 5);
assert.throws(() => decodeServerPacket("rebuild_region", badCount), RangeError);
let received = false;
client.applyNpcInfo = () => {
    received = true;
    assert.equal(client.clientState.inInstance, true);
    const chunks = client.clientState.instanceTemplateChunks;
    assert.equal(chunks[0][0][0], -1);
    assert.equal(chunks[1][12][12], (2 << 24) | (400 << 14) | (800 << 3) | 6);
};
for (const packet of packets) client.applyServerPacket(packet, 600, 1);
assert.equal(received, true);
assert.equal(client.clientState.inInstance, false);
assert.equal(client.clientState.instanceTemplateChunks, null);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(second)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_exact_move_reaches_local_and_remote_players_after_pending_cleanup(self):
        def player(index, x):
            state = PlayerInfoState(index)
            state._cur_x, state._cur_z, state._cur_level = x, 3200, 1
            state.set_exact_move(-2, 0, 0, 0, 5, 35, 1536)
            with patch("net.player_info.monotonic", return_value=10):
                state.prepare_tick()
            state.clear_pending()
            return SimpleNamespace(player_index=index, player_info_state=state,
                                   username=f"player{index}", logged_in=True, fully_ready=True,
                                   cur_x=x, cur_z=3200, cur_level=1, invs={},
                                   npc_info_state=SimpleNamespace(high_res=[]))

        local, remote = player(1, 3202), player(2, 3203)
        local.player_info_state._high_res_set = {1, 2}
        game = SimpleNamespace(_players={2: remote}, ground_objs=SimpleNamespace(_by_uid={}))
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.LOGOUT[0], b""),
        ]))
        with patch("net.browser_server.monotonic", side_effect=[10.25, 11]):
            await relay_ticks(socket, native, local, game)
        first, later = (json.loads(call.args[0]) for call in socket.send.await_args_list)
        for position in (first["position"], first["players"][0]):
            self.assertEqual(position["forcedMovement"]["startDeltaX"], -2)
            self.assertEqual(position["forcedMovement"]["startCycle"], -7.5)
            self.assertEqual(position["forcedMovement"]["endCycle"], 22.5)
        self.assertNotIn("forcedMovement", later["position"])
        self.assertNotIn("forcedMovement", later["players"][0])

    def test_face_npc_then_face_object_survives_native_tick_cleanup(self):
        state = PlayerInfoState(1)
        state._cur_x, state._cur_z = 3200, 3200
        session = SimpleNamespace(player_info_state=state, cur_x=3200, cur_z=3200, cur_level=0)
        state.set_face_entity(42)
        state.prepare_tick()
        state.clear_pending()
        self.assertEqual(browser_player_position(session, 0)["interactionIndex"], 42)
        # A simultaneous reset and square publishes the angle immediately.
        state.pending_face_entity = -1
        state.set_face_square(3201, 3200, 2, 1)
        state.prepare_tick()
        state.clear_pending()
        self.assertNotIn("interactionIndex", browser_player_position(session, 0))
        self.assertEqual(browser_player_position(session, 0)["faceDir"], 1536)
        state.prepare_tick()
        state.clear_pending()
        snap = browser_player_position(session, 0)
        self.assertEqual(snap["faceDir"], 1536)
        self.assertEqual(snap["orientation"], 1536)
        self.assertEqual(browser_player_position(session, 1)["faceDirStamp"], snap["faceDirStamp"])

    def test_browser_same_slot_player_lock_replaces_npc_for_self_and_observers(self):
        state = PlayerInfoState(1)
        session = SimpleNamespace(player_info_state=state, cur_x=3222, cur_z=3218, cur_level=0)
        observer = SimpleNamespace(player_index=2)
        for lock, index in ((state.set_face_entity, 42), (state.set_face_player, 0x10000 + 42)):
            lock(42)
            state.prepare_tick()
            state.clear_pending()
            for viewer in (None, observer):
                snap = browser_player_position(session, 0, observer=viewer)
                self.assertEqual(snap["interactionIndex"], index)
        state.clear_face_player()
        state.prepare_tick()
        state.clear_pending()
        self.assertNotIn("interactionIndex", browser_player_position(session, 0))

    def test_equipment_snapshot_respects_native_slot_visibility_and_unequip(self):
        state = PlayerInfoState(1)
        session = SimpleNamespace(player_info_state=state, cur_x=3222, cur_z=3218, cur_level=0)
        self.assertNotIn("equipment", browser_player_position(session, 0))
        state.worn_objs[0] = 1163
        state.worn_objs[3] = 4151
        state.worn_objs[5] = 8844
        state.hidden_wearpos.add(5)
        equipped = browser_player_position(session, 0)
        self.assertEqual(equipped["equipment"], "1163,-1,-1,4151,-1,-1,-1,-1,-1,-1,-1,-1")
        self.assertEqual(equipped["anim"][2], 1660)
        state.worn_objs = [None] * 12
        unequipped = browser_player_position(session, 0)
        self.assertNotIn("equipment", unequipped)
        self.assertEqual(unequipped["anim"][2], 819)

    def test_transformed_player_uses_observer_model_and_server_action(self):
        from api.cheat.commands import cmd_pnpc

        info = PlayerInfoState(1)
        info.worn_objs[3] = 4151
        original = info._build_appearance()
        parent = NpcTypeData(10, ready_anim=100, walk_anim=101, multi_varbit=7,
                             multi_npc=[11, 12], multi_npc_default=None)
        game = SimpleNamespace(npc_world=SimpleNamespace(npc_types={
            10: parent, 11: NpcTypeData(11), 12: NpcTypeData(12),
        }))
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0,
                                  varps=SimpleNamespace(get_varbit=lambda _: 0))
        cmd_pnpc(session, game, ["10"])
        self.assertEqual(info.pending_seq, (-1, 0))
        self.assertEqual(info._build_appearance()[3:12], bytes.fromhex("ffff000a0000000000"))
        info.set_sequence(422)
        info.prepare_tick()
        for index, model in ((0, 11), (1, 12), (2, -1)):
            observer = SimpleNamespace(varps=SimpleNamespace(get_varbit=lambda _: index))
            position = browser_player_position(session, 0, game, observer)
            self.assertEqual(position["npcTransformationId"], model)
            self.assertEqual(position["anim"], [100, -1, 101, -1, -1, -1, -1])
            self.assertEqual(position["action"]["seqId"], 422)
            self.assertNotIn("equipment", position)
        cmd_pnpc(session, game, ["-1"])
        self.assertEqual(info._build_appearance(), original)

    async def test_same_type_replacement_clears_effects_but_teleport_keeps_them(self):
        from api.npc.npc_info import NpcInfoState, encode_npc_info_for
        from engine.game.npc_world import NpcWorld

        world = NpcWorld(npc_types={2790: NpcTypeData(2790)})
        game = SimpleNamespace(npc_world=world, ground_objs=SimpleNamespace(_by_uid={}))
        state = NpcInfoState()
        state.browser_replacements = {}
        player = SimpleNamespace(cur_x=3200, cur_z=3200, cur_level=0, player_index=1,
                                 player_info_state=PlayerInfoState(1), npc_info_state=state, invs={}, varps=None)
        player.player_info_state.browser_chat_updates = {}
        old = world.spawn(2790, 3200, 3200, 0)
        old.say_text = "Old"
        packets = []

        def stage():
            pending = []
            snapshot = world.prepare_updates([(3200, 3200, 0, state.render_distance)])
            payload, prot = encode_npc_info_for(player, snapshot, pending=pending)
            return pending, (prot[0], payload)

        def send():
            pending, packet = stage()
            for commit in pending:
                commit()
            player.player_info_state.tick_count += 1
            packets.extend([(ServerProt.PLAYER_INFO_V2[0], b""), packet, (ServerProt.SERVER_TICK_END[0], b"")])
            world.post_tick()

        send()
        world.telejump(old, 3201, 3200)
        send()
        world.delete(old)
        world._next_index = old.index
        world.spawn(2790, 3201, 3200, 0)
        stage()
        self.assertEqual(state.browser_replacements, {})
        send()
        packets.append((ServerProt.LOGOUT[0], b""))
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(npc_build_base=(3200, 3200), receive=AsyncMock(side_effect=packets))
        await relay_ticks(socket, native, player, game)
        frames = [next(p for p in json.loads(call.args[0])["serverPackets"] if "large" in p)
                  for call in socket.send.await_args_list]
        self.assertEqual(state.browser_replacements, {})
        script = """
import assert from 'node:assert/strict';
import {OsrsClient} from './web/game/OsrsClient.js';
const client = new OsrsClient();
const [first, teleport, replacement] = JSON.parse(process.argv[1]);
client.applyServerPacket(first, 0, 1);
const actor = () => client.npcEcs.actors.get(1);
const initial = actor().spawn;
client.applyServerPacket(teleport, 20, 2);
assert.equal(actor().spawn, initial);
assert.equal(actor().overheadText.text, 'Old');
client.applyServerPacket(replacement, 40, 3);
assert.notEqual(actor().spawn, initial);
assert.equal(actor().overheadText, undefined);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(frames)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    async def test_npc_morph_changes_with_observer_state(self):
        socket = SimpleNamespace(send=AsyncMock())
        session = SimpleNamespace(
            cur_x=3222, cur_z=3218, cur_level=0, player_index=1, invs={},
            player_info_state=SimpleNamespace(_high_res_set={1}),
            npc_info_state=SimpleNamespace(high_res=[42]),
            varps=SimpleNamespace(get_varbit=lambda _: next(values)),
        )
        parent = NpcTypeData(1, size=2, footprint_size=75, ready_anim=10, multi_varbit=5, multi_varp=12,
                             multi_npc=[2, None], multi_npc_default=3)
        form = decode_npc(2, bytes([99, 0]))
        form.models = [8]
        form.footprint_size = 42
        fallback = decode_npc(3, bytes([111, 0]))
        fallback.models = [9, -1]
        fallback.ready_anim = 11

        def world_npc(_):
            return SimpleNamespace(type_id=1, cur_x=3223, cur_z=3218, level=0, render_sequence=(1, 600, 2),
                                   last_direction=0, no_face_target=True)

        game = SimpleNamespace(
            npc_world=SimpleNamespace(npc_types={1: parent, 2: form, 3: fallback}, get=world_npc),
            ground_objs=SimpleNamespace(_by_uid={}),
        )
        for has_archive in (False, True):
            values = iter([0, 1, 2])
            socket.send.reset_mock()
            native = SimpleNamespace(receive=AsyncMock(side_effect=[
                *[(ServerProt.SERVER_TICK_END[0], b"")] * 4,
                (ServerProt.LOGOUT[0], b""),
            ]))
            await relay_ticks(socket, native, session, game, has_npc_archive=has_archive)
            _, selected, hidden, default = (json.loads(call.args[0]) for call in socket.send.await_args_list)
            self.assertNotIn("assetType", selected["npcs"][0])
            for payload in (selected, hidden, default):
                self.assertNotIn("npcMovementSets", payload)
                self.assertNotIn("npcSequences", payload)
            if has_archive:
                self.assertNotIn("hasModel", default["npcs"][0])
            else:
                self.assertIs(default["npcs"][0]["hasModel"], False)

        self.assertEqual(selected["npcs"][0]["action"]["seqId"], 600)
        self.assertEqual(selected["npcs"][0]["action"]["delay"], 2)
        self.assertEqual(selected["npcs"][0]["id"], 42)
        self.assertEqual(selected["npcs"][0]["drawPriority"], 0)
        self.assertEqual(selected["npcs"][0]["footprintSize"], 75)
        self.assertEqual(default["npcs"][0]["drawPriority"], 2)
        self.assertEqual(selected["npcs"][0]["type"], 2)
        self.assertEqual(hidden["npcs"], [])
        self.assertEqual(hidden["npcBaseTypes"]["1"], {"size": 2, "turnSpeed": parent.turn_speed})
        self.assertEqual(default["npcs"][0]["type"], 3)
        self.assertNotIn("assetType", default["npcs"][0])

    async def test_two_observer_morph_preserves_in_flight_npc_path(self):
        types = {
            1: NpcTypeData(1, size=2, footprint_size=75, multi_varbit=5, multi_npc=[2, 3]),
            2: NpcTypeData(2, size=1, footprint_size=42, models=[8]),
            3: NpcTypeData(3, size=5, footprint_size=200, models=[9]),
        }
        npc = SimpleNamespace(type_id=1)
        game = SimpleNamespace(npc_world=SimpleNamespace(npc_types=types, get=lambda _: npc),
                               ground_objs=SimpleNamespace(_by_uid={}))
        streams = []
        for index, choices in enumerate(([0, 0, 1], [1, 1, 1]), 1):
            values = iter(choices)
            session = SimpleNamespace(cur_x=3200, cur_z=3200, cur_level=0, player_index=index,
                                      invs={}, player_info_state=SimpleNamespace(_high_res_set={index}),
                                      npc_info_state=SimpleNamespace(high_res=[42]),
                                      varps=SimpleNamespace(get_varbit=lambda _: next(values)))
            socket = SimpleNamespace(send=AsyncMock())
            native = SimpleNamespace(receive=AsyncMock(side_effect=[
                *[(ServerProt.SERVER_TICK_END[0], b"")] * 4, (ServerProt.LOGOUT[0], b""),
            ]))
            await relay_ticks(socket, native, session, game)
            streams.append([json.loads(call.args[0])["npcs"] for call in socket.send.await_args_list[1:]])
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
import {updateNpcClient} from './web/game/ecs/NpcEcs.js';
import {npcFootprint} from './web/game/scene/ActorFootprint.js';
const streams = JSON.parse(process.argv[1]);
for (const [i, stream] of streams.entries()) {
    const client = new OsrsClient();
    const ecs = client.npcEcs;
    let actor, path;
    for (const [tick, metadata] of stream.entries()) {
        const now = tick * 20;
        client.npcTypes.set(1, metadata[0]);
        client.applyNpcInfoFrame({ removals:[], updateBlocks:new Map(),
            spawns:tick ? [] : [{npcId:42,typeId:1,tileX:3200,tileY:3200,level:0,rot:1536}],
            movements:tick === 1 ? [{npcId:42,directions:[4,4],traversals:[1,1]}] : [] },now,tick);
        const [next] = ecs.visibleNpcs(metadata,now);
        actor = next;
        assert.equal(actor.type,i === 0 && tick < 2 ? 2 : 3);
        assert.equal(actor.size,2);
        assert.equal(npcFootprint(actor),75);
        if (!tick) path = actor.path;
        assert.equal(actor.path,path);
        updateNpcClient(actor,{},new Map(),new Map(),now);
        assert.equal(path.x,3200*128+128+4*tick);
        if (tick) assert.deepEqual(path.queue.map(step => step.x),[3201*128+128,3202*128+128]);
    }
    assert.equal(npcFootprint({...actor, footprintSize:undefined}),102);
    assert.equal(npcFootprint({...actor, glide:{}}),0);
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(streams)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    async def test_boat_packets_isolate_deck_locs_and_reused_npc_slots(self):
        from net.npc_codecs import encode_npc_info_we_add
        from content.skills.sailing.sailing_defs import RAFT_TYPE
        from net.zone_codecs import full_header, build_loc_add_change, map_anim
        from net import effect_codecs
        from net.rebuild_r243 import encode_rebuild_worldentity_v2
        from net.worldentity_codecs import encode_worldentity_info

        raft = RAFT_TYPE
        slot = raft.hp_npc_index
        types = {42: NpcTypeData(42, models=[8]),
                 raft.hp_npc_id: NpcTypeData(raft.hp_npc_id, models=[9])}
        session = SimpleNamespace(cur_x=3200, cur_z=3200, cur_level=0, player_index=1,
                                  invs={}, player_info_state=SimpleNamespace(_high_res_set={1}),
                                  npc_info_state=SimpleNamespace(high_res=[slot]), varps=None)
        game = SimpleNamespace(npc_world=SimpleNamespace(npc_types=types,
                               get=lambda _: SimpleNamespace(type_id=42)),
                               ground_objs=SimpleNamespace(_by_uid={}))
        end = (ServerProt.SERVER_TICK_END[0], b"")
        info = ServerProt.NPC_INFO_LARGE_V6[0]
        membership = ServerProt.WORLDENTITY_INFO_V7[0]
        def boat(view):
            return dict(index=view, type_id=raft.we_type_id, size_x=1, size_z=1,
                        priority=1, fine_x=40000, fine_z=30000, level=0, angle=128)

        deck = encode_rebuild_worldentity_v2(
            *raft.subscene_base, *raft.subscene_size,
            zone_lookup=lambda x, z, plane: (*raft.template_zone, plane, 0))
        base_x, base_z = raft.subscene_base
        deck_packet, deck_zone = full_header(base_x, base_z, base_x, base_z, 1)
        events = [end, (ServerProt.SET_ACTIVE_WORLD_V2[0], bytes([0, 0, 2])),
                  (info, encode_npc_info_we_add(slot, 42, 0, 0)),
                  (93, bytes.fromhex("fe 06 00 00 00")),
                  (membership, encode_worldentity_info([], [boat(5), boat(6)], 400, 400))]
        for view in [5, 6]:
            loc_prot, loc_payload = build_loc_add_change(59550 + view, base_x + 3, base_z + 4, 10, 1)
            spot_prot, spot_payload = map_anim(base_x + 3, base_z + 4, 3529, 13, 258)
            actor_prot, actor_payload = effect_codecs.npc_spot(slot, 111, 32, 12, 0)
            events.extend([(ServerProt.SET_ACTIVE_WORLD_V2[0], bytes([0,view,1])),
                           (ServerProt.SET_NPC_UPDATE_ORIGIN[0], bytes(2)),
                           (ServerProt.REBUILD_WORLDENTITY_V2[0], deck),
                           (info, encode_npc_info_we_add(slot, raft.hp_npc_id, *raft.hp_npc_pos[:2])),
                           (deck_packet[0], deck_zone),
                           (loc_prot[0], loc_payload), (spot_prot[0], spot_payload),
                           (actor_prot[0], actor_payload)])
        root_spot, root_payload = effect_codecs.map_anim(3528, 54, 42, 15, 513)
        events.extend([(ServerProt.SET_ACTIVE_WORLD_V2[0], bytes(3)),
                       (root_spot[0], root_payload), end,
                       (membership, encode_worldentity_info([{"op":0},{"op":2,"dx":200}],[],0,0)), end,
                       (membership, encode_worldentity_info([],[],0,0)), end,
                       (ServerProt.LOGOUT[0], b"")])
        native = SimpleNamespace(npc_build_base=(3200,3200), receive=AsyncMock(side_effect=events))
        socket = SimpleNamespace(send=AsyncMock())
        await relay_ticks(socket, native, session, game)
        ticks = [json.loads(call.args[0]) for call in socket.send.await_args_list[1:]]
        script = """
import assert from 'node:assert/strict';
import { OsrsClient } from './web/game/OsrsClient.js';
import { applyWorldEntityLoc, clearWorldEntityLocs } from './web/render/render/worldEntity.js';
const client = new OsrsClient();
const worldRenderer = {osrsClient: client, worldEntityLocs: new Map()};
worldRenderer.applyWorldEntityLoc = (...args) => applyWorldEntityLoc(worldRenderer, ...args);
worldRenderer.clearWorldEntityLocs = id => clearWorldEntityLocs(worldRenderer, id);
client.worldRenderer = worldRenderer;
const ecs = client.npcEcs, decoders = client.npcDecoders;
let root, secondBoat;
for (const [i,tick] of JSON.parse(process.argv[1]).entries()) {
    for (const packet of tick.serverPackets) client.applyServerPacket(packet,i*600,i);
    const views = client.worldViewManager;
    assert.deepEqual([...worldRenderer.worldEntityLocs.keys()], [[5,6],[6],[]][i]);
    assert.equal(client.locZone, undefined);
    if (i === 0) {
        assert.deepEqual(tick.serverPackets.slice(0,9).map(p=>p.type),
            ["rebuild_worldentity","rebuild_worldentity","world_entity_info",
             "zone_full","loc_add_change_v3","map_anim","zone_full","loc_add_change_v3","map_anim"]);
        assert.deepEqual([...client.clientState.gfxManager.world].map(
            ({worldViewId, tile, spotId, height, startCycle}) => [worldViewId, tile.x, tile.y, tile.level, spotId, height, startCycle]),
            [[5,3843,6460,1,3529,13,258], [6,3843,6460,1,3529,13,258], [undefined,3254,3242,0,3528,15,513]]);
        for (const id of [5,6]) {
            const loc = worldRenderer.worldEntityLocs.get(id).addedLocs.get("3843,6460,1,10");
            assert.equal(loc.locId, 59550 + id);
            assert.equal(loc.rotation, 1);
        }
    }
    assert.equal(client.clientState.cameraTarget, i < 2 ? views.getWorldEntity(6) : undefined);
    assert.deepEqual(client.activeWorldEntityIds, [[5,6],[6],[]][i]);
    if (i === 0) {
        assert.deepEqual(tick.serverPackets.slice(0,2).map(p=>p.type),
            ["rebuild_worldentity","rebuild_worldentity"]);
        assert.deepEqual(views.getWorldEntity(6).position, {x:40000,y:0,z:30000,orientation:128});
        const deck = views.getWorldView(6);
        assert.deepEqual(views.rootBase, tick.serverPackets[2].buildBase);
        assert.equal(views.rootLevel, 2);
        assert.equal(deck.level, 1);
        assert.deepEqual([deck.baseX,deck.baseY,deck.sizeX,deck.sizeY], [3840,6456,8,8]);
        assert.deepEqual(deck.mapRegions, [15460]);
        assert.equal(deck.templateChunks[1][0][0], (1 << 24) | (480 << 14) | (807 << 3));
    } else {
        assert.equal(views.getWorldEntity(5), undefined);
        assert.equal(views.getWorldView(5), undefined);
    }
    if (i === 1) {
        const entity = views.getWorldEntity(6);
        assert.equal(entity.pathSteps[0].position.x, 40200);
        views.interpolateEntities(30, 0);
        views.interpolateEntities(63, 0);
        assert.equal(entity.position.x, 40200);
    }
    if (i === 2) assert.equal(views.getWorldView(6), undefined);
    const actors = ecs.visibleNpcs(tick.npcs,i*600);
    assert.deepEqual(actors.map(a=>a.worldViewId),[[-1,5,6],[-1,6],[-1]][i]);
    assert.deepEqual([...client.clientState.gfxManager.world].map(effect => effect.worldViewId),
        [[5,6,undefined],[6,undefined],[undefined]][i]);
    assert.deepEqual([...client.clientState.gfxManager.npcs.keys()], actors.slice(1).map(actor => actor.id));
    assert.equal(new Set(actors.map(a=>a.id)).size,actors.length);
    assert.equal(ecs.actors.size,actors.length);
    assert.equal(decoders.size,actors.length);
    if (!i) { root=actors[0].spawn; secondBoat=actors[2].spawn; }
    assert.equal(actors[0].spawn,root);
    assert.deepEqual([actors[0].x,actors[0].z,actors[0].level],[3200,3200,2]);
    for (const actor of actors.slice(1)) {
        assert.deepEqual([actor.x,actor.z,actor.level,actor.baseType],[3,3,1,15186]);
        if (actor.worldViewId === 6) assert.equal(actor.spawn,secondBoat);
    }
}
"""
        subprocess.run(["node","--input-type=module","-e",script,json.dumps(ticks)],
                       check=True, cwd=Path(__file__).resolve().parents[1])
