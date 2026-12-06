import assert from "node:assert/strict";
import test from "node:test";
import { ArchiveSeqTypeLoader } from "../web/rs/config/seqtype/SeqTypeLoader.js";
import { createPlayerSequenceLoaders } from "../web/rs/model/seq/SeqFrameLoader.js";

test("first player sample gets its definition synchronously and requests only the frame group", async t => {
    const records = { 819: Buffer.from([1, 0, 1, 0, 4, 0, 2, 0, 7, 0]).toString("base64") };
    const archive = new ArchiveSeqTypeLoader(records);
    const requested = [];
    t.mock.method(globalThis, "fetch", async url => {
        requested.push(url);
        return Response.json({ frames: { 2: [0, []] }, bases: [[[], []]] });
    });
    const ready = Promise.withResolvers();
    const loaders = createPlayerSequenceLoaders(new AbortController().signal, ready.resolve, archive);
    const type = loaders.seqTypeLoader.load(819);
    assert.equal(type, archive.load(819));
    assert.equal(archive.load(820), undefined);
    assert.deepEqual(type.frameLengths, [4]);
    assert.equal(loaders.seqFrameLoader.load(type.frameIds[0]), undefined);
    await ready.promise;
    assert.equal(loaders.seqFrameLoader.load(type.frameIds[0]).baseId, 0);
    assert.deepEqual(requested, ["/scene/player/frames/7.json"]);
});
