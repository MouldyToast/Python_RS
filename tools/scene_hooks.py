"""Observe the two controlled renderer callback orders on loopback responses only."""

from urllib.parse import urlsplit


def hook(base, case, target, group=None):
    mode = case if case in ('before', 'running', 'prepare', 'natural') else 'after'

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
        if group == "transitions":
            s = s.replace("\r\n", "\n")
        if p == '/game/OsrsClient.js':
            s = """
window.mode='%s';window.want=%d;window.ev=[];
window.note=(...args)=>{ev.push([Math.round(performance.now()),...args])};
window.state0=(q)=>q?[q.locRevision,q.reloadVersion,Array.from(q.getLocIdsAtLocal(0,22,18)),Array.from(q.getLocTypeRotsAtLocal(0,22,18)),q.getCollisionFlag(0,22,18)]:null;
window.key0='50,50';
""" % (mode, target) + s
            if group == "transitions":
                insert('this.worldRenderer?.onLocAddChange(locId, tile, level, shape, rotation);',
                       "note('add',locId,tile.x,tile.y,level,shape,rotation,opFlags);")
                insert('this.worldRenderer?.onLocDel(tile, level, shape, rotation);',
                       "note('del',tile.x,tile.y,level,shape,rotation);")
            if group == "paving":
                insert('this.worldRenderer?.onLocAddChange(locId, tile, level, shape, rotation);',
                       "if(tile.x===3169&&tile.y===3487)note('pavingAdd',locId,shape,rotation,opFlags);")
                insert('this.worldRenderer?.onLocDel(tile, level, shape, rotation);',
                       "if(tile.x===3169&&tile.y===3487)note('pavingDelete',shape,rotation);")
            if mode == "natural":
                insert('this.worldRenderer?.onLocAddChange(locId, tile, level, shape, rotation);',
                       "if(tile.x===3222&&tile.y===3218)note('decoded',locId,shape,rotation,opFlags,!!this.worldRenderer?.mapManager);")
            else:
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

            if mode != "natural":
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
            if group == "paving":
                insert('t.key.startsWith("5249,22,18,")',
                       '/^(5249|49927),33,31,/.test(t.key)', replace=True)
            if group == "transitions":
                from tools.scene_transitions import FIRST_PICK
                insert("window.last0=String(info);", FIRST_PICK, before=False)
                insert("const q0=terrain.get(key0);", """
                    if (squareReady && !renderer.worldImageMasked) {
                        window.auditPosition=[position.x,position.z,level];
                    }
                """)
                insert('if (mesh.x === 3200 && mesh.z === 3200)',
                       'if ([mesh.x>>6,mesh.z>>6].join(",")===key0)', replace=True)
            if group == "reconnect":
                insert("await worker.initCache(animationIndices,", """
                    note("reinit", worker === window.firstPool, worker.worldMapEpoch);
                """)
                insert("client.worldMap.setVars(sceneryVars);", 'note("rebound", worker.worldMapEpoch);')
                insert("window.R=renderer;", "window.firstPool ??= worker;")
                # Keep serials unique across both scenes in the same document.
                insert("window.sums=[];", "window.sums ??= [];", replace=True)
            if group == "picking":
                # The timer's closing marker spans two lines in the raw scene.js response.
                s = s.replace("\r\n", "\n")
                # Time only the consumed click's world pass. Never wait on GL or overlap queries.
                insert("function draw(now, level) {", """
                    const timer = gl.getExtension("EXT_disjoint_timer_query_webgl2");
                    let pendingTimer;
                    function readTimer(trace, deadline) {
                        const q = pendingTimer;
                        if (gl.isContextLost()) trace.gpu = "lost";
                        else if (gl.getParameter(timer.GPU_DISJOINT_EXT)) trace.gpu = "disjoint";
                        else if (gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE))
                            trace.gpu = {ns:gl.getQueryParameter(q, gl.QUERY_RESULT)};
                        else if (performance.now() < deadline) {
                            setTimeout(() => readTimer(trace, deadline), 16);
                            return;
                        } else trace.gpu = "timeout";
                        gl.deleteQuery(q);
                        pendingTimer = undefined;
                    }
                """)
                insert("checkFrameInteractions(renderer);", """
                    const trial = window.traceClick?.consume?.frame === frameNumber ? window.traceClick : null;
                    if (trial) {
                        trial.gpu = "unsupported";
                        if (timer) {
                            if (pendingTimer || gl.getQuery(timer.TIME_ELAPSED_EXT, gl.CURRENT_QUERY)) trial.gpu = "busy";
                            else if (gl.getParameter(timer.GPU_DISJOINT_EXT)) trial.gpu = "disjoint";
                            else if ((pendingTimer = gl.createQuery())) {
                                trial.gpu = "pending";
                                gl.beginQuery(timer.TIME_ELAPSED_EXT, pendingTimer);
                            }
                        }
                    }
                """, before=False)
                insert("gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, first);", """
                    if (trial && square === terrain.get(key0) && track.key.startsWith("5249,22,18,"))
                        trial.fireDraw = [square.auditSerial,index,first,count];
                """, before=False)
                insert("drawActor(player, now, model, offset, undefined, translucentDraws, grounding);", """
                    if (trial && player === local) trial.localPose = [at.x,at.z,player.level];
                """, before=False)
                insert("combatOverlay.flush(program, output.width, output.height);\n        });", """
                    if (trial?.gpu === "pending") {
                        gl.endQuery(timer.TIME_ELAPSED_EXT);
                        setTimeout(() => readTimer(trial, performance.now() + 400), 0);
                    }
                """, before=False)
                insert("const info=[q0.auditSerial", """
                    window.lastDraw = [frameNumber, q0.auditSerial, q0.locRevision, a0?.frame, performance.now()];
                    if (window.traceClick?.consume && !traceClick.draw) traceClick.draw = lastDraw;
                """)
            if group == "items":
                insert("gl.uniform3f(offsetUniform, offsetX, ground, offsetZ);", """
                    if (stack.itemId === 1511 && rawPlane === 1) {
                        window.logDraws ??= {};
                        window.logDraws[stack.id] = {frame:frameNumber, serial:square.auditSerial,
                            x, y, plane, surface, ground, opaque:mesh.opaqueEnd, count:mesh.count};
                    }
                """)
        elif group == "reconnect" and p == "/render/render/interact/check.js":
            insert("let hits;", """
                const atClick = host.mapManager.terrain.get(key0);
                note("consume", frameNumber, atClick?.auditSerial, atClick?.locRevision,
                    click.clientX, click.clientY, tile?.x, tile?.y);
            """)
            insert("if (entry) menuAction(entry, click, click.ctrlKey);", """
                note("default", frameNumber, host.mapManager.terrain.get(key0)?.auditSerial,
                    entry?.option, entry?.targetId, entry?.tile?.x, entry?.tile?.y);
            """)
        elif group == "picking" and p == "/render/render/interact/check.js":
            insert("let hits;", """
                const audit = window.traceClick;
                if (audit) {
                    const square = host.mapManager.terrain.get(key0);
                    audit.consume = {t:performance.now(), frame:frameNumber, previous:window.lastDraw,
                        serial:square?.auditSerial, revision:square?.locRevision, plane:host.getPlayerRawPlane(),
                        point:[click.clientX, click.clientY], picked:click.picked,
                        ray:[...ray.eye, ...ray.direction, ray.focalPx, ray.near, ray.far]};
                    window.selectingFire = audit;
                }
            """)
            insert("if (!isCurrent() || host.pendingInteractionClick !== click) return;", """
                if (audit) {
                    audit.resolved = performance.now();
                    audit.current = isCurrent() && host.pendingInteractionClick === click;
                    audit.hits = hits.map(h=>[h.interactId,h.tileX,h.tileY,h.locLevel,h.t]);
                }
            """)
            insert("if (host.pendingInteractionClick === click) host.pendingInteractionClick = undefined;",
                   "if (window.selectingFire === audit) window.selectingFire = undefined;")
            insert("if (click.picked ||", """
                if (audit) audit.entries = entries.map(e=>[e.option,e.targetId,e.tile?.x,e.tile?.y]);
            """)
            insert("host.openWorldMenu(client.clientPlugins?.transformMenuEntries(rows, context) ?? rows, click);",
                   "if (audit) audit.opened = performance.now();", before=False)
        elif group == "picking" and p == "/game/scene/SceneRaycaster.js":
            # Candidate selection is synchronous. Release the marker before mesh promises yield to hover.
            insert("const locHits = await Promise.all", "window.selectingFire = undefined;")
            insert("const cache = contour?.meshes ?? this.locModelMeshCache;", """
                if (window.selectingFire && locType.id === 5249)
                    selectingFire.pose = [seqId, seqFrame, modelType, modelRotation];
            """)
        elif group == "reconnect" and p == "/game/OsrsClientApp.js":
            insert('sceneFailure = `Could not prepare the world.', 'note("sceneFailure", error.message);')
            insert('if (connection !== socket) return;', 'note("closed", sceneFailure);', before=False)
        elif p == '/render/render/locs2.js':
            insert('const manager = host.mapManager;',"""if(key===key0)note('schedule',request.group,host.locMapRevisions.get(key),request.revision,!!host.mapManager,host.mapManager?.terrain.has(key));""")
            insert('const batch = new Map(pending);',"""if(pending.has(key0))note('flush',!!manager,!!host.beginLocReloadBatch);""")
        elif p == '/render/render/streaming2.js':
            insert('const built = ordinary ?',"""if(key===key0){note('build',job?.batchId,version,revision,partial,input?.locUpdates,input?.npcTypes?.length,input?.pendingChange)}""")
            insert('data = await built;',"""if(key===key0)note('built',job?.batchId,version,current(),data?.reads?.length);""",False)
            insert('if (!installed) globalThis.sceneProbe?.upload(data, "discard");',"""if(key===key0&&!installed)note('discard',job?.batchId,version);""")
            insert('if (current()) throw error;',"""if(key===key0)note('error',version,error.message);""")
        elif p == '/render/render/map.js':
            if group == "transitions":
                hashes = """
                  const digest=m=>m && Promise.all([m.vertices,m.indices,m.faceBias,m.modelTextureData]
                      .map(v=>v == null ? null : sig(v)));
                  sums.push(Promise.all([digest(data.nativeScenery),digest(data.doors?.nativeScenery),
                      sig(square.heightMapTextureData)]));"""
            else:
                hashes = """
                  const mesh=data.nativeScenery;
                  sums.push(Promise.all([mesh.vertices,mesh.indices,mesh.faceBias,mesh.modelTextureData].map(sig)));"""
            insert('mapManager.addMap(key, square, scene, byteDelta);',"""if(key===key0){square.auditSerial=sums.length+1;note('install',state0(square),partial,square.selectorReads?.length,!!data.minimapTerrain,!!data.minimapLayers,window.frameNumber,square.auditSerial);
              const sig=async v=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',v))).map(n=>n.toString(16).padStart(2,'0')).join('');
            """ + hashes + "}", False)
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
