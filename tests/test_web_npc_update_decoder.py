import json
from pathlib import Path
import subprocess
import unittest
from types import SimpleNamespace

from api.npc.npc_info import NpcInfoState
from net.npc_codecs import _write_add
from net.packet_framing import JagBuf
from engine.game.npc_type_decoder import NpcTypeData
from engine.game.npc_updates import NpcUpdateSnapshot
from engine.game.npc_world import Npc, NpcWorld, MOVE_WALK
from net.browser_server import resolve_npc_type
from net.protocol_defs_r243 import ServerProt


class NpcUpdateDecoderTests(unittest.TestCase):
    def test_two_observers_decode_prepared_native_packets_after_cleanup(self):
        npc = Npc(42, 2790, None, 3200, 3200, 0, cur_x=3200, cur_z=3200)
        observers = [NpcInfoState(64), NpcInfoState(64)]
        ticks = []

        def capture(origins):
            snapshot = NpcUpdateSnapshot({42: npc}, {(npc.cur_x >> 3, 400, 0): {42}})
            npc.clear_tick_state()
            packets = []
            for state, x in zip(observers, origins):
                payload, prot = state.encode_tick(x, 3200, 0, snapshot)
                packets.append(dict(hex=payload.hex(), large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                    localTileX=x, localTileY=3200, level=0))
            ticks.append(packets)

        capture((3201, 3250))
        npc.cur_x += 1
        npc.moved, npc.move_dir = MOVE_WALK, 4
        npc.visible_ops, npc.say_text, npc.face_index = 15, "Möö", 2
        npc.anim_id, npc.anim_delay = 5849, 3
        npc.hitsplats, npc.headbar = [(1, 140, 7)], (2, 23)
        capture((3201, 3250))
        npc.anim_id = 5849
        capture((3201, 3300))
        npc.anim_id, npc.face_index = 65535, -1
        capture((3201, 3250))
        npc.type_id = 11704
        npc.hitsplats, npc.headbar = [(11, 100, 0)], (11, 120)
        capture((3201, 3250))
        npc.type_id = 2790
        capture((3201, 3250))
        # Exercise the decoder's removal + re-add rule with native V6 fields.
        # The current world encoder normally reuses a slot across separate ticks.
        reuse = []
        for type_id in (2790, 2791):
            buf = JagBuf()
            buf.init_bit_access()
            buf.p_bits(8, 1)
            buf.p_bits(1, 1)
            buf.p_bits(2, 3)
            _write_add(buf, 42, type_id, 0, 0, 6, True, False, 6)
            buf.finish_bit_access()
            reuse.append(buf.to_bytes().hex())
        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
const decoders = [new NpcUpdateDecoder(), new NpcUpdateDecoder()];
const frames = JSON.parse(process.argv[1]).map(row => row.map((packet, i) =>
    decoders[i].decode(Buffer.from(packet.hex, 'hex'), packet)));
for (const frame of frames[0]) {
    assert.deepEqual(frame.spawns[0], {npcId:42,typeId:2790,tileX:3200,tileY:3200,
        level:0,rot:0,teleport:true,worldViewId:-1});
}
for (const frame of frames[1]) {
    assert.deepEqual(frame.movements, [{npcId:42,directions:[4],traversals:[1]}]);
    assert.deepEqual(frame.updateBlocks.get(42), {visibleOps:15,say:'Möö',faceEntity:65538,
        fallbackAngle:0,seq:{id:5849,delay:3},hitsplats:[{type:1,damage:140,delayCycles:7,maximum:4}],
        healthBars:[{id:2,cycleOffset:0,delayCycles:0,health:23,health2:23}]});
}
assert.deepEqual(frames[2][0].updateBlocks.get(42).seq,{id:5849,delay:0});
assert.deepEqual(frames[2][1].removals,[42]);
assert.equal(frames[3][1].spawns[0].tileX,3201);
for (const frame of frames[3]) {
    assert.deepEqual(frame.updateBlocks.get(42),{seq:{id:-1,delay:0},faceEntity:-1});
}
for (const frame of frames[4]) {
    assert.equal(frame.spawns[0].typeId,11704);
    assert.deepEqual(frame.updateBlocks.get(42), {
        hitsplats:[{type:11,damage:100,delayCycles:0,maximum:4}],
        healthBars:[{id:11,cycleOffset:0,delayCycles:0,health:120,health2:120}]});
}
const [teleport, replacement] = JSON.parse(process.argv[2]).map(hex =>
    decoders[0].decode(Buffer.from(hex, 'hex'), {large:false,localTileX:3200,localTileY:3200,level:0}));
