import gameCache from "../web/game-cache.json" with { type: "json" };
import assert from "node:assert/strict";
import test from "node:test";
import { gzipSync } from "node:zlib";
import { ArchiveSeqTypeLoader } from "../web/rs/config/seqtype/SeqTypeLoader.js";
import { ByteBuffer } from "../web/rs/io/ByteBuffer.js";
import { Container } from "../web/rs/cache/Container.js";
import { createPlayerSequenceLoaders } from "../web/rs/model/seq/SeqFrameLoader.js";
import { IndexSeqBaseLoader } from "../web/rs/model/seq/SeqBaseLoader.js";
import { IndexSkeletalSeqLoader } from "../web/rs/model/skeletal/SkeletalSeqLoader.js";
import { animationModel, copyAnimated } from "../web/rs/model/ModelAnimation.js";

function storedContainer(data) {
    const header = Buffer.alloc(5);
    header.writeUInt32BE(data.length, 1);
    return Buffer.concat([header, data, Uint8Array.of(0, 1)]);
}

test("DAT2 container decoding respects payload boundaries and checks decompressed lengths", async () => {
    const data = Uint8Array.of(1, 2, 3, 4);
    const stored = storedContainer(data);
    const subview = Buffer.concat([Uint8Array.of(0xff), stored]).subarray(1);
    assert.deepEqual((await Container.decode(new ByteBuffer(subview))).data, data);
    await assert.rejects(Container.decode(new ByteBuffer(stored.subarray(0, 8))), /Invalid byte range/);

    const gzip = gzipSync(data);
    const header = Buffer.alloc(9);
    header[0] = 2;
    header.writeUInt32BE(gzip.length, 1);
    header.writeUInt32BE(data.length, 5);
    const container = Buffer.concat([header, gzip, Uint8Array.of(0, 1)]);
    assert.deepEqual((await Container.decode(new ByteBuffer(container))).data, data);
    container.writeUInt32BE(data.length + 1, 5);
    await assert.rejects(Container.decode(new ByteBuffer(container)), /Cache container size mismatch/);
});

test("first player sample gets its definition synchronously and requests only the frame group", async t => {
    const records = new Map([[819, Uint8Array.of(1, 0, 1, 0, 4, 0, 2, 0, 7, 0)]]);
    const archive = new ArchiveSeqTypeLoader(records);
    const requested = [];
    t.mock.method(globalThis, "fetch", async url => {
        requested.push(url);
        assert.equal(url, `/scene/cache/${gameCache.cache}/0/7.dat2`);
        return new Response(storedContainer(Uint8Array.of(0, 0, 0)));
    });
    const {Dat2SeqFrameLoader} = await import("../web/rs/model/seq/SeqFrameLoader.js");
    const {CacheIndex} = await import("../web/rs/cache/CacheIndex.js");
    const base = {load: async baseId => ({baseId, types: [], labels: []})};
    const native = {seqFrameLoader: new Dat2SeqFrameLoader(new CacheIndex(0, {7: [2]}), base)};
    const ready = Promise.withResolvers();
    const loaders = createPlayerSequenceLoaders(new AbortController().signal, ready.resolve, archive, native);
    const type = loaders.seqTypeLoader.load(819);
    assert.equal(type, archive.load(819));
    assert.equal(archive.load(820), undefined);
    assert.deepEqual(type.frameLengths, [4]);
    assert.equal(loaders.seqFrameLoader.load(type.frameIds[0]), undefined);
    await ready.promise;
    assert.equal(loaders.seqFrameLoader.load(type.frameIds[0]).baseId, 0);
    assert.deepEqual(requested, [`/scene/cache/${gameCache.cache}/0/7.dat2`]);
});

