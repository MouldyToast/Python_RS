import test from "node:test";
import assert from "node:assert/strict";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { ChatheadFactory } from "../web/render/ChatheadFactory.js";
import { PlayerChatheadFactory } from "../web/render/PlayerChatheadFactory.js";
import { ArchiveNpcTypeLoader } from "../web/rs/config/npctype/NpcTypeLoader.js";
import { getAppearance } from "../web/rs/config/player/PlayerAppearance.js";
import { Cs2Vm } from "../web/rs/cs2/Cs2Vm.js";
import { Opcodes } from "../web/rs/cs2/Opcodes.js";
import { ModelData } from "../web/rs/model/ModelData.js";
import { Model2DRenderer } from "../web/ui/model/Model2DRenderer.js";
import { ModelTriangles } from "../web/ui/model/ModelTriangles.js";
import { WidgetManager } from "../web/widgets/WidgetManager.js";

const uid = 231 << 16 | 2;
function triangle(x = 0) {
    const data = ModelData.fromMesh({vertices: [x, 0, 0, x + 8, 0, 0, x, 8, 0],
        faces: [0, 2, 1, 5000], materials: {}});
    data.vertexSkins = new Int32Array([1, 1, 0]);
    return data;
}

function setup() {
    const client = new OsrsClient();
    const manager = client.widgetManager = new WidgetManager();
    const w = {uid, groupId: 231, type: 6, parentUid: -1, modelFrame: 0, modelFrameCycle: 0, sequenceId: -1};
    manager.root = {};
    manager.groups.set(231, {widgets: new Map([[uid, w]])});
    manager.widgetByUid.set(uid, w);
    return {client, manager, w};
}

test("NPC body and head lists decode independently, including wide IDs and transformed speakers", () => {
    const type = ArchiveNpcTypeLoader.decode(Uint8Array.of(1, 1, 0, 1, 60, 2, 0, 53, 0, 81, 0), 4287);
    assert.deepEqual(type.modelIds, [1]);
    assert.deepEqual(type.chatheadModelIds, [53, 81]);
    const wide = ArchiveNpcTypeLoader.decode(Uint8Array.of(62, 1, 0, 1, 0, 2, 0), 1);
    assert.deepEqual(wide.chatheadModelIds, [65538]);
    assert.deepEqual(wide.modelIds, []);
    Object.assign(type, {transforms: [2, -1, 4], transformVarbit: 4391, transformVarp: -1});
    for (const [index, expected] of [[0, 2], [1, undefined], [3, 4]]) {
        assert.equal(type.transform({getVarbit: () => index}, {load: id => id}), expected);
    }
});

test("NPC assembly merges every part before lighting, scales and recolours, and shares pending reads", async () => {
    const calls = [];
    let ready;
    const loaded = new Promise(resolve => { ready = resolve; });
    const factory = new ChatheadFactory({async getModel(id) {
        calls.push(id);
        return triangle(id * 10);
    }}, null, ready);
    const npc = ArchiveNpcTypeLoader.decode(Uint8Array.of(60, 2, 0, 1, 0, 2, 0), 10);
    Object.assign(npc, {widthScale: 256, recolorFrom: [5000], recolorTo: [888]});
    assert.equal(factory.get(npc), undefined);
    assert.equal(factory.get(npc), undefined);
    await loaded;
    const model = factory.get(npc);
    assert.deepEqual(calls, [1, 2]);
    assert.equal(model.verticesCount, 6);
    assert.equal(Math.min(...model.verticesX), 20);
    assert.deepEqual([...model.faceColors], [888, 888]);
    assert.equal(factory.get(npc), model);
});

