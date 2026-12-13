import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { CacheFiles } from "../web/rs/cache/CacheFiles.js";
import { CacheIndex } from "../web/rs/cache/CacheIndex.js";
import { CacheSystem } from "../web/rs/cache/CacheSystem.js";
import { validatePartialContentResponse } from "../web/rs/cache/js5/HttpRange.js";
import { WorkerJs5Coordinator } from "../web/rs/cache/js5/Js5Coordinator.js";
import { PresenceBitset } from "../web/rs/cache/js5/PresenceBitset.js";
import { Sector } from "../web/rs/cache/store/Sector.js";
import { SparseDat2 } from "../web/rs/cache/store/SparseDat2.js";

test("the worker batches group misses through OsrsClient and decodes both containers", {timeout: 2000}, async t => {
    const idx = new Uint8Array(12);
    const dat = new Uint8Array(4 * Sector.SIZE);
    const long = new Uint8Array(600).fill(41);
    const short = Uint8Array.of(9, 7, 4);
    for (const [group, firstSector, payload] of [[0, 1, long], [1, 3, short]]) {
        const container = new Uint8Array(5 + payload.length);
        new DataView(container.buffer).setUint32(1, payload.length);
        container.set(payload, 5);
        idx.set([0, container.length >> 8, container.length & 255, 0, 0, firstSector], group * 6);
        for (let offset = 0; offset < container.length; offset += Sector.DATA_SIZE) {
            const chunk = offset / Sector.DATA_SIZE;
            const sector = firstSector + chunk;
            const next = offset + Sector.DATA_SIZE < container.length ? sector + 1 : 0;
            dat.set([0, group, 0, chunk, 0, 0, next, 7], sector * Sector.SIZE);
            dat.set(container.subarray(offset, offset + Sector.DATA_SIZE), sector * Sector.SIZE + Sector.HEADER_SIZE);
        }
    }

    const dat2 = new SparseDat2(dat.length, true);
    // Reuse the same DAT2 chunk so the worker must receive the completed request
    // over the coordinator even though no new shared chunk will be announced.
    dat2.write(0, new Uint8Array(Sector.SIZE));
    const presence = PresenceBitset.forSectorCount(4, true);
    const files = new CacheFiles(new Map([[CacheFiles.META_FILE_NAME, new ArrayBuffer(6)],
        [CacheFiles.INDEX_FILE_PREFIX + 7, idx.buffer]]));
    const workerDat2 = SparseDat2.from(structuredClone(dat2));
    const workerStore = CacheSystem.fromFiles(files, new PresenceBitset(presence.bits), workerDat2).getStore();
    const client = {
        workerPool: {
            addCacheChunk: (index, chunk) => workerDat2.addChunk(index, chunk),
        },
    };
    const fetchChannel = `test-js5-${process.pid}`;
    OsrsClient.prototype.initCacheSystem.call(client, {
        files, sparse: {
            dat2, presenceBits: presence.bits, fetchChannel,
            dat2Url: "/scene/cache/2796/main_file_cache.dat2", dat2Version: '"2796"',
        },
    });
    const coordinator = new WorkerJs5Coordinator(workerStore, fetchChannel);
    const originalFetch = globalThis.fetch;
    const ranges = [];
    t.after(() => {
        globalThis.fetch = originalFetch;
        client.unsubscribeDat2Chunks();
        client.js5Coordinator.close();
        coordinator.close();
    });
    globalThis.fetch = async (url, {headers}) => {
        assert.equal(url, "/scene/cache/2796/main_file_cache.dat2");
        ranges.push(headers.Range);
        return new Response(dat, {
            status: 206, headers: {"Content-Range": `bytes 0-${dat.length - 1}/${dat.length}`, ETag: '"2796"'},
        });
    };
    assert.equal(workerStore.isGroupPresent(7, 0), false);
    const decoded = await Promise.all([
        CacheIndex.read(7, 0, workerStore, coordinator),
        CacheIndex.read(7, 1, workerStore, coordinator),
    ]);
    assert.deepEqual(decoded, [long, short]);
    assert.deepEqual(ranges, [`bytes=0-${dat.length - 1}`]);
    assert.equal(workerStore.isGroupPresent(7, 0), true);
    assert.deepEqual(await CacheIndex.read(7, 0, workerStore), long);
});

test("DAT2 ranges from another file cannot populate the sparse store", () => {
    const response = new Response(Uint8Array.of(0), {
        status: 206, headers: {"Content-Range": "bytes 0-0/1040", ETag: '"old"'},
    });
    assert.throws(() => validatePartialContentResponse(response, 0, 1, "dat2", 1040, '"new"'), /Cache file changed/);
    assert.throws(() => validatePartialContentResponse(response, 0, 1, "dat2", 520, '"old"'), /Cache file changed/);
});