test("native frame maps retry a failed base and make sibling frames immediately drawable", async t => {
    const { Dat2CacheLoaderFactory } = await import("../web/rs/cache/loader/Dat2CacheLoaderFactory.js");
    // Two three-byte frames followed by the DAT2 single-chunk size deltas.
    const frames = Uint8Array.of(0, 2, 0, 0, 2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 1);
    let groups = 0, bases = 0;
    t.mock.method(globalThis, "fetch", async path => {
        if (path === `/scene/cache/${gameCache.cache}/0/9.dat2`) {
            groups++;
            return new Response(storedContainer(frames));
        }
        assert.equal(path, `/scene/cache/${gameCache.cache}/1/2.dat2`);
        if (++bases === 1) return new Response(null, { status: 503 });
        return new Response(storedContainer(Uint8Array.of(0)));
    });
    const factory = new Dat2CacheLoaderFactory({ 0: { 9: [1, 3] }, 1: { 2: [0] }, 22: {} });
    const native = { seqFrameLoader: factory.getSeqFrameLoader(), skeletalSeqLoader: factory.getSkeletalSeqLoader() };
    assert.equal(native.seqFrameLoader, factory.getSeqFrameLoader());
    assert.equal(native.skeletalSeqLoader, factory.getSkeletalSeqLoader());
    const id = (9 << 16) + 1;
    await assert.rejects(native.seqFrameLoader.load(id), /503/);
    assert.equal(native.seqFrameLoader.getLoaded(id), undefined);
    await native.seqFrameLoader.load(id);
    const { seqFrameLoader } = createPlayerSequenceLoaders(
        new AbortController().signal, () => assert.fail("resident frame scheduled a redraw"), {}, native);
    assert.equal(seqFrameLoader.load(id + 2).baseId, 2);
    assert.equal(groups, 1);
    assert.equal(bases, 2);
});

test("DAT2 multi-chunk archive retains sparse file IDs and signed size deltas", async () => {
    const { Archive } = await import("../web/rs/cache/Archive.js");
    const bytes = Uint8Array.of(1, 2, 3, 4, 5, 6, 0, 0, 0, 2, 255, 255, 255, 255,
        0, 0, 0, 1, 0, 0, 0, 1, 2);
    const files = Archive.decode([2, 7], bytes);
    assert.deepEqual([...files.get(2)], [1, 2, 4]);
    assert.deepEqual([...files.get(7)], [3, 5, 6]);
});

test("worker retries group 12 and shares decoded definitions across concurrent requests", async t => {
    const { CacheIndex } = await import("../web/rs/cache/CacheIndex.js");
    let requests = 0;
    t.mock.method(globalThis, "fetch", async url => {
        assert.equal(url, `/scene/cache/${gameCache.cache}/2/12.dat2`);
        if (++requests === 1) return new Response(null, {status: 503});
        return new Response(storedContainer(Uint8Array.of(13, 0, 1, 0, 2, 15, 0, 3, 0, 9, 17, 1, 4, 0)));
    });
    const loader = ArchiveSeqTypeLoader.fromIndex(new CacheIndex(2, {12: [123]}));
    await assert.rejects(loader.get(123), /503/);
    const [a, b] = await Promise.all([loader.get(123), loader.get(123)]);
    assert.equal(a, b);
    assert.equal(a.skeletalId, 65538);
    assert.equal(a.skeletalDuration, 6);
    assert.deepEqual(a.skeletalMasks, [4]);
    assert.equal(await loader.get(124), undefined);
    assert.equal(requests, 2);
});

test("preloaded group 12 supports synchronous first pose and worker reads without a fetch", async t => {
    const {Archive} = await import("../web/rs/cache/Archive.js");
    const {CacheIndex} = await import("../web/rs/cache/CacheIndex.js");
    t.mock.method(globalThis, "fetch", () => assert.fail("unexpected archive request"));
    for (const storage of [ArrayBuffer, SharedArrayBuffer]) {
        const record = Uint8Array.of(1, 0, 1, 0, 4, 0, 2, 0, 7, 0);
        const group = new Uint8Array(new storage(record.length));
        group.set(record);
        const main = new ArchiveSeqTypeLoader(Archive.decode([819], group)).load(819);
        assert.deepEqual(main.frameIds, [7 << 16 | 2]);
        const index = new CacheIndex(2, {12: [819]}, {12: structuredClone(group)});
        assert.deepEqual(await ArchiveSeqTypeLoader.fromIndex(index).get(819), main);
    }
});

