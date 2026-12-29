"""Read widget 1338 back at logical resolution against the injected rev239 masks."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MinimapSceneryTests(unittest.TestCase):
    def test_java_silhouettes(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                result = page.evaluate("""async () => {
                    const {GLRenderer} = await import("/widgets/gl/renderer.js");
                    const {MinimapRenderer} = await import("/widgets/gl/MinimapRenderer.js");
                    const {MinimapImageRenderer} = await import("/rs/map/MinimapImageRenderer.js");
                    const {renderWidgetTreeGL} = await import("/widgets/gl/widgetsGl/renderWidgetTree.js");
                    const {CacheIndex} = await import("/rs/cache/CacheIndex.js");
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const {WorldMapTileJob} = await import("/game/worker/WorldMapTileJob.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {TextureCache} = await import("/widgets/gl/texture-cache.js");
                    const manifest = await loadClientManifest();
                    const sprites = new CacheIndex(8, manifest.indices[8]);
                    const game = new OsrsClient();
                    await game.loadMapScenes(manifest);
                    const {mapScenes} = game;
                    const world = new WorldMapTileJob(new Dat2CacheLoaderFactory(manifest.indices), {});
                    const other = await world.rendererOptions.loadMapScenes();
                    if(!mapScenes[6].pixels.every((v,i) => other[6].pixels[i]===v)) throw Error("world map atlas");
                    world.dispose();
                    const width = 152, height = 152, count = width * height;
                    const canvas = Object.assign(document.createElement("canvas"), {width, height});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const minimapRenderer = new MinimapRenderer(renderer);
                    const ready = Promise.withResolvers();
                    const textures = new TextureCache(renderer, {sprites}, ready.resolve);
                    textures.getWidgetSpriteMaskById(1178);
                    await ready.promise;
                    const floor = {};
                    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
                    const map = {x:3136, z:3136, size:104};
                    const view = {maps:[map], level:0, hidden:true, players:new Map(), npcs:new Map()};
                    const client = {renderer:{minimapView:view, getMinimapIcons() {}}, mapScenes,
                        groundItems:{pilesByTile:new Map()}, clientState:{},
                        getMinimapFloor:()=>floor};
                    const widget = {contentType:1338, spriteId:1178, x:0, y:0, width, height};
                    const options = {client, manager, textures, minimapRenderer, hitRects:[],
                        clip:{x0:0, y0:0, x1:width, y1:height}};
                    function place(items) {
                        const types = items.map(([, , mapSceneId, sizeX, sizeY]) => ({mapSceneId, sizeX, sizeY}));
                        const image = new MinimapImageRenderer({load:id => types[id]});
                        const locPlacements = items.map(([x,z],i) => [i,x-map.x,z-map.z,10,0]);
                        const layer = image.renderScenery({size:104, planes:[{locPlacements}]}, 0);
                        floor.layer = layer;
                    }
                    const frame = new Uint8Array(count*4);
                    const table = Uint32Array.from({length:256}, (_,v) => {
                        for(let i=0;i<8;i++) v = (v>>>1) ^ (v&1 ? 0xedb88320 : 0);
                        return v;
                    });
                    let crc, min, max, changes, previous;
                    function reset() {
                        crc = -1; min = count; max = changes = 0; previous = undefined;
                    }
                    function draw(q,yaw,X,Z) {
                        client.minimapZoom = q/4;
                        Object.assign(view,{x:map.x+X/128, z:map.z+Z/128, angle:yaw*Math.PI/8192});
                        renderer.begin(width,height);
                        renderWidgetTreeGL(renderer,widget,options);
                        gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,frame);
                        let total=0, dirty=false;
                        for(let y=height-1;y>=0;y--) for(let x=0;x<width;x++) {
                            const index = (y*width+x)*4+3;
                            const bit = Number(frame[index] !== 0);
                            crc = (crc>>>8)^table[(crc^bit)&255];
                            total += bit;
                            if(previous && previous[index] !== frame[index]) dirty=true;
                        }
                        if(dirty) changes++;
                        (previous ??= new Uint8Array(frame.length)).set(frame);
                        min = Math.min(min,total); max = Math.max(max,total);
                    }
                    const checksum = () => (~crc>>>0).toString(16);
                    const trees = [], angles = [0,683,2048];
                    place([[3211,3194,6,1,1]]);
                    for(const yaw of angles) {
                        reset();
                        for(let i=0;i<=144;i++) draw(8,yaw,11072,Math.floor(7744-128*i/18));
                        trees.push([checksum(),min,max,changes]);
                    }
                    place([[3217,3193,6,1,1],[3221,3198,9,1,1],[3225,3194,25,2,2],[3220,3190,12,1,2]]);
                    reset();
                    for(let q=8;q<=32;q++) for(const yaw of angles) for(let i=0;i<=8;i++)
                        draw(q,yaw,11072+13*i,7488-11*i);
                    const sweep = checksum();
                    // Right-hand RuneLite replay, zoom enabled. Include every shape
                    // and rotation and hash every RGBA byte in top-down mask order.
                    place([]);
                    floor.terrain = new Uint32Array(2 * 104 * 104);
                    for (let z=0;z<104;z++) for (let x=0;x<104;x++) {
                        const k = 2 * (z * 104 + x);
                        floor.terrain[k] = ((7*x + 11*z) % 52 << 24) | 0x123456;
                        floor.terrain[k+1] = 0xffbc8a79;
                    }
                    let groundCrc = -1;
                    for (let q=8;q<=32;q++) {
                        for (const yaw of [0,683,2048,12117]) {
                            draw(q,yaw,6621+7*q,6885-11*q);
                            for (let y=height-1;y>=0;y--) for (let x=0;x<width*4;x++)
                                groundCrc = (groundCrc>>>8)^table[(groundCrc^frame[y*width*4+x])&255];
                        }
                        if (q===8 && (~groundCrc>>>0)!==0xfce61bb2) throw Error("2 px terrain CRC");
                    }
                    if ((~groundCrc>>>0)!==0x5733d818) throw Error("terrain sweep CRC");
                    // Replay all wall shapes, both tints and all orientations on
                    // empty terrain. The reference clears uncovered pixels to RGB 1.
                    floor.terrain.fill(0);
                    const walls = [];
                    for (let z=0;z<104;z++) for (let x=0;x<104;x++) {
                        const shape = [0,2,3,9][(x+z)%4], direction = ((x+2*z)>>2)&3;
                        walls.push(x,z,shape,direction | (((x+z)>>1)&1)*4);
                    }
                    floor.layer.walls = Uint8Array.from(walls);
                    let wallCrc = -1;
                    for (let q=8;q<=32;q++) {
                        for (const yaw of [0,683,2048,12117]) {
                            draw(q,yaw,6621+7*q,6885-11*q);
                            for (let y=height-1;y>=0;y--) for (let x=0;x<width*4;x++)
                                wallCrc = (wallCrc>>>8)^table[(wallCrc^frame[y*width*4+x])&255];
                        }
                        if (q===8 && (~wallCrc>>>0)!==0xf022ea1d) throw Error("2 px wall CRC");
                    }
                    if ((~wallCrc>>>0)!==0xde51ea07) throw Error("wall sweep CRC");
                    // Cache 2796, (2885,3556). Check the worker paths and the final masked widget.
                    async function bridgeCutout() {
                        const {SceneBuilder} = await import("/rs/scene/SceneBuilder.js");
                        const {loadFloorMaterials} = await import("/rs/config/floortype/FloorTypeLoader.js");
                        const {ArchiveMapElementTypeLoader} = await import("/rs/config/meltype/MapElementTypeLoader.js");
                        const {loadMinimapData, loadMinimap, SdMapDataLoader} = await import("/render/loader/SdMapDataLoader.js");
                        const factory = new Dat2CacheLoaderFactory(manifest.indices);
                        const types = factory.getLocTypeLoader(), files = factory.getMapFileLoader();
                        const builder = new SceneBuilder(files, types);
                        const materials = await loadFloorMaterials(factory.configIndex);
                        const state = {sceneBuilder: builder, textureIds: [], floorMaterialsLoader: {get: () => materials},
                            mapElementTypeLoader: new ArchiveMapElementTypeLoader(factory.configIndex),
                            minimapImageRenderer: new MinimapImageRenderer(types, factory.getTextureLoader())};
                        const signal = new AbortController().signal;
                        const input = {scene: {square: [45,55]}, level: 0};
                        const square = await new SdMapDataLoader().load(state, {mapX:45, mapY:55}, signal);
                        await types.init(signal);
                        builder.decodeLocs(square, await files.getLocData(45,55), manifest.indices[7]);
                        const tile = 5*64+36;
                        const present = square.planes[0].minimapLocs.some(([id,x,y,shape,turn]) =>
                            id === 1911 && x === 5 && y === 36 && shape === 9 && turn === 1);
                        if (!present || square.planes[1].renderFlags[tile] !== 2 ||
                            square.planes[1].overlays[tile][2] !== 1 || square.planes[1].colors[tile] != null)
                            throw Error("cache 2796 bridge fixture changed");
                        const shared = async locUpdate => {
                            const steps = builder.buildSceneSteps({square:[45,55], planes:Array.from({length:4},()=>({})),
                                sourceTextureIds:[], textureIds:[]}, materials, {minimapOnly:true, locUpdate}, signal);
                            let step;
                            do { step = await steps.next(); } while (!step.done);
                            const scene = step.value;
                            const wall = scene.locations.find(l => l.id === 1911 && l.x === 11 && l.y === 42);
                            const collision = scene.collisionMaps[0].getFlag(11,42);
                            const data = await loadMinimapData(state, {...input,locUpdate}, !locUpdate, signal, scene);
                            if (wall?.level !== 0 || collision !== scene.collisionMaps[0].getFlag(11,42))
                                throw Error("minimap changed the scene");
                            return data;
                        };
                        const initial = await shared();
                        const late = await loadMinimap(state, {...input,sceneLocUpdates:{}}, signal);
                        const compact = await loadMinimap(state, {...input,scene:square}, signal);
                        const layers = [initial.minimapLayers[0], late.layer, compact.layer];
                        for (const edit of ["door","loc"]) {
                            const update = await shared(edit);
                            if (update.minimapTerrain) throw Error("unexpected terrain on partial update");
                            layers.push(update.minimapLayers[0]);
                        }
                        const atWall = (v,i,a) => a[i-i%4] === 5 && a[i-i%4+1] === 36;
                        const actual = layers.map(l => l.walls.filter(atWall).join(","));
                        if (actual.some(w => w !== "5,36,9,17")) throw Error("linked wall " + JSON.stringify(actual));
                        const layer = layers[0];
                        const without = {...layer, walls:layer.walls.filter((v,i,a) => !atWall(v,i,a))};
                        floor.terrain = initial.minimapTerrain[0];
                        Object.assign(map,{x:2880,z:3520,size:64});
                        for (let q=8;q<=32;q++) for (const yaw of [0,683,2048,4096,12117]) {
                            floor.layer = without;
                            draw(q,yaw,5*128+64,36*128+64);
                            const control = frame.slice();
                            floor.layer = layer;
                            draw(q,yaw,5*128+64,36*128+64);
                            let changed = 0;
                            for (let i=0; i<frame.length; i+=4) {
                                if (frame[i]===control[i] && frame[i+1]===control[i+1] && frame[i+2]===control[i+2]) continue;
                                if (frame[i]!==238 || frame[i+1]!==238 || frame[i+2]!==238 || frame[i+3]!==255)
                                    throw Error("wrong diagonal colour");
                                changed++;
                            }
                            if (!changed || (!yaw && q%4===0 && changed!==q/4)) throw Error("diagonal " + [q,yaw,changed]);
                        }
                        Object.assign(map,{x:3136,z:3136,size:104});
                    }
                    await bridgeCutout();
                    delete floor.terrain;
                    // One green sprite, with a transparent left quarter, crossing a
                    // two-tile white wall. Swap the order via upper-plane flag 8.
                    const pixels = new Uint8Array(8*8*4);
                    for(let i=0;i<64;i++) if(i%8>=2) pixels.set([0,255,0,255],4*i);
                    client.mapScenes = [{width:8,height:8,x:0,y:0,frameWidth:8,frameHeight:8,pixels}];
                    const image = new MinimapImageRenderer({load:id => id ?
                        {mapSceneId:0,sizeX:1,sizeY:1} : {isInteractive:0}});
                    const wall = [[0,64,64,0,3],[0,65,64,0,3]], tree = [1,65,64,10,0];
                    const flags = {[64*104+64]:8,[65*104+64]:8};
                    function sample(q, upper, scale, isolated = false) {
                        const planes = [{locPlacements:upper?[tree]:[...wall,tree]},
                            {locPlacements:upper?wall:[],renderFlags:flags}];
                        const layer = image.renderScenery({size:104,planes},0);
                        if (isolated) layer.walls = new Uint8Array();
                        floor.layer = layer;
                        const size = width*scale;
                        if(canvas.width!==size) canvas.width=canvas.height=size;
                        client.minimapZoom = q/4;
                        Object.assign(view,{x:map.x+64,z:map.z+64,angle:0});
                        renderer.begin(width,height);
                        renderWidgetTreeGL(renderer,widget,options);
                        const row = new Uint8Array(size*4);
                        const {sx,x0,sz,z0,zoom} = minimapRenderer.surface;
                        const bottom = Math.trunc(sz-(map.z+64-z0)*zoom)-84;
                        const y = Math.floor((bottom-.5)*scale);
                        gl.readPixels(0,size/2-1-y,size,1,gl.RGBA,gl.UNSIGNED_BYTE,row);
                        const left = Math.trunc(sx+(map.x+64-x0)*zoom)-84;
                        const right = Math.trunc(sx+(map.x+66-x0)*zoom)-84;
                        return row.subarray(size*2+4*Math.ceil(left*scale-.5), size*2+4*Math.ceil(right*scale-.5));
                    }
                    for(const scale of [1,1.25,2]) for(let q=8;q<=32;q++) {
                        const sprite = sample(q,false,scale,true);
                        const lower = sample(q,false,scale);
                        const upper = sample(q,true,scale);
                        let covered = 0;
                        for(let i=0;i<sprite.length;i+=4) {
                            const opaque = sprite[i+3]===255;
                            if(opaque) covered++;
                            // X precedes plane. Use the projected tile boundary.
                            const {sx,x0,zoom} = minimapRenderer.surface;
                            const left = Math.trunc(sx+(map.x+64-x0)*zoom)-84;
                            const split = Math.trunc(sx+(map.x+65-x0)*zoom)-84;
                            const earlier = Math.floor((Math.ceil(left*scale-.5)+i/4+.5)/scale) < split;
                            if(lower[i] !== (opaque ? 0 : 238) || upper[i] !== (opaque && earlier ? 0 : 238)
                                || lower[i+3]!==255)
                                throw Error("order " + [scale,q,i/4,opaque,lower[i],upper[i]]);
                        }
                        if(!covered || covered===sprite.length/4) throw Error("no overlap "+[q,scale,covered]);
                    }
                    if(gl.getParameter(gl.CURRENT_PROGRAM)!==renderer.program ||
                        gl.getParameter(gl.ACTIVE_TEXTURE)!==gl.TEXTURE0 ||
                        gl.getParameter(gl.VERTEX_ARRAY_BINDING)) throw Error("widget state");
                    const texture = minimapRenderer.sceneryTexture;
                    minimapRenderer.clearScenery();
                    return [trees,sweep,gl.isTexture(texture),gl.getError()];
                }""")
                self.assertEqual(result, [[["4e59bf19", 7, 7, 16], ["b2ba88c0", 6, 8, 16],
                                           ["d27cb6e4", 4, 7, 16]], "c2475c3b", False, 0])
            finally:
                browser.close()