assert.deepEqual(teleport.removals, []);
assert.deepEqual(replacement.removals, [42]);
assert.equal(replacement.spawns[0].typeId, 2791);
"""
        subprocess.run(["node", "--input-type=module",
                        "-e", script, json.dumps(ticks), json.dumps(reuse)], check=True,
                       cwd=Path(__file__).resolve().parents[1])

    def test_combat_overlays_from_native_packet_clear_on_reuse(self):
        npc = Npc(42, 2790, None, 3200, 3200, 0, cur_x=3200, cur_z=3200)
        state = NpcInfoState(64)

        def packet(npcs):
            snapshot = NpcUpdateSnapshot(npcs, {(400, 400, 0): set(npcs)})
            npc.clear_tick_state()
            payload, prot = state.encode_tick(3200, 3200, 0, snapshot)
            self.assertEqual(prot, ServerProt.NPC_INFO_SMALL_V6)
            return payload.hex()

        add = packet({42: npc})
        npc.hitsplats, npc.headbar = [(16, 14, 2), (12, 0, 0)], (0, 18)
        npc.say_text = "Moo"
        hit = packet({42: npc})
        remove = packet({})
        reuse = packet({42: npc})  # Same id and type, new spawn.
        script = """
import assert from 'node:assert/strict';
import {OsrsClient} from './web/game/OsrsClient.js';
import {drawNpcCombatOverlays} from './web/render/render/overlays4.js';
const client = new OsrsClient();
const [add, hit, remove, reuse] = JSON.parse(process.argv[1]);
const receive = (hex, cycle) => client.applyServerPacket({
    bytes:Buffer.from(hex,'hex').toString('base64'),localTileX:3200,localTileY:3200,level:0,large:false
}, cycle*20, 1);
const images = [];
const draw = {sprite:(name, frame) => ({name,frame,width:30,height:5,advance:5,x:0,y:0,ascent:10}),
    image:(sprite,x,y,crop) => images.push([sprite.name,sprite.frame,crop])};
function render(actor, cycle) {
    images.length = 0;
    drawNpcCombatOverlays(draw,actor,cycle,h=>[100,120-h],40);
    return images.map(([name])=>name);
}
receive(add,0); receive(hit,30);
const [old] = client.npcEcs.visibleNpcs([{id:42,type:2790,baseType:2790}],600);
const bars = ['standard_health_30,1','standard_health_30,0'];
assert.deepEqual(render(old,31),[...bars,'hitmark,0','p11_full']);
assert.equal(images[1][2],18/30);
assert.deepEqual(render(old,32),[...bars,'hitmark,1','p11_full','p11_full','hitmark,0','p11_full']);
assert.deepEqual(images.filter(i=>i[0]==='p11_full').map(i=>i[1]),[49,52,48]);
receive(remove,33); receive(reuse,34);
const [fresh] = client.npcEcs.visibleNpcs([{id:42,type:2790,baseType:2790}],680);
assert.notEqual(old.spawn,fresh.spawn);
assert.equal(old.overheadText.text, "Moo");
assert.equal(client.npcEcs.getOverheadText(42, 34), undefined);
client.npcEcs.setOverheadText(42, "Fresh", 40);
assert.equal(client.npcEcs.getOverheadText(42, 139), "Fresh");
assert.equal(client.npcEcs.getOverheadText(42, 140), undefined);
assert.deepEqual(render(fresh,34),[]);
assert.deepEqual(render(old,34),[]);
receive(hit,40);
const actor = client.npcEcs.actors.get(42);
assert.deepEqual(render(actor,92),bars);
assert.deepEqual(render(actor,340),[]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script,
                        json.dumps([add, hit, remove, reuse])], check=True,
                       cwd=Path(__file__).resolve().parents[1])

    def test_native_face_angle_reaches_client_turn_state(self):
        world = NpcWorld(npc_types={14014: NpcTypeData(14014, turn_speed=0)})
        world.spawn(14014, 3200, 3200, 0, stationary=True, face_direction=512)
        npc = world.get(1)
        state = NpcInfoState(64)
        packets = []

        def capture():
            snapshot = NpcUpdateSnapshot(world.npcs, world._zone_index)
            npc.clear_tick_state()
            packet, _ = state.encode_tick(3200, 3200, 0, snapshot)
            packets.append(packet.hex())
            return packet

        npc.say_text = "before"
        self.assertTrue(capture().endswith(b"\x88before\0\xd0\x82\0"))
        self.assertTrue(capture().endswith(bytes.fromhex("08 d0 82 00")))
        npc.set_face_angle(1536, instant=False)
        npc.anim_id = 123
        self.assertTrue(capture().endswith(bytes.fromhex("0a 90 86 00 fb 00 00")))
        npc.set_face_angle(None)
        capture()
        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