test("packed skeletal definitions retain inverse bind, weighted skinning, face alpha and movement priorities", async () => {
    function bone(parent, x) {
        const bytes = Buffer.alloc(2 + 19 * 4);
        bytes.writeInt16BE(parent);
        [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, 0, 0, 1, 0, 0, 0]
            .forEach((value, i) => bytes.writeFloatBE(value, 2 + i * 4));
        return bytes;
    }
    function curve(kind, group, channel, values) {
        const header = Uint8Array.of(kind, group + 64, channel, 0, values.length, 0, 0, 0, 0);
        const keys = values.map((value, tick) => {
            const key = Buffer.alloc(22);
            key.writeInt16BE(tick);
            [value, 1, 0, 1, 0].forEach((number, i) => key.writeFloatBE(number, 2 + i * 4));
            return key;
        });
        return Buffer.concat([header, ...keys]);
    }
    const base = Buffer.concat([Uint8Array.of(1, 5, 1, 0, 0, 2, 1), bone(-1, 0), bone(0, 10)]);
    const track = Buffer.concat([Uint8Array.of(1, 0, 9, 0, 0, 0, 2, 0, 0, 3),
        curve(1, 0, 4, [0, 6]), curve(1, 1, 4, [10, 14]), curve(4, 0, 16, [0, 0.5])]);
    const frameLoader = new IndexSkeletalSeqLoader(
        {getArchive: async group => group === 7 ? new Map([[3, track]]) : undefined},
        new IndexSeqBaseLoader({getArchive: async group => group === 9 ? new Map([[0, base]]) : undefined}));
    const records = new Map([
        [1, Uint8Array.of(1, 0, 1, 0, 8, 0, 0, 0, 31, 3, 1, 0, 13, 0, 7, 0, 3, 15, 0, 4, 0, 6, 0)],
        [2, Uint8Array.of(17, 1, 0, 9, 1, 10, 0, 13, 0, 7, 0, 3, 15, 0, 4, 0, 6, 0)],
    ]);
    const seqLoader = new ArchiveSeqTypeLoader(records);
    const seq = seqLoader.load(1);
    assert.deepEqual([seq.skeletalDuration, seq.precedenceAnimating, seq.priority], [2, 2, 2]);
    assert.deepEqual([seqLoader.load(2).precedenceAnimating, seqLoader.load(2).priority], [1, 0]);

    const skeletal = await frameLoader.load(seq.skeletalId);
    assert.deepEqual(skeletal.parents, [-1, 0]);
    assert.equal(skeletal.inverseBind[1][9], -10);
    assert.equal(await frameLoader.load(7 << 16), undefined);
    const mesh = {vertices: [10, 0, 0, 10, 0, 0], faces: [0, 1, 0, 0],
        boneWeights: [[[1, 255]], [[0, 127], [1, 128]]], faceSkins: [0]};
    const model = animationModel(mesh);
    const bind = copyAnimated(model, false);
    bind.animateSkeletal(skeletal.frameAt(0));
    assert.deepEqual(Array.from(bind.finish().vertices, value => value === 0 ? 0 : value), mesh.vertices);
    const pose = copyAnimated(model, false);
    pose.animateSkeletal(skeletal.frameAt(1));
    const vertices = pose.finish().vertices;
    assert.equal(vertices[0], 20);
    assert.ok(Math.abs(vertices[3] - (16 + 4 * 128 / 255)) < 1e-6);
    assert.equal(pose.faceAlphas[0], 127);
});
