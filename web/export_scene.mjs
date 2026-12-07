import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import { get } from "node:http";
import { join } from "node:path";
import { renderDataWorker } from "./game/worker/RenderDataWorker.js";
import { Archive } from "./rs/cache/Archive.js";
import { CacheIndex } from "./rs/cache/CacheIndex.js";
import { Bzip2 } from "./rs/compression/Bzip2.js";
import { Dat2MapIndex } from "./rs/map/MapFileIndex.js";
import { SpriteTextureLoader } from "./rs/texture/SpriteTextureLoader.js";

// The raw cache endpoint serves a single response per HTTP connection.
function request(url) {
    return new Promise((resolve, reject) => {
        get(url, {agent: false}, async response => {
            try {
                const chunks = [];
                for await (const chunk of response) chunks.push(chunk);
                resolve(new Response(Buffer.concat(chunks), {status: response.statusCode}));
            } catch (error) {
                reject(error);
            }
        }).on("error", reject);
    });
}

async function publish(output, name, data) {
    const temporary = join(output, `.${name}.${randomUUID()}.tmp`);
    try {
        await writeFile(temporary, data);
        await rename(temporary, join(output, name));
    } finally {
        await rm(temporary, {force: true});
    }
}

async function exportScene(origin, output, requestedSquares) {
    const response = await request(`${origin}/scene/manifest.json?indices`);
    if (!response.ok) throw new Error(`Cache manifest: ${response.status}`);
    const {schema, revision, cache, indices} = await response.json();
    const mapIndex = new Dat2MapIndex(indices[5]);
    const coordinates = requestedSquares.map(key => {
        const square = key.split(",").map(Number);
        if (mapIndex.getTerrainArchiveId(...square) === -1) {
            throw new Error(`Map square ${key} is missing from cache ${cache}`);
        }
        return square;
    });

    await Bzip2.initWasm(await readFile(new URL("./rs/compression/wasm-bz2/module.wasm", import.meta.url)));
    const fetchGroup = (index, group) => CacheIndex.fetchGroup(index, group, origin, request);
    const textureBytes = await fetchGroup(9, 0);
    const definitions = Archive.decode(indices[9][0], textureBytes);
    const transparentTextureIds = SpriteTextureLoader.getTransparentTextureIds(definitions);
    renderDataWorker.initCache(indices, [], transparentTextureIds, {textureBytes}, fetchGroup);
    const {signal} = new AbortController();
    const {result: avatar} = await renderDataWorker.load("default-avatar", {}, signal);

    await mkdir(output, {recursive: true});
    const squares = {};
    for (const square of coordinates) {
        const {result} = await renderDataWorker.load("square", {square, embedTextures: true}, signal);
        const textures = Object.fromEntries(Object.entries(result.textures).map(
            ([id, pixels]) => [id, Buffer.from(pixels).toString("base64")]));
        const data = JSON.stringify({...result, textures, avatar}, (_, value) =>
            ArrayBuffer.isView(value) ? Array.from(value) : value);
        const sha256 = createHash("sha256").update(data).digest("hex");
        const file = `${square.join("-")}-${sha256}.json`;
        await publish(output, file, data);
        squares[square.join(",")] = {file, sha256};
    }
    await publish(output, "manifest.json", JSON.stringify({schema, revision, cache, squares, transparentTextureIds}, null, 2) + "\n");
}

try {
    await exportScene(process.argv[2], process.argv[3], process.argv.slice(4));
} catch (error) {
    console.error(`Scene export failed: ${error.message}`);
    process.exitCode = 1;
}