test("player uses interface kits, selected gender, coverage slots, both helmet parts and recolouring", async () => {
    const calls = [];
    const kits = {load: id => ({ifModelIds: id === 296 ? [] : [id + 100], modelIds: [999]})};
    const obj = {name: "Helmet", wearPos2: 8, wearPos3: -1, femaleHeadModel: 40, femaleHeadModel2: 41,
        maleHeadModel: 42, recolorFrom: [5000], recolorTo: [127]};
    const factory = new PlayerChatheadFactory({async getModel(id) {
        calls.push(id);
        return triangle(id);
    }}, null, kits, {load: id => id === 1153 ? obj : undefined});
    const appearance = getAppearance({equipment: "1153,-1", design: "1~47,296,5~0,0,0,0,0"});
    const helmet = await factory.build(appearance);
    assert.deepEqual(calls.splice(0), [40, 41]);
    assert.deepEqual([...helmet.faceColors], [127, 127]);
    await factory.build(getAppearance({equipment: "1153,-1"}));
    assert.deepEqual(calls.splice(0), [42, 110]);
    obj.wearPos3 = 11;
    await factory.build(getAppearance({equipment: "1153,-1"}));
    assert.deepEqual(calls.splice(0), [42]);
    await factory.build(getAppearance({}));
    assert.deepEqual(calls, [100, 110]);
});

test("packet heads snapshot the player, clear the previous speaker and reset a changed expression", async () => {
    const {client, w} = setup();
    client.renderer = {localPlayer: {npcTransformationId: 2033}};
    await client.handleWidgetPayload({action: "set_player_head", uid});
    client.renderer.localPlayer.npcTransformationId = 222;
    assert.equal(w.playerAppearance.npcTransformationId, 2033);
    await client.handleWidgetPayload({action: "set_npc_head", uid, npcId: 4287});
    assert.equal(w.playerAppearance, undefined);
    assert.equal(w.npcTypeId, 4287);
    assert.equal(w.isPlayerChathead, false);
    w.modelFrame = 13;
    await client.handleWidgetPayload({action: "set_animation", uid, animationId: 567});
    assert.equal(w.modelFrame, 0);
});

test("CC and IF model setters respect stack order and retire head state", () => {
    const {manager, w} = setup();
    const vm = new Cs2Vm({widgetManager: manager});
    vm.activeWidget = w;
    for (const prefix of ["CC", "IF"]) {
        const set = (op, ...args) => {
            for (const arg of args) vm.pushInt(arg);
            if (prefix === "IF") vm.pushInt(uid);
            vm.handlers.get(Opcodes[prefix + "_" + op])(vm.createHandlerContext(), 0);
            assert.equal(vm.intStackSize, 0);
        };
        set("SETNPCHEAD", 2033);
        assert.equal(w.npcTypeId, 2033);
        set("SETPLAYERHEAD_SELF");
        assert.equal(w.isPlayerChathead, true);
        assert.equal(w.isNpcChathead, false);
        set("SETMODEL", 52);
        assert.equal(w.isPlayerChathead, false);
        assert.equal(w.modelId, 52);
        assert.equal(manager.modelWidgets.size, 0);
    }
});

test("client ticks respect strict frame lengths, loop steps, hidden and closed groups", async () => {
    const {client, manager, w} = setup();
    await client.handleWidgetPayload({action: "set_npc_head", uid, npcId: 2033});
    await client.handleWidgetPayload({action: "set_animation", uid, animationId: 567});
    const loader = {load: () => ({frameIds: [10, 11, 12], frameLengths: [2, 3, 2], frameStep: 2})};
    manager.tickModelAnimations(2, loader);
    assert.equal(w.modelFrame, 0);
    manager.tickModelAnimations(1, loader);
    assert.equal(w.modelFrame, 1);
    manager.tickModelAnimations(5, loader);
    assert.deepEqual([w.modelFrame, w.modelFrameCycle], [1, 1]);
    w.hidden = true;
    manager.tickModelAnimations(4, loader);
    assert.equal(w.modelFrame, 1);
    w.hidden = false;
    manager.tickModelAnimations(2, {load: () => ({skeletalId: 1, skeletalDuration: 3, frameStep: 3})});
    assert.equal(w.modelFrame, 0);
    manager.groups.clear();
    manager.tickModelAnimations(4, loader);
    assert.equal(w.modelFrame, 0);
    manager.forgetWidget(w);
    assert.equal(manager.modelWidgets.size, 0);
});

