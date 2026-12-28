import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";

function fixture() {
    const client = new OsrsClient();
    const requested = [], generated = [], draws = [], images = new Map();
    client.worldRenderer = {clearMinimapSources() {}, requestMinimapImage: (...args) => requested.push(args)};
    const sampler = {};
    let bound, active = null;
    const gl = {
        createSampler: () => sampler, samplerParameteri() {}, texParameteri() {},
        bindSampler(unit, value) { assert.equal(unit, 0); active = value; },
        bindTexture(target, texture) { bound = texture; },
        generateMipmap() { generated.push(bound); },
    };
    const renderer = new MinimapRenderer({gl, setMask() {},
        drawQuad(texture) { draws.push({texture, active}); }});
    const view = {x: 3232, z: 3232, level: 0, maps: [{x: 3200, z: 3200}, {x: 3264, z: 3200}]};
    const textures = {getTextureFromUrl: url => images.get(url)};
    function load(x) {
        const url = URL.createObjectURL(new Blob());
        client.setMinimapImageUrl(x, 50, url);
        const texture = {url};
        images.set(url, texture);
        return texture;
    }
    function draw(angle = 0) {
        renderer.begin({x: 0, y: 0, width: 100, height: 100}, angle, client.minimapZoom / 4);
        renderer.drawTerrain(client, textures, view);
        assert.equal(active, null);
    }
    return {client, draw, view, load, textures, sampler, requested, generated, draws};
}

test("wheel bursts and camera movement reuse resident textures without floor rebuilds", t => {
    const {client, draw, load, requested, generated, draws, sampler} = fixture();
    t.after(() => client.clearMinimapImageUrls());
    const first = load(50), next = load(51);
    draw();
    assert.deepEqual(generated, []);
    assert.deepEqual(draws, [{texture: first, active: null}]);
    for (let i = 0; i < 8; i++) {
        client.applyMinimapWheelZoom(1);
        draw(i * 0.3);
        assert.equal(draws.at(-1).active, sampler);
    }
    for (const zoom of [4, 6, 8, 2, 3, 2.25, 2]) {
        client.setMinimapZoom(zoom);
        draw();
        assert.equal(draws.at(-1).active, zoom < 4 ? sampler : null);
    }
    assert.deepEqual(requested, []);
    assert.deepEqual(generated, [first, next]);
});

test("moving into a new square prepares its texture once and replacing it refreshes the mip", t => {
    const {client, view, draw, load, requested, generated} = fixture();
    t.after(() => client.clearMinimapImageUrls());
    const first = load(50);
    client.setMinimapZoom(3);
    draw();
    assert.deepEqual(requested, [[51, 50, 0]]);
    const next = load(51);
    draw();
    assert.deepEqual(generated, [first]);
    view.x = 3263.75;
    draw();
    draw(Math.PI / 3);
    const replacement = load(51);
    draw();
    assert.deepEqual(generated, [first, next, replacement]);
    assert.equal(requested.length, 1);
});

test("an aborted terrain draw restores the widget sampler", t => {
    const {client, draw, textures, load} = fixture();
    t.after(() => client.clearMinimapImageUrls());
    load(50);
    client.setMinimapZoom(2);
    const lookup = textures.getTextureFromUrl;
    textures.getTextureFromUrl = () => { throw new Error("cancelled"); };
    assert.throws(() => draw(), /cancelled/);
    textures.getTextureFromUrl = lookup;
    client.setMinimapZoom(4);
    draw();
});