import { OsrsClient } from './web/game/OsrsClient.js';
import {updateNpcClient} from './web/game/ecs/NpcEcs.js';
const decoder = new NpcUpdateDecoder(), client = new OsrsClient();
const ecs = client.npcEcs;
client.npcTypes.set(14014, {size:1, turnSpeed:0});
let actor;
for (const [tick, packet] of JSON.parse(process.argv[1]).entries()) {
    const frame = decoder.decode(Buffer.from(packet,'hex'), {localTileX:3200, localTileY:3200, level:0});
    const block = frame.updateBlocks.get(1);
    if (tick < 2) assert.deepEqual(block.faceAngle, {angle:512, instant:true});
    if (tick === 0) assert.equal(block.say, 'before');
    if (tick === 2) {
        assert.deepEqual(block.faceAngle, {angle:1536, instant:false});
        assert.equal(block.seq.id, 123);
    }
    if (tick === 3) assert.equal(block, undefined);
    const now = tick * 20;
    client.applyNpcInfoFrame(frame, now, tick);
    const [next] = ecs.visibleNpcs([{id:1, baseType:14014, level:0, turnSpeed:tick < 2 ? 0 : 32}], now);
    actor = next;
    assert.equal(actor.targetRot, tick < 2 ? 512 : 1536);
    assert.equal(actor.rotation, tick < 3 ? 512 : 480);
    updateNpcClient(actor, {}, new Map(), new Map(), now);
    assert.equal(actor.rotation, [512,512,480,448][tick]);
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_face_tile_from_prepared_packets_turns_two_observers_once(self):
        world = NpcWorld()
        world.spawn(14707, 3202, 3202, 0)
        npc = world.get(1)
        observers = [NpcInfoState(64), NpcInfoState(64)]
        packets = []
        for tile in [(3210, 3202), (3202, 3212), (3202, 3202), None]:
            if tile:
                npc.face_tile(*tile)
                npc.anim_id = 123
            snapshot = NpcUpdateSnapshot(world.npcs, world._zone_index)
            npc.clear_tick_state()
            row = []
            for observer, x in zip(observers, [3202, 3242]):
                payload, prot = observer.encode_tick(x, 3202, 0, snapshot)
                if tile == (3210, 3202):
                    self.assertTrue(payload.endswith(bytes.fromhex("0a 88 8c8a 8c82 11 fb0000")))
                row.append(dict(hex=payload.hex(), large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                localTileX=x, localTileY=3202, level=0))
            packets.append(row)

        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
import { OsrsClient } from './web/game/OsrsClient.js';
import {updateNpcClient} from './web/game/ecs/NpcEcs.js';
const ticks = JSON.parse(process.argv[1]);
for (let i = 0; i < 2; i++) {
    const decoder = new NpcUpdateDecoder(), client = new OsrsClient();
    const ecs = client.npcEcs;
    client.npcTypes.set(14707, {size:5});
    let actor;
    for (const [tick, row] of ticks.entries()) {
        const packet = row[i], now = tick * 20;
        const frame = decoder.decode(Buffer.from(packet.hex,'hex'), packet);
        const block = frame.updateBlocks.get(1);
        if (tick < 3) {
            assert.deepEqual(block.faceTile, [{x:3210,y:3202},{x:3202,y:3212},{x:3202,y:3202}][tick]);
            assert.equal(block.seq.id, 123);
        } else assert.equal(block, undefined);
        client.applyNpcInfoFrame(frame, now, tick);
        const [next] = ecs.visibleNpcs([{id:1,baseType:14707,size:5,level:0,turnSpeed:32}], now);
        actor = next;
        assert.equal(actor.targetRot, [1536,1024,1024,512][tick]);
        assert.equal(actor.rotation, [0,2016,1984,1952][tick]);
        updateNpcClient(actor, {}, new Map(), new Map(), now + 20);
        if (tick === 2) actor.targetRot = 512; // a later facing change survives the empty packet
    }
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_exact_move_readd_and_glide_for_two_observers(self):
        world = NpcWorld()
        world.spawn(14709, 3204, 3196, 0)
        npc = world.get(1)
        states = [NpcInfoState(64), NpcInfoState(64)]
        packets = []
        for tick in range(3):
            if tick == 1:
                world.exact_move(npc, 3200, 3200)
                npc.say_text = "go"
                npc.anim_id = 123
            origins = [3200, 3240]
            snapshot = world.prepare_updates(
                (x, 3200, 0, state.render_distance) for state, x in zip(states, origins)
            )
            world.post_tick()
            row = []
            for state, origin in zip(states, origins):
                payload, prot = state.encode_tick(origin, 3200, 0, snapshot)
                if tick == 1:
                    self.assertTrue(payload.endswith(bytes.fromhex(
                        "86 04 676f00 04 7c 00 80 8000 001e 8003 fb0000")))
                row.append(dict(hex=payload.hex(), large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                localTileX=origin, localTileY=3200, level=0, clientCycle=100+30*tick))
            packets.append(row)
        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
import { OsrsClient } from './web/game/OsrsClient.js';
import {updateNpcClient} from './web/game/ecs/NpcEcs.js';
const ticks = JSON.parse(process.argv[1]);
for (let i = 0; i < 2; i++) {
    const decoder = new NpcUpdateDecoder(), client = new OsrsClient();
    const ecs = client.npcEcs;
    client.npcTypes.set(14709, {size:5});
    let actor;
    for (const [tick,row] of ticks.entries()) {
        const pkt = row[i], now = pkt.clientCycle * 20;
        const frame = decoder.decode(Buffer.from(pkt.hex, 'hex'), pkt);
        const block = frame.updateBlocks.get(1);
        if (tick === 1) {
            assert.deepEqual(frame.removals, []);
            assert.equal(frame.spawns[0].teleport, true);
            assert.deepEqual(block.exactMove, {startDeltaX:4,startDeltaY:-4,endDeltaX:0,endDeltaY:0,
                startCycle:130,endCycle:160,direction:768});
            assert.equal(block.seq.id,123);
            updateNpcClient(actor, {}, new Map(), new Map(), now);
            actor.path.queue.push({x:1,z:2});
        } else assert.equal(block?.exactMove, undefined);
        client.applyNpcInfoFrame(frame, now, tick);
        const [next] = ecs.visibleNpcs([{id:1,baseType:14709,size:5,turnSpeed:32,level:0}],now);
        const previous = actor;
        actor = next;
        if (tick === 1) {
            assert.equal(actor.spawn,previous.spawn);
            assert.equal(actor.path.queue.length,0);
            for (const [cycle,x,z] of [[130,3204,3196],[145,3202,3198],[160,3200,3200]]) {
                updateNpcClient(actor,{},new Map(),new Map(),cycle*20);
                assert.deepEqual([actor.path.x,actor.path.z],[128*x+320,128*z+320]);
                if (cycle > 130) assert.equal(actor.rotation,768);
            }
        }
        if (tick === 2) assert.equal(actor.glide,undefined);
    }
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_combat_lock_late_observer_and_release_follow_native_packets(self):
        from api.combat.combat_commons.types import CombatState
        from api.combat.combat import CombatSystem
        from api.combat.npc_targeting import clear_npc_player_combat

        world = NpcWorld()
        world.spawn(2790, 3200, 3200, 0)
        npc = world.get(1)
        npc.hp = npc.max_hp = 10
        session = SimpleNamespace(player_index=2, username="target", combat=CombatState())
        defs = SimpleNamespace(get=lambda _: SimpleNamespace(attackrate=4))
        combat = SimpleNamespace(npc_combat=defs, server=SimpleNamespace(npc_world=world))
        self.assertTrue(CombatSystem.engage_npc(combat, npc, session))
        observers = [NpcInfoState(64), NpcInfoState(64)]
        packets = []
        for tick in range(4):
            if tick == 2:
                clear_npc_player_combat(npc, session.combat, 2)
            origins = [3201, 3300 if tick == 0 else 3240]
            snapshot = world.prepare_updates(
                (x, 3200, 0, state.render_distance) for state, x in zip(observers, origins)
            )
            world.post_tick()
            row = []
            for observer, x in zip(observers, origins):
                payload, prot = observer.encode_tick(x, 3200, 0, snapshot)
                if tick == 2:
                    self.assertTrue(payload.endswith(bytes.fromhex("08 98")))
                row.append(dict(hex=payload.hex(), large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                localTileX=x, localTileY=3200, level=0))
            packets.append(row)
        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
import { OsrsClient } from './web/game/OsrsClient.js';
import {updateNpcClient} from './web/game/ecs/NpcEcs.js';
const ticks = JSON.parse(process.argv[1]);
for (const observer of [0,1]) {
    const decoder = new NpcUpdateDecoder(), client = new OsrsClient();
    const ecs = client.npcEcs;
    const target = {serverId:2, x:3201, z:3200, level:0};
    const local = observer ? {serverId:3} : target;
    const players = observer ? new Map([[2,target]]) : new Map();
    let actor;
    for (const [tick,row] of ticks.entries()) {
        const packet = row[observer], now = tick * 600;
        const frame = decoder.decode(Buffer.from(packet.hex,'hex'),packet);
        const lock = frame.updateBlocks.get(1)?.faceEntity;
        assert.equal(lock, tick === observer ? 65538 : tick === 2 ? -1 : undefined);
        client.applyNpcInfoFrame(frame,now,tick);
        if (tick < observer) continue;
        const [next] = ecs.visibleNpcs([{id:1,baseType:2790,size:1,turnSpeed:32,level:0}],now);
        actor = next;
        if (tick >= 2) target.x = 3199;
        updateNpcClient(actor,local,players,new Map(),now + 600);
        assert.equal(actor.interactionIndex,tick < 2 ? 65538 : -1);
        assert.equal(actor.targetRot,1536);
        assert.equal(actor.rotation,1536);
    }
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_ordinary_teleport_readd_for_two_observers(self):
        world = NpcWorld()
        world.spawn(2790, 3200, 3200, 0)
        npc = world.get(1)
        observers = [NpcInfoState(64), NpcInfoState(64)]
        packets = []
        for tick in range(7):
            if tick == 0:
                npc.anim_id = 42
            elif tick == 1:
                world.step_npc(npc, 1, 0)
            elif tick == 2:
                world.teleport_in_view(npc, 3209, 3200)  # eight from last server tile
            elif tick == 3:
                world.telejump(npc, 3207, 3200)
            elif tick == 4:
                world.teleport_in_view(npc, 3216, 3200)  # nine tiles
            elif tick == 5:
                world.telejump(npc, 3270, 3200)  # outside the western observer's view
            elif tick == 6:
                world.teleport_in_view(npc, 3201, 3200)
            origins = [3200, 3248]
            snapshot = world.prepare_updates(
                (x, 3200, 0, state.render_distance) for state, x in zip(observers, origins)
            )
            world.post_tick()
            row = []
            for observer, origin in zip(observers, origins):
                payload, prot = observer.encode_tick(origin, 3200, 0, snapshot)
                row.append(dict(hex=payload.hex(), large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                localTileX=origin, localTileY=3200, level=0))
            packets.append(row)
        script = """
import assert from 'node:assert/strict';
import {NpcUpdateDecoder} from './web/game/sync/NpcUpdateDecoder.js';
import { OsrsClient } from './web/game/OsrsClient.js';
const ticks = JSON.parse(process.argv[1]);
for (const observer of [0,1]) {
    const decoder = new NpcUpdateDecoder(), client = new OsrsClient();
    const ecs = client.npcEcs;
    client.npcTypes.set(2790, {size:2});
    ecs.seqTypeLoader = {load: id => id === 42 ? {priority:0, frameIds:[1], frameLengths:[50]} : undefined};
    let actor, identity, sequence;
    const center = tile => tile * 128 + 2 * 64;
    for (const [tick,row] of ticks.entries()) {
        const pkt = row[observer], now = tick * 20;
        const frame = decoder.decode(Buffer.from(pkt.hex,'hex'),pkt);
        client.applyNpcInfoFrame(frame,now,tick);
        if (tick === 5 && observer === 0) {
            assert.deepEqual(frame.removals,[1]);
            assert.equal(ecs.actors.size,0);
            actor = undefined;
            continue;
        }
        assert.deepEqual(frame.removals,[]);
        if (tick === 2) assert.equal(pkt.large,Boolean(observer));
        if (tick >= 2) assert.equal(frame.spawns[0].teleport,[3,5].includes(tick));
        const [next] = ecs.visibleNpcs([{id:1,baseType:2790,size:2,turnSpeed:32,level:0}],now);
        actor = next;
        if (tick === 0) { identity = actor.spawn; sequence = actor.sequenceTrack; assert.equal(sequence.seqId,42); }
        if (tick === 6 && observer === 0) assert.notEqual(actor.spawn,identity);
        else assert.equal(actor.spawn,identity);
        assert.equal(actor.sequenceTrack,tick === 6 && observer === 0 ? undefined : sequence);
        assert.equal(actor.path.x,center([3200,3200,3200,3207,3216,3270,3201][tick]));
        assert.deepEqual(actor.path.queue.map(s => s.x),
            tick === 1 ? [center(3201)] : tick === 2 ? [center(3201),center(3209)] : []);
    }
}
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_native_blocks_apply_at_receipt_before_any_snapshot_or_tick(self):
        import base64

        world = NpcWorld()
        world.spawn(14709, 3200, 3200, 0)
        npc = world.get(1)
        observer = NpcInfoState(64)
        packets = []

        def capture():
            snapshot = world.prepare_updates([(3200, 3200, 0, observer.render_distance)])
            world.post_tick()
            payload, prot = observer.encode_tick(3200, 3200, 0, snapshot)
            packets.append(dict(bytes=base64.b64encode(payload).decode(),
                                large=prot == ServerProt.NPC_INFO_LARGE_V6,
                                localTileX=3200, localTileY=3200, level=0))

        npc.set_face_angle(512)
        capture()
        npc.set_face_angle(None)
        world.step_npc(npc, 1, 0)
        npc.face_tile(3200, 3204)
        npc.anim_id, npc.anim_delay = 10, 2
        capture()
        world.exact_move(npc, 3204, 3200, angle=1536)
        npc.set_face_angle(768, instant=False)
        npc.anim_id, npc.anim_delay = 11, 3
        capture()
        npc.set_face_angle(None)
        npc.face_index, npc.anim_id = 2, 65535
        capture()

        script = """
import assert from 'node:assert/strict';
import {OsrsClient} from './web/game/OsrsClient.js';
const client = new OsrsClient(), ecs = client.npcEcs;
client.npcTypes.set(14709, {size:5,turnSpeed:32});
ecs.seqTypeLoader = {load: id => [10,11].includes(id) ? {frameIds:[1],frameLengths:[10]} : undefined};
const packets = JSON.parse(process.argv[1]);
function receive(index) {
    client.applyNpcInfo(packets[index], 2000, 8); // all four packets in one delivery
    return ecs.actors.get(1);
}
let a = receive(0);
assert.deepEqual([a.rotation,a.targetRot],[512,512]);
const identity = a.spawn, center = x => x*128+320;
a = receive(1);
assert.deepEqual([a.path.x,a.path.queue[0].x],[center(3200),center(3201)]);
assert.deepEqual([a.rotation,a.targetRot],[512,1024]); // face north from current fine position
assert.deepEqual([a.sequenceTrack.seqId,a.sequenceTrack.pathLength,a.sequenceTrack.startCycle],[10,1,100]);
a = receive(2);
assert.equal(a.spawn,identity);
assert.deepEqual([a.x,a.path.x,a.glide.toX,a.path.queue.length],[3204,center(3201),center(3204),0]);
assert.deepEqual([a.glide.start,a.glide.end,a.glide.rotation,a.targetRot],[100,130,1536,768]);
assert.deepEqual([a.sequenceTrack.seqId,a.sequenceTrack.pathLength,a.sequenceTrack.delay],[11,0,3]);
a = receive(3);
assert.equal(a.interactionIndex,65538);
assert.equal(a.sequenceTrack,undefined);
ecs.updateClient({},new Map(),2020);
assert.equal(a.rotation,1536);
assert.equal(a.path.x,center(3201)+12);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       check=True, cwd=Path(__file__).resolve().parents[1])

    def test_nested_observer_morph_and_missing_child(self):
        types = {1: NpcTypeData(1, multi_varbit=3, multi_npc=[2]),
                 2: NpcTypeData(2, multi_varp=4, multi_npc=[3, None, 1]),
                 3: NpcTypeData(3)}
        for selector, expected in [(0, types[3]), (1, None), (2, None)]:
            observer = SimpleNamespace(get_varbit=lambda _: 0, get_varp=lambda _: selector)
            self.assertIs(resolve_npc_type(1, types, observer), expected)
