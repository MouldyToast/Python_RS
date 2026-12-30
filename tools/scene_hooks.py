"""Observe the two controlled renderer callback orders on loopback responses only."""

from urllib.parse import urlsplit


def hook(base, case, target):
    mode = case if case in ('before', 'running', 'prepare') else 'after'

    def serve(connection, request, *args):
        r = base(connection, request, *args)
        p = urlsplit(request.path).path
        if r is None or r.status_code != 200 or not p.endswith('.js'):
            return r

        def insert(marker, code, before=True, replace=False):
            nonlocal s
            if s.count(marker) != 1:
                raise ValueError(f"Scene probe marker changed in {p}: {marker}")
            if replace:
                s = s.replace(marker, code)
            else:
                s = s.replace(marker, code + marker if before else marker + code)

        s = r.body.decode()
        if p == '/game/OsrsClient.js':
            s = """
window.mode='%s';window.want=%d;window.ev=[];
window.note=(...args)=>{ev.push([Math.round(performance.now()),...args])};
window.state0=(q)=>q?[q.locRevision,q.reloadVersion,Array.from(q.getLocIdsAtLocal(0,22,18)),Array.from(q.getLocTypeRotsAtLocal(0,22,18)),q.getCollisionFlag(0,22,18)]:null;
window.key0='50,50';
""" % (mode, target) + s
            insert('this.worldRenderer?.onLocAddChange(locId, tile, level, shape, rotation);',"""
            if(tile.x===3222&&tile.y===3218){
              note('decoded',locId,shape,rotation,opFlags,!!this.worldRenderer?.mapManager);
              if(!window.attached && locId===want){
                 window.replay=()=>{note('deliver',!!this.worldRenderer?.mapManager);this.worldRenderer.onLocAddChange(locId,tile,level,shape,rotation)};return;
              }
            }
            """)
            insert('this.worldRenderer?.onLocDel(tile, level, shape, rotation);',"if(tile.x===3222&&tile.y===3218)note('decodedDel',shape,rotation);")
            insert('this.worldRenderer?.clearLocUpdates(zone);',"if(zone.x>>3===402&&zone.y>>3===402)note('reset',zone);")
        elif p == '/scene.js':
            insert('const { terrain, recentSquares } = mapManager;',"""
            window.newer=()=>{if(window.second)return;window.second=true;note("inject",mode);renderer.osrsClient.onLocAddChange(1187,{x:3222,y:3218},0,10,2,31)};
            """)
            insert('releaseMesh: (mesh, replacement) => mesh.delete(replacement),', """
                releaseMesh: (mesh, replacement) => {
                    if (mesh.x === 3200 && mesh.z === 3200) note("release", mesh.locRevision, !!replacement);
                    mesh.delete(replacement);
                },
            """, replace=True)
            insert('const frameHost = {renderer, draw, clearMaps,',"""window.sums=[];""")
            insert('const frameDistance = updateMapStreaming(', """window.frameNumber=(window.frameNumber??0)+1;""")
            insert('const {cullTile, renderDistance, lodDistance} = prepareWorldFrame',"""if(!window.cfg){window.cfg=true;note("cfg",devicePixelRatio,gl.drawingBufferWidth,gl.drawingBufferHeight,renderer.textureFramebuffer?.samples,worker.size)}""")

            insert('return drawScene(renderer,',"        if(want){for(let i=0;i<300&&!window.replay;i++)await new Promise(r=>setTimeout(r,10));}")
            insert('renderer.setMapManager(mapManager, scheduleDraw, npcCandidates, playerCandidates);',"""
            window.R=renderer;window.M=mapManager;
            note('setup',position.x,position.z,worker.size,smoothTerrain,drawBackend.supportsMultiDraw,renderer.getRequestedMsaaSamples(),gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER));

            if(mode==='before')window.replay?.();
            note('attach',!!window.replay);
            """)
            insert('renderer.setMapManager(mapManager, scheduleDraw, npcCandidates, playerCandidates);',"""
            window.attached=true;if(['after','prepare','running'].includes(mode))window.replay?.();
            """,False)
            insert('globalThis.sceneProbe?.draw(mapManager, squareReady, false,',"""
            const q0=terrain.get(key0);
            if(squareReady&&!renderer.worldImageMasked&&q0&&mapManager.visibleMaps.includes(q0)){
               const a0=q0.sceneryAnimations.find(t=>t.key.startsWith("5249,22,18,"));
               const info=[q0.auditSerial,q0.locRevision,q0.reloadVersion,a0?.frame];
               if(String(info)!==window.last0){window.last0=String(info);note('draw',state0(q0),a0?.frame,renderDistance,lodDistance,players.size,npcs.size,window.frameNumber,q0.auditSerial)}
            }
            """)
        elif p == '/render/render/locs2.js':
            insert('const manager = host.mapManager;',"""if(key===key0)note('schedule',request.group,host.locMapRevisions.get(key),request.revision,!!host.mapManager,host.mapManager?.terrain.has(key));""")
            insert('const batch = new Map(pending);',"""if(pending.has(key0))note('flush',!!manager,!!host.beginLocReloadBatch);""")
        elif p == '/render/render/streaming2.js':
            insert('const built = ordinary ?',"""if(key===key0){note('build',job?.batchId,version,revision,partial,input?.locUpdates,input?.npcTypes?.length,input?.pendingChange)}""")
            insert('data = await built;',"""if(key===key0)note('built',job?.batchId,version,current(),data?.reads?.length);""",False)
            insert('if (!installed) globalThis.sceneProbe?.upload(data, "discard");',"""if(key===key0&&!installed)note('discard',job?.batchId,version);""")
            insert('if (current()) throw error;',"""if(key===key0)note('error',version,error.message);""")
        elif p == '/render/render/map.js':
            insert('mapManager.addMap(key, square, scene, byteDelta);',"""if(key===key0){square.auditSerial=sums.length+1;note('install',state0(square),partial,square.selectorReads?.length,!!data.minimapTerrain,!!data.minimapLayers,window.frameNumber,square.auditSerial);
              const sig=async v=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',v))).map(n=>n.toString(16).padStart(2,'0')).join('');
              const mesh=data.nativeScenery;
              sums.push(Promise.all([mesh.vertices,mesh.indices,mesh.faceBias,mesh.modelTextureData].map(sig)));
            }""",False)
            insert('uploadHost.mapsToLoad.push(ready);',"""if(key===key0)note('tagged',id);""")
        elif p == '/render/render/streaming.js':
            insert('export function discardQueuedMap(next) {', '''if(next.mapId===12850)note("cancelPrepared",WebGLMapSquare.pendingGeometry.get(next.data)?.buffers.size);''',False)

            insert('if (!manager.client?.worldRenderer?.pendingLocUpdates?.has(key)',"""if(key===key0){note('prepare');if(mode==='prepare'&&!window.second)queueMicrotask(()=>newer());}""")
        elif p == '/game/worker/RenderDataWorkerPool.js':
            insert('const pending = new Map();',"""const wid=window.wid0=(window.wid0??0)+1, ids=new Set();""")
            insert('worker.postMessage({ id, operation, payload });', """
                if (payload?.loader === 'map' && String(payload.input.square) === key0) {
                    note('send', wid, id);
                    ids.add(id);
                    if (mode === 'running' && !window.second) setTimeout(() => newer(), 25);
                    // Let the caller register its pending request before the simulated failure.
                    if (window.failNextMap) {
                        window.failNextMap = false;
                        queueMicrotask(() => {
                            note('injectedLoss', wid, id);
                            worker.dispatchEvent(new ErrorEvent('error', {message:'controlled worker failure'}));
                        });
                    }
                }
            """)
            insert('worker.postMessage({ id, operation: "cancelLoad" });',"""if(ids.has(id))note('abort',wid,id);""")
            insert('const request = pending.get(id);',"""if(ids.has(id))note('reply',wid,id,!!error,pending.get(id)?.cancelled);""")
        else:
            return r
        r.body = s.encode()
        del r.headers["Content-Length"]
        r.headers["Content-Length"] = str(len(r.body))
        return r

    return serve
