# Historical player crowd replay

These are the 29 December 2026 Chromium 149 ANGLE SwiftShader experiments
for [the player measurements](webgl-measurements.md#crowded-player-controls).
The scripts below preserve the original inputs and hooks. They are
diagnostic text for isolated snapshots and do not implement a current
profiler. [The scene plan](../plans/webgl-scene.md#required-comparisons-by-checkpoint)
owns further work. Its 0A inventory requires no replay or timing.

The original external reports were `Python_RS-Stage-4-Crowd-Performance.html`
(raw samples), `Python_RS-Stage-4-Player-Verification.html` (crops) and
`Python_RS-Stage-3-Projection-Verification.html`. The scripts reproduce
the browser workload only. Reconstruct the independent Java and raster
comparisons separately from original cache parts, injected client and GPU
sources. A browser-merged model on both sides can mask assembly defects.

## Historical conditions

- **Isolated pass.** Use a 640×480 single-sample RGBA8/depth24 target, one-tile spacing, eight headings, pitch 0.94, yaw 2.24, scale 400 and distance 23 or 5. Advance 20 ms per replay step. Use 24 warm-ups and 48 timed frames per case in each of two sessions, reversing case order. Pool 96 samples per row. Keep counters from the last warm-up separate. Use the median and nearest-rank p95. A pilot with unloaded walk frames was excluded.
- **Full scene.** Use Lumbridge (3222, 3218), the regular scene loop and an idle local player. The historical 640×480 viewport yielded a 614×480 canvas. Nominal 100 varied actors included 19 remote walk requests before tile selection. Record selected counts. The historical scene sample was one run per build, with 40 samples for each repeated count, 20 at 200 and 40 mixed. Repeat for confirmation.
- **Fair comparisons.** Use the same machine and conditions, wait for assets, verify actual draws and sequence IDs, and alternate builds. The isolated pass begins after selection. Selection and preparation are included in the full-scene player segment. Report readback separately. Treat JS submission as sensitive to GPU backpressure. The replay pins player policy to high to expose the crowd. Check normal policies separately.

## Checks for a new measurement

Keep untouched historical files separate from adapted copies. Record
the snapshot SHA, script changes, runtime, device and actual policy.
Apply the [paired measurement rules](../plans/webgl-scene.md#matched-windows-measurements)
to new results. The pooled historical frames are correlated within a run.

| Risk | Check before trusting a comparison |
|---|---|
| Source replacement | Verify the expected count and position of every required marker for that build and syntax-check transformed modules. Record selection, pose preparation, actual draws, readback and end-of-frame boundaries. Reject a silent no-op. Several calls to `playerRenderer.update` can be intentional. |
| Pose readiness | `poseRow` belongs to the old label path. In an adapted sorted build verify the requested sequence and frame, resolved appearance, `group`, submitted faces and real draw. Check every design and distinguish a fallback base, deliberately suppressed idle, waiting assets and failed loads. A missing counter is unknown. |
| Cache pressure | The original heavy cases use 60 and 100. Add 91 and 92 to `unique-walk` on both sides. Record actual charged bytes, hits, misses, evictions, builds per cause, repeated requests for the same key within a frame and distinct uploads. Separate unchanged frames, synchronised transitions and staggered starts. Count active bases, temporary arrays, deferred references and post-trim releases. |
| WebGL traffic | The historical wrapper counts `bufferData` sizes, including numeric reservations. Count allocations separately from payload bytes. Include actual `bufferSubData` ranges for positions and bias, element buffers, textures, replacement and release. Distinguish opaque colour, depth replay and deferred alpha. Check extension and fallback draws where applicable. |
| Population | Record requested, selected, prepared, culled and drawn counts. Check the close camera, 200/201 threshold, varied gear, ghosts, mixed NPC actions, mobile and ordinary policy separately. The isolated replay bypasses tile selection. A synthetic actor request alone cannot establish observation in game. |
| Timing | Per-draw counters in `inject.txt` describe the final warm-up. Timed samples carry build counts separately. Collect changing counters on an instrumented repeat and check overhead. A blocking one-pixel readback is a separate synchronisation diagnostic. Keep submission, presentation and GPU time distinct. |

## Extract and run the historical copies

Use a fresh directory outside Git per build and trial. Copy this Markdown
file there as `webgl-crowd-replay.md` and run the Python extractor below.
Inspect all three files. They intercept local scripts and create disposable
test accounts. Use isolated saves and a local cache, with `OSRS_CACHE_2796`
and `PYTHON_RS_TEST_CACHE` pointing to the extracted 2796 directory.
Use the project's Playwright environment. The historical scripts use
port 8181 and a literal Linux Chromium 149 path. Adjust the external
copies for another known working executable.

Export the complete pinned checkout under this directory with `git archive`
or copy the exact candidate including new files. Verify the files and SHA.
Name the child `new` for Player Stage 4 or a later sorted build and `old`
only for Player Stage 3. The scripts select hooks by that basename.
Run sequentially from the parent as shown below, substituting `cd old`
for the Stage 3 case. Files append JSONL. Start fresh for each trial and
keep CPU-heavy work separate.

```python
from pathlib import Path
import re

source = Path("webgl-crowd-replay.md").read_text(encoding="utf-8")
parts = re.findall(r"^#### (run\.py|whole\.py|inject\.txt)\n\n\x60{3}(?:python|javascript)\n(.*?)^\x60{3}$", source, re.M | re.S)
assert sorted(name for name, _ in parts) == ["inject.txt", "run.py", "whole.py"]
for name, content in parts:
    with Path(name).open("x", encoding="utf-8") as out:
        out.write(content)
```

```bash
cd new
PYTHONPATH=. python -u ../run.py 1
PYTHONPATH=. python -u ../run.py 2
PYTHONPATH=. python -u ../whole.py 1
```

Discard `warm` rows. Use raw JSONL for the median and nearest-rank p95.
The quick console summary uses the upper middle sample.

| Sample | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Isolated | Preparation | Subsequent draw work | Total submission | Through readback | Builds |
| Whole scene | Selection and preparation | Player segment | Scene submission | Through readback | Selected models |

Times are milliseconds. Whole-scene columns 1–2 start at selection and
3–4 at scene draw entry. For both scripts subtract column 3 from 4 to
isolate the readback interval. Do not add overlapping spans.

<details>
<summary>Portable Chromium benchmark appendix · diagnostic use outside the repository</summary>

#### run.py

```python
import os,sys,asyncio,json,time,uuid,contextlib
from pathlib import Path
from playwright.async_api import async_playwright
from web import __main__ as web
root=Path('..')
kind=Path.cwd().name
port=8181
async def modify(route):
 r=await route.fetch()
 s=await r.text()
 if route.request.url.endswith('/scene.js'):
  start=s.index('const '+('renderPlayers = [local' if kind=='new' else 'playerModels = playerRenderer.preparePoses'))
  end=s.index('const npcTypeLoader = renderer.osrsClient.npcTypeLoader;',start)
  body=s[start:end].replace('const npcTexts =','const p1=performance.now(); const npcTexts =').replace('localTile','localTile2')
  s='import {cameraView as bcamera} from "./camera.js";\n'+s[:start]+(root/'inject.txt').read_text().replace('___BODY___',body)+s[start:]
  s=s.replace('playerIndices = playerFaceOrder(', 'const stamp=window.bCount?performance.now():0;playerIndices = playerFaceOrder(').replace('if (!playerIndices.length) return;', 'if(window.bCount){bCount.sorted++;bCount.sort+=performance.now()-stamp}if (!playerIndices.length) return;')
  s=s.replace('const grounding = actorGrounding(player, offset, halfSize);','if(window.bCount)bCount.drawn++;const grounding = actorGrounding(player, offset, halfSize);')
  s=s.replace('playerRenderer.update(local, players);','playerRenderer.update(local, window.job4?.roster?new Map(window.job4.roster.map(p=>[p.id,p])):players);')
 elif 'PlayerRenderer' in route.request.url:
  s=s.replace('const group = drawGroup(base, unanimated','if(window.bCount&&unanimated)bCount.saved++;const group = drawGroup(base, unanimated').replace('if (!group) {','if(window.bCount&&group)bCount.animated++; if (!group) {').replace('if (base) result.set(player, group ?', 'if(window.bCount&&group)bCount.animated++;if (base) result.set(player, group ?').replace('geometryCache.set(key, pose);','window.bMiss++;if(window.bCount)bCount.builds++;geometryCache.set(key, pose);')
  s=s.replace('getPerformancePolicy().unanimatedPlayerCount','200')
 await route.fulfill(response=r,body=s)
async def until(page,expr):
 async with asyncio.timeout(90):
  while not await page.evaluate(expr):await asyncio.sleep(.08)
async def main():
 task=asyncio.create_task(web.run(Path(os.environ['OSRS_CACHE_2796']),port,None))
 try:
  async with async_playwright() as pw:
   browser=await pw.chromium.launch(executable_path=os.path.expanduser('~/.cache/python-rs/chromium-149.0.0/chromium'),args=['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage'])
   page=await browser.new_page(viewport={'width':640,'height':480},reduced_motion='reduce')
   page.on('pageerror',lambda e: print('pageerror',str(e)[:300],flush=True))
   page.on('console',lambda e:print(e.text[:220],flush=True) if e.type in ('error','warning') else None)
   for mod in ['scene','PlayerRenderer']:await page.route('**/'+mod+'.js',modify)
   url='http://127.0.0.1:'+str(port)
   while True:
    if task.done():await task
    try:await page.request.get(url,fail_on_status_code=True,timeout=2000);break
    except Exception:await asyncio.sleep(.4)
   await page.goto(url)
   await page.locator('#play').click(timeout=90000)
   await page.locator('#username').fill('Crow'+uuid.uuid4().hex[:7])
   await page.locator('#password').fill(uuid.uuid4().hex[:12])
   await page.locator('[type=submit]').click()
   await page.wait_for_selector('#session:visible',timeout=120000)
   await until(page,'window.ready4===true')
   print('READY',kind,flush=True)
   await asyncio.sleep(1)
   tests=[('idle',1),('idle',25),('idle',100),('shared',100),('orbit',100),('walk',100),('ghost',100),('idle',200),('idle',201),('unique-walk',60),('unique-walk',100),('unique-walk-narrow',100)]
   if int(sys.argv[1])%2==0:tests=tests[::-1]
   for mode,n in [('warm',25)]+tests:
    await page.evaluate('([mode,n,warm,frames])=>{window.job4={mode,n,t:0,warm,frames,samples:[]}}',[mode,n,24 if mode!='warm' else 10,48 if mode!='warm' else 6])
    try:await until(page,'job4.done')
    except Exception:print(await page.evaluate('JSON.stringify([job4.t,job4.wait,job4.error])'));raise
    d=await page.evaluate('()=>{const {roster,...rest}=job4;return rest}')
    assert not d.get('error'),d.get('error')
    print(mode,n,d['stats'],[round(sorted(x)[len(x)//2],2) for x in zip(*d['samples'])],flush=True)
    with (root/(kind+sys.argv[1]+'.jsonl')).open('a') as f:f.write(json.dumps(d)+'\n')
   await browser.close()
 finally:
  task.cancel()
  with contextlib.suppress(asyncio.CancelledError):await task
asyncio.run(main())
```

#### whole.py

```python
import os,sys,asyncio,json,time,uuid,contextlib
from pathlib import Path
from playwright.async_api import async_playwright
from web import __main__ as web
root=Path('..')
kind=Path.cwd().name
port=8181
async def modify(route):
 r=await route.fetch()
 s=await r.text()
 if route.request.url.endswith('/scene.js'):
  s='import {cameraView as bcamera} from "./camera.js";\n'+s
  s=s.replace('playerRenderer.update(local, players);','playerRenderer.update(local, window.job4?.roster?new Map(window.job4.roster.map(p=>[p.id,p])):players);')
  s=s.replace('function draw(now, level) {','function draw(now, level) {const B=window.job4;const bm=B&&!B.done;const tDraw=performance.now();')
  s=s.replace('const eye = view.ray(0, 0).eye;', '''if(bm)view=bcamera({yaw:2.24,pitch:.94,distance:23},[localTile.x-baseX-31.5,TERRAIN_Y_ORIGIN+height/128+.75,localTile.z-baseZ-31.5],{width:640,height:480,scale:400});
        const eye = view.ray(0, 0).eye;''')
  s=s.replace('const visibleMaps = mapManager.collectRenderGridMapIds','''
        window.ready4=true;
        if(bm){
         const eq=[undefined,'1163,1007,1725,-1,1127,-1,-1,1079,-1,7462,11840,-1','-1,6570,6585,-1,1129,-1,-1,-1,-1,7462,-1,-1','-1,6570,6585,-1,11832,-1,-1,11834,-1,-1,11840,-1'];
         const w=Math.ceil(Math.sqrt(B.n));const mid=(w>>1)*w+(w>>1);
         B.roster??=Array.from({length:B.n},(_,i)=>({id:400+i,serverId:400+i,name:B.mode+'probe'+i,level,x:localTile.x+i%w-(w>>1),z:localTile.z+Math.floor(i/w)-(w>>1),equipment:eq[i%4],heading:-(i%8)*Math.PI/4})).filter((_,i)=>i!==mid);
         if(B.mode==='mixed')for(const p of B.roster){
           const i=p.id-400;
           p.design='0~0,10,18,26,33,36,42~'+[i%8,i>>3&7,i>>6,0,0].join(',');
           if(i%5===0){p.gait='walk';p.ends=Infinity;p.moveHeading=p.heading;}
          }
          nearbyPlayers.push(...B.roster);
        }
        const visibleMaps = mapManager.collectRenderGridMapIds''')
  s=s.replace('const selection = ensureActorTileSelectionForFrame(local, nearbyPlayers','const pStart=performance.now(); const selection = ensureActorTileSelectionForFrame(local, nearbyPlayers')
  s=s.replace('now, players.size + 1, local);','now, bm?B.n:players.size + 1, local);const pPrep=performance.now();')
  s=s.replace('const npcTypeLoader = renderer.osrsClient.npcTypeLoader;\n        for (const entry of visibleMaps)', 'const pDraw=performance.now(); const npcTypeLoader = renderer.osrsClient.npcTypeLoader;\n        for (const entry of visibleMaps)')
  s=s.replace('globalThis.sceneProbe?.draw(mapManager, squareReady, false,','''
        if(bm){
         const submitted=performance.now();
         gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));const fenced=performance.now();
         const error=gl.getError();if(error){B.done=true;B.error='GL'+error}
         if(playerModels.size===visiblePlayers.length+1 && squareReady && (B.mode!=='mixed'||Array.from(playerModels.values()).every(x=>(x.appearance??'').includes('~')||x===playerModels.get(local)))){
          B.stats={n:playerModels.size,w:canvas.width,h:canvas.height,x:localTile.x,z:localTile.z,masked:!!renderer.worldImageMasked};
          if(B.t++>=B.warm)B.samples.push([pPrep-pStart,pDraw-pStart,submitted-tDraw,fenced-tDraw,playerModels.size]);
          if(B.samples.length>=B.frames)B.done=true;
         }
         scheduleDraw();
        }
        globalThis.sceneProbe?.draw(mapManager, squareReady, false,''')
  assert all(i in s for i in ['const pDraw=','const pPrep=','const pStart=','window.ready4=true'])
 elif 'PlayerRenderer' in route.request.url:
  s=s.replace('getPerformancePolicy().unanimatedPlayerCount','200').replace('getPerformancePolicy().maxPlayersPerMap','Infinity')
 await route.fulfill(response=r,body=s)
async def until(page,expr):
 async with asyncio.timeout(90):
  while not await page.evaluate(expr):await asyncio.sleep(.08)
async def main():
 task=asyncio.create_task(web.run(Path(os.environ['OSRS_CACHE_2796']),port,None))
 try:
  async with async_playwright() as pw:
   browser=await pw.chromium.launch(executable_path=os.path.expanduser('~/.cache/python-rs/chromium-149.0.0/chromium'),args=['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage'])
   page=await browser.new_page(viewport={'width':640,'height':480},reduced_motion='reduce')
   page.on('pageerror',lambda e: print('pageerror',str(e)[:300],flush=True))
   page.on('console',lambda e:print(e.text[:220],flush=True) if e.type in ('error','warning') else None)
   for mod in ['scene','PlayerRenderer']:await page.route('**/'+mod+'.js',modify)
   url='http://127.0.0.1:'+str(port)
   while True:
    if task.done():await task
    try:await page.request.get(url,fail_on_status_code=True,timeout=2000);break
    except Exception:await asyncio.sleep(.4)
   await page.goto(url)
   await page.locator('#play').click(timeout=90000)
   await page.locator('#username').fill('Crow'+uuid.uuid4().hex[:7])
   await page.locator('#password').fill(uuid.uuid4().hex[:12])
   await page.locator('[type=submit]').click()
   await page.wait_for_selector('#session:visible',timeout=120000)
   await until(page,'window.ready4===true')
   print('READY',kind,flush=True)
   await asyncio.sleep(1)
   tests=[('full',1),('full',25),('full',100),('full',200),('mixed',100),('full',100),('full',25),('full',1)]
   for mode,n in [('warm',25)]+tests:
    await page.evaluate('([mode,n,warm,frames])=>{window.job4={mode,n,t:0,warm,frames,samples:[]}}',[mode,n,(20 if mode=='mixed' else 6) if mode!='warm' else 16,(40 if mode=='mixed' else 20) if mode!='warm' else 4])
    try:await until(page,'job4.done')
    except Exception:print(await page.evaluate('JSON.stringify([job4.t,job4.wait,job4.error])'));raise
    d=await page.evaluate('()=>{const {roster,...rest}=job4;return rest}')
    assert not d.get('error'),d.get('error')
    print(mode,n,d['stats'],[round(sorted(x)[len(x)//2],2) for x in zip(*d['samples'])],flush=True)
    with (root/(kind+'scene'+sys.argv[1]+'.jsonl')).open('a') as f:f.write(json.dumps(d)+'\n')
   await browser.close()
 finally:
  task.cancel()
  with contextlib.suppress(asyncio.CancelledError):await task
asyncio.run(main())
```

#### inject.txt

```javascript
window.ready4 = true;
if (window.job4 && !window.job4.done){
 const J=window.job4;
 try {
 const runBatch=()=>{
 const now=J.t*20+1e6;
 const eq=[undefined,'1163,1007,1725,-1,1127,-1,-1,1079,-1,7462,11840,-1','-1,6570,6585,-1,1129,-1,-1,-1,-1,7462,-1,-1','-1,6570,6585,-1,11832,-1,-1,11834,-1,-1,11840,-1','6109,6111,-1,-1,6107,-1,-1,6108,-1,6110,6106,-1'];
 const t=J.t, w=Math.ceil(Math.sqrt(J.n)), walk=J.mode.includes('walk');
 const roster=J.roster??=Array.from({length:J.n},(_,i)=>{
 let dx=i%w-(w>>1),dz=Math.floor(i/w)-(w>>1);let heading=-(i%8)*Math.PI/4;
 const unique=J.mode.includes('unique'), shared=J.mode==='shared',ghost=J.mode==='ghost';
 return {id:i+2010,name:J.mode+'-'+J.n+'-'+i,level,x:localTile.x+dx,z:localTile.z+dz,heading,moveHeading:heading,
 equipment:eq[unique?3:shared?0:ghost?4:i%4],design:unique?'0~0,10,18,26,33,36,42~'+[i%8,i>>3&7,i>>6,0,0].join(','):undefined,
 ends:walk?Infinity:0,turnEnds:0,gait:walk?'walk':'idle'};
 });
 const local=roster[0],localTile2={x:local.x,z:local.z};
 const all=roster.map(p=>playerRenderer.resolveRenderableAppearance(p));
 if(all.some(b=>!b?.models)) {J.wait=all.filter(x=>!x?.models).length;return false}
 J.wait=0;
 if(!J.ready){
 const first=playerRenderer.preparePoses(roster,now,roster.length,local).get(local);
 playerRenderer.endFrame();
 if(!first||(first.models&&first.poseRow===undefined)){J.wait='anim';return false}
 J.ready=true;
 }
 const localDeck=undefined;
 const cam=bcamera({yaw:2.24+(J.mode==='orbit'?t*.013:0),pitch:.94,distance:J.mode.includes('narrow')?5:23},
 [localTile.x-baseX-31.5,groundY(localTile.x,localTile.z,0,level)+.75,localTile.z-baseZ-31.5],{width:640,height:480,scale:400});
 view=cam; const tmpFr=new Frustum();tmpFr.setPlanes(view.matrix);const planes=tmpFr.planes;
 gl.uniformMatrix4fv(projectionUniform,false,view.projectionMatrix);gl.uniformMatrix4fv(viewUniform,false,view.viewMatrix);
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const translucentDraws=[];
 const visiblePlayers=roster.slice(1),players={size:visiblePlayers.length};
 const b={calls:0,verts:0,idx:0,ebo:0,vbo:0,tex:0,sort:0,sorted:0,groups:0,builds:0,animated:0,rest:0,poseRow:0,saved:0,drawn:0};
 const count=J.t===J.warm-1;
 if(count)window.bCount=b;
 window.bMiss=0;const start=performance.now();
 ___BODY___
 if(translucentDraws.length){
 translucentDraws.sort((a,b)=>b.depth-a.depth);gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
 for (const cmd of translucentDraws){bindWorldEntity(cmd.worldViewId);gl.depthMask(!!cmd.writeDepth);cmd.draw();gl.depthMask(true)}gl.disable(gl.BLEND)}
 playerRenderer.endFrame();
 const submitted=performance.now();
 gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pix);
 const wait=performance.now();
 window.bCount=null;
 const err=gl.getError();if(err)throw Error('GL '+err);
 if(count){
 b.models=playerModels.size;b.distinct=new Set(playerModels.values()).size;
 for(const x of playerModels.values()){if(x.poseRow!==undefined)b.poseRow++;if(x.models)b.rest++}
 b.alpha=translucentDraws.length;
 J.stats=b;
 const rgba=new Uint8Array(640*480*4);gl.readPixels(0,0,640,480,gl.RGBA,gl.UNSIGNED_BYTE,rgba);let n=0;
 for(let j=3;j<rgba.length;j+=4)if(rgba[j])n++;b.covered=n;
 }
 if(t>=J.warm)J.samples.push([p1-start,submitted-p1,submitted-start,wait-start,window.bMiss]);
 J.t++;J.done=J.samples.length>=J.frames;
 return true;
 };
 const saved=view,viewport0=gl.getParameter(gl.VIEWPORT),fb=gl.getParameter(gl.FRAMEBUFFER_BINDING),clr=gl.getParameter(gl.COLOR_CLEAR_VALUE),pix=new Uint8Array(4);
 if(!window.bfbo){
 window.bfbo=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,bfbo);
 for(const [fmt,att] of [[gl.RGBA8,gl.COLOR_ATTACHMENT0],[gl.DEPTH_COMPONENT24,gl.DEPTH_ATTACHMENT]]){
 let r=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,r);gl.renderbufferStorage(gl.RENDERBUFFER,fmt,640,480);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,att,gl.RENDERBUFFER,r)}
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('FBO');
 const wrap=(key,fn)=>{const orig=gl[key].bind(gl);gl[key]=function(...args){if(window.bCount)fn(window.bCount,...args);return orig(...args)}};
 wrap('drawElements',(b,t,n)=>{b.calls++;b.verts+=n});
 wrap('drawArrays',(b,t,s,n)=>{b.calls++;b.verts+=n});
 wrap('drawArraysInstanced',(b,t,s,n,c)=>{b.calls++;b.verts+=n*c});
 wrap('bufferData',(b,type,arr)=>{if(type===gl.ELEMENT_ARRAY_BUFFER){b.ebo+=arr.byteLength;b.idx++}else b.vbo+=arr.byteLength??arr});
 wrap('texSubImage2D',(b,...a)=>{b.tex+=a.at(-1).byteLength});
 }
 gl.bindFramebuffer(gl.FRAMEBUFFER,bfbo);gl.viewport(0,0,640,480);gl.clearColor(0,0,0,0);
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pix);
 for(let k=0;k<12&&!J.done;k++){if(!runBatch())break}
 view=saved;gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.viewport(...viewport0);gl.clearColor(...clr);
 gl.uniformMatrix4fv(projectionUniform,false,view.projectionMatrix);gl.uniformMatrix4fv(viewUniform,false,view.viewMatrix);
 if(!J.done)scheduleDraw();
 } catch(e){J.error=String(e)+e.stack;J.done=true}
}
```

</details>