test("widget animation applies base and chat overlay to a copy, ignoring the absent overlay sentinel", () => {
    const model = triangle().light(64, 850, -30, -50, -30);
    const renderer = new Model2DRenderer();
    renderer.seqTypeLoader = {load: () => ({frameIds: [1, 1], chatFrameIds: [4, 0x1ffff]})};
    renderer.seqFrameLoader = {load: id => ({types: [1], labels: [[1]], transforms: [[0, [id, 0, 0]]]})};
    const pose = renderer.applySequence(model, 567, 0);
    assert.deepEqual([...pose.verticesX], [5, 13, 0]);
    assert.deepEqual([...renderer.applySequence(model, 567, 1).verticesX], [1, 9, 0]);
    assert.deepEqual([...model.verticesX], [0, 8, 0]);
});

test("missing kits use the female clean-shaven jaw and unsigned hair colours", async () => {
    const ids = [];
    const kits = {
        ids: () => [45, 46],
        load: id => ({bodyPartyId: id === 45 ? 7 : 8, ifModelIds: id === 296 ? [] : [id]}),
    };
    const factory = new PlayerChatheadFactory({async getModel(id) {
        ids.push(id);
        const part = triangle();
        part.faceColors[0] = 6798;
        return part;
    }}, null, kits);
    const model = await factory.build({gender: 1, colors: [8]});
    assert.deepEqual(ids, [45]);
    assert.equal(model.faceColors[0], -31839 & 65535);
});

test("skeletal portrait animation uses local time and does not edit the cached model", () => {
    const data = triangle();
    data.animMayaGroups = [[0], [], []];
    data.animMayaScales = [[255], [], []];
    const model = data.light(64, 850, -30, -50, -30);
    const renderer = new Model2DRenderer();
    renderer.seqTypeLoader = {load: () => ({skeletalId: 222, skeletalDuration: 9})};
    renderer.skeletalSeqLoader = {load: id => {
        assert.equal(id, 222);
        return {frameAt: t => ({matrices: [[1, 0, 0, 0, 1, 0, 0, 0, 1, t, 0, 0]], alphas: []})};
    }};
    assert.deepEqual([...renderer.applySequence(model, 2, 12).verticesX], [3, 8, 0]);
    assert.equal(model.verticesX[0], 0);
});

test("switching to an item clears portrait and animation ownership", async () => {
    const {client, manager, w} = setup();
    await client.handleWidgetPayload({action: "set_player_head", uid});
    await client.handleWidgetPayload({action: "set_animation", uid, animationId: 567});
    assert.equal(manager.modelWidgets.size, 1);
    await client.handleWidgetPayload({action: "set_item", uid, itemId: 1153, quantity: 1});
    assert.equal(w.isPlayerChathead, false);
    assert.equal(manager.modelWidgets.size, 0);
    assert.equal(w.itemId, 1153);
});

test("a repeat draw reuses the portrait texture, a new frame or speaker replaces its content", () => {
    let draws = 0, releases = 0;
    const gpu = {
        modelTriangles: new ModelTriangles(),
        renderModelTexture(previous, triangles) {
            draws++;
            assert.equal(triangles.vertexCount, 3);
            assert.equal(triangles.runs.length, 1);
            return previous ?? {tex: {}};
        },
        gl: {deleteTexture() { releases++; }},
    };
    const renderer = new Model2DRenderer(null, gpu);
    const a = triangle().light(64, 850, -30, -50, -30);
    const b = triangle(10).light(64, 850, -30, -50, -30);
    const w = {uid, modelFrame: 0, modelZoom: 796, sequenceId: 567};
    renderer.seqTypeLoader = {load: () => ({frameIds: [1, 4]})};
    renderer.seqFrameLoader = {load: id => ({types: [1], labels: [[1]], transforms: [[0, [id, 0, 0]]]})};
    const draw = base => renderer.renderModelInstanceToCanvasExtents(base, w);
    const first = draw(a);
    assert.equal(draw(a), first);
    assert.equal(draws, 1);
    w.modelFrame = 1;
    const next = draw(a);
    assert.notEqual(next, first);
    assert.equal(next.texture, first.texture);
    assert.notEqual(draw(b).x, next.x);
    assert.equal(draws, 3);
    renderer.invalidatePaletteCaches();
    assert.equal(releases, 1);
    assert.equal(renderer.animatedModelMemo.size, 0);
});
