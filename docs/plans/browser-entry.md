# Revision 243 browser entry roadmap

**Investigation open. No implementation started or authorized here.**
Use the [comparison and inventory](../reference/browser-entry.md#discrepancy-inventory)
with its [direct and bytecode controls](../evidence/browser-entry.md).
This plan owns cross-boundary startup, title, authentication presentation
and entry decisions. It does not supersede [scene](webgl-scene.md),
[interface](webgl-interfaces.md), [social](browser-social.md) or
[cache reader](cache-readers.md) responsibilities. Where work belongs to
one of those owners, this plan checks the integration after that owner's
decision. Keep their prerequisites and order. No benchmark work or changes
to other plans.

## Current checkpoint

**I1 — establish the last successful first-entry boundary.** Start with
[WelcomeLoginTests.test_live_login_play_escape_and_bypasses](../../tests/test_web_welcome_login.py)
in full. Follow first login through [handleGameMessage, showPosition,
enterWhenReady and updateWidgetsOverlay](../../web/game/OsrsClientApp.js).
Compare E6–E9, especially Client.processTopLevelMapLoader (`er.du`),
Client.applyCompletedMapLoader (`client.dh`) and the first
Client.doNetworkCycle (`client.jh`). Failures occurred both before
visible presentation and after LOGGED_IN during verify_side_frame. Separate
those observations before attributing a cause. A page crash
does not identify a missing model, network failure or renderer defect.

- [ ] I1. Run the unchanged four-login control with packed 2796 and working Chromium. Inspect reported logs, state and available screenshot. Separate first and seeded Play, Escape, mobile bypass, failure and second-account runs. Locate the last proven socket, worker, grid, upload, actor, interface, draw and input events. Record the first unsupported inference. If the host fails again, retain the failure and isolate environment versus application using another supported environment when available. Do not relax a timeout or switch the renderer to obtain a pass.
- [ ] I2. Complete native title and selector replay. Begin at TitleScreenRenderer.drawTitle (`qx.ar`), then Login.loginScreen (`ex.ab`), response dispatcher (`bx.az`), selector (`wf.sv/iw/ac`) and World.setWorld (`pp.aa`). Resolve all inbound callers of indices including 5, each message, focus, paste and clearing rule, per-link and button bounds, animation and sound, population eligibility, filters, last page, persistence, world flags and beta. Compare actual screenshots and boundary clicks at fixed and resized dimensions with the same packed assets. Separate inaccessible service paths and local-only controls.
- [ ] I3. Close remaining startup and authentication evidence. Begin at Client.runLoadingStages (`an.av`) and Client.doCycleLogin (`client.ie`). Record archive creation flags, exact title and font sets, fallback and worker error graph, checksum order and success/retry branches by descriptor. Replay ordinary, partial and failed packets with existing fixtures. Check preference, Varc and login script reads, listener lifetime, login_ready, server admission and cancellation in both clients. Keep secrets out of evidence.
- [ ] I4. Resolve B1–B4 and U1–U2. Start at RuneLiteMapLoader.load (`rl4.rg`) and [buildCompletedSquare](../../web/game/worker/RenderDataWorker.js). Follow required, absent and optional input through placement, bridges, collision, occlusion, heights, lighting, item piles, viewport projection, NPC/player pose, minimap, GL upload, swap, draw and click. Compare actual GPU callbacks and modal versus replacement-root images. Exercise disconnected and late callbacks, changed destination, plane, instance and stale actor input. Confirm which work can continue behind Welcome.
- [ ] I5. Finish ownership and coverage review from Client.logOut (`iy.ay`), GameEngine.kill (`uu.ahq`), closeSession and [loadScene](../../web/scene.js). Trace every retained repository, binding, promise, worker error, subscriber, image, GPU object and alternate entry on repeat, account change, context loss, teardown and supported transfer. Search aliases and non-page consumers before declaring anything dead. Resolve or explicitly bound each open case, update the inventory and seek implementation authority only after review.

Only I1 is current. Subsequent investigation checkpoints are ordered.
Keep a failed dependent check open. Other independent documentation checks
may proceed without dismissing that failure. At each stop publish verified
documentation, replace this working map with the next exact open check,
and preserve unresolved evidence. No code changes in I1–I5.

## Implementation sequence

**Proposed, conditional on evidence and a separate request.** Each row
defines one stop. A row with several independently verifiable changes needs
a separate full review, test, commit and remote verification for each
responsibility, keeping later work closed. Start each row with the first
file and symbol in its scope. Paths in the table are relative to
[web/](../../web/) except paths prefixed by `repo/`. E-numbers refer to the
[evidence table](../evidence/browser-entry.md#control-flow-checks). Read the
corresponding [chronology](../reference/browser-entry.md) for member names
and API boundaries. The cumulative controls below apply to **every** row.

| Stage and prerequisites | Scope, primary production owners and reference | Change and removal boundary | Risk, decisive controls and explicit stop |
|---|---|---|---|
| S1 · I1–I5 resolved for implementation, working entry control | T1. game/login/LoginRenderer.js createLoginRenderer, game/OsrsClientApp.js returnToStart. Login.loginScreen (`ex.ab`) E4 | Route unhandled title Enter through the existing Existing User action. Route form Escape through Back. Preserve focused buttons, form submit, connecting cancellation, text composition and assistive input. Replace only overlapping key/click branches. | Prevent duplicate socket, accidental creation, lost focus and retained password. Test keys from each focus, repeated press, Back, storage denied, failed attempt, cancel and retry. Inspect focus ring and panel in a real browser. Stop after one action per input and no credential regression. |
| S2 · S1 | A1,A2,A8. game/OsrsClientApp.js prepareClient, game/OsrsClient.js initCache/runPhasedLoading, game/state/GameStateMachine.js, style.css. E1–3 GameEngine.run (`uu.run`), Client.runLoadingStages (`an.av`) | Expose the earliest valid loading surface and truthful phase completion. Separate progress from eligibility. Give each failed operation one cleanup owner. Retire hidden initial progress, redundant termination or artificial yields only when replacement covers first paint and failure. | Cold, restored and failed manifest, delayed worker, missing art, invalid GL and tab suspension. Confirm readable progress, error, no stuck requests, double listeners or premature form. Stop before moving asset work. |
| S3 · S2 and valid cache-generation controls | A3,A4,A5,A6,A7,A9. game/Caches.js loadCacheFilesAuto, game/OsrsClient.js initWorkerCache/prepareCache, game/worldMap/WorldMapController.js, rs/map/WorldMapArea.js, render/render/init/cache.js, render/HeadingIndicators.js. E2–3 Archive.load (`vv.rd`), WorldView (`df`), RenderOverview.initialize (`xg.ao`) | Decide eager ranges, overview work, mandatory fonts/config, model/heading availability, brightness and safe coordinate-free preparation separately. Retain worker overlap, generation checks, fallback, gesture unlock and empty-view semantics. Remove only displaced waits, duplicate reads and unused placeholders with proved consumers migrated. | Missing metadata 23, missing 5/7, denied storage, version flip, early map open, first texture, heading, camera and minimap. Verify no unknown spawn decode, incorrect colours or lost requests on abort. Stop at first-use equivalence. Leave scene-owned binding changes to 3A. |
| S4 · S3 and I2 art/input evidence | T2,T3,T4. game/login/renderer/constants.js, assets.js, render/titleScene.js, flames.js, game/login/LoginRenderer.js, LoginState.js, index.html, style.css. E4 Login.initializeLoginScreen (`gu.al`), TitleScreenRenderer.drawTitle (`qx.ar`) | Restore supported logo and conventional geometry, hit tests, radio states, clipping, cursor, remember/hide and audio preference. Preserve responsive, reduced-motion, password manager and storage fallbacks. Remove dead CSS and displaced geometry/feature switches in the owning change. | Compare 765×503 and resized screenshots, button edge ±1, long name, paste, masking, sound on gesture, denied storage, return, account change. Never expose a hidden name on connection. Stop before adding response screens. |
| S5 · S4 and verified local response set | T5,T6,L1. network/serverConnection/login.js sendLogin, game/OsrsClientApp.js startLogin/closeSession, game/login/LoginRenderer.js. Compare repo/net/browser_server.py authenticate, repo/net/game_login.py and repo/net/native_client_r243.py. E4/E6 response dispatcher (`bx.az`), Client.doCycleLogin (`client.ie`) | Represent supported response and retry states, preserve local creation, bridge, native wire, hints and validation. Use one failure path per attempt. Retire displaced generic handling only where structured cases exist. No invented external service flows. | Reject, duplicate account, invalid name, slow welcome, code 6/7, close during submission, wrong protocol, late login_ok. Check message and retry focus, native login, no stale bind or retained secret. Stop at supported responses only. |
| S6 · S5 and verified configuration source | W1. game/login/LoginRenderer.js and renderer/assets.js, game/OsrsClientApp.js, repo/net/world_list.py WorldList, repo/main.py create_proxy_http_server and repo/net/browser_server.py HTTP handling. E5 World.loadWorlds (`aq.al`), selector (`wf.sv/iw/ac`) | Use the authoritative existing source if available to the browser. Gate unsupported controls. Reuse list encoding and revision assets. Remove duplicate configuration only if encountered. No fabricated occupancy or new worlds. | Check native list unchanged, unavailable, retry, cancel, sort/filter/page and tooltip in isolated parser fixtures, configured single row in live UI. Verify keyboard dismissal and no connection change. Stop at honest current-world display, or document missing source. |
| S7 · S6 and separately authorized infrastructure if it exists | W2,L2. network/serverConnection/login.js, game/state/GameStateMachine.js, game/OsrsClientApp.js. Inspect repo/net/game_login.py handle_game_login and repo/net/browser_server.py. E5–6/E9 World.setWorld (`pp.aa`), Client.handleConnectionLost (`xf.bg`) | Capability decision first. Preserve clean fallback while transfer and reconnect are unsupported. Only with a real contract add supported transition, resource invalidation and rollback. Retire unreachable routes only after verifying consumers. No independent service migration. | Verify current disconnect, retry, native 18 rejection and no phantom selector. With real destinations require successful and failed switch, membership, logo, beta isolation and reconnect. Stop at documented unsupported boundary or accepted supported flow. Later local work does not require new worlds. |
| S8 · S3,S5, S7 disposition and applicable scene decisions | L3,B1,B2,B3,B4. game/worker/RenderDataWorker.js buildCompletedSquare, render/loader/SdMapDataLoader.js, game/MapManager.js, scene.js, render/render/frame/render.js, game/OsrsClientApp.js. E6–8 initializePlayerSlots (`db.fc`), RuneLiteMapLoader.load (`rl4.rg`), Client.applyCompletedMapLoader (`client.dh`) | Integrate verified required-input and publication conditions with existing active grid, hold, uploads and frame lifecycle. Distinguish optional neighbours, actor availability and server acknowledgement. Retire superseded gates only under [scene 4D–4E](webgl-scene.md#stage-4) where owned. Preserve export fallback. | Missing model and impostor, late upload, empty group, stale generation, pending disconnect, boundary, forced rebuild, bridge, teleport, instance and plane. Inspect first unmasked actor, NPC, scenery, animation, minimap, click and movement. Stop only on complete current scene or clean failure. |
| S9 · S8 and shared interface controls | U1,U2. game/OsrsClientApp.js updateWidgetsOverlay, game/OsrsClient.js widget preparation, scene.js mask, widgets/gl/widgetsOverlayFactory.js. Inspect repo/content/interfaces/welcome_screen.py and repo/engine/process/player_input_process.py. E8–9 Client.processServerPackets (`client.jz`), openSubInterface (`pb.at`) | Keep eligibility and one-shot return server-owned. Correct proven display-order defects. Remove only redundant waits or hidden passes after proving script, tick, upload, chat and interaction equivalence. No second Welcome authority. | Native modal, browser root, bypasses, delayed 378/161 and both chat mounts, Play, Escape, banner, repeated click, loss during dismissal. Compare image, focus, camera, actor motion and first click. Stop at one restoration, no title flash or hidden input. |
| S10 · S9 and applicable scene 3A, 3E, 4D, 4E decisions | R1,R2,R3,R4. scene.js loadScene/dispose, game/worker/RenderDataWorkerPool.js and RenderDataWorker.js initCache, game/OsrsClient.js resetSession, render/render/init/cache.js. E2,E7–9 WorldViewManager.clear (`cr.on`), GameEngine.kill (`uu.ahq`) | Adopt existing [worker lifetime decisions](webgl-scene.md#stage-3). Separate cache/GL generation from session jobs. Preserve server static preparation. Retire redundant resets, program recreation or stale subscriptions only with verified invalidation. | Same account twice then different account, changed cache, storage denial, worker loss, failed init, abort, context replacement, shutdown. Verify no stale UI, actors, contacts, effects, uploads or surviving jobs. Stop after both clients and cumulative controls, with residual gaps assigned. |

## Cumulative acceptance rules

1. Follow [AGENTS](../../AGENTS.md) in full. Fetch and compare heads on
   `rev243_pure_python`. Preserve intervening work. Before production or test
   edits record scope, working map, decisions and ordered checks here. Read
   the starting file, related docs and affected callers in full. Trace
   callbacks, aliases, observers, direct state, fallbacks, cancellation,
   shutdown and neighbouring consumers. Check prior accepted stages after
   each change. Keep one responsibility active.
2. Authenticate named, D2 direct and injected, cache 2796 and GPU controls.
   Use readable names with raw identities, verify constants in bytecode and
   inspect packed data for shipped properties and script execution. Retain
   all `data/osrs-dumps` names, aliases, IDs and metadata, including long
   markers in varp.sym. Preserve the permanent symbol exception, optimized
   terrain, scenery, collision, workers, cache delivery, rendering, server
   preparation, both clients and launch paths. Apply required browser
   technique checks separately from behavioural authority. No new metrics
   infrastructure, performance roadmap or benchmark changes.
3. Characterize before fixing. Add failing regression cases for defects,
   migrate all callers and remove superseded handling in the same verified
   unit. Re-search for bypasses. Exercise cancellation, delayed completion,
   rollback, retry and disposal. Preserve deliberate fallback differences.
   Do not change unrelated gameplay, server compatibility or external login.
4. Run focused owner controls then `python -m tools.verify --full` and the
   relevant native and browser integrations for entry work. Confirm both
   ran and review skips. Include [login](../../tests/test_game_login.py),
   [rebuild](../../tests/test_protocol_rebuild.py), [startup](../../tests/test_web_cache_startup.py),
   [sparse](../../tests/test_web_sparse_dat2.mjs), [streaming](../../tests/test_web_scene_streaming.mjs),
   [hold](../../tests/test_web_scene_frame_hold.mjs), [Welcome](../../tests/test_welcome_screen.py),
   [CS2](../../tests/test_web_cs2_welcome.py) and the full live sequence.
   Isolate Playwright. Record failed scenario, state and screenshots.
   A seeded single case cannot clear a failed sequence.
5. Verify cold and restored boot, failure and successful retry, first and
   returning login, Welcome and bypass, visible current player and NPCs,
   terrain, scenery, animation, camera, chat and widgets, first click,
   movement, region boundary and reversal, plane, teleport, instance in/out,
   logout, repeated login and account change. Include connection loss,
   attempted reconnect, switching where supported and complete shutdown.
   For unsupported capabilities validate clean refusal and label the positive
   path unsupported. Require actual visual checks for visible changes,
   including desktop and mobile. Use the project's visible draw workflow
   when local capture is inadequate. Do not infer hardware acceptance.
6. Stop on missing evidence or regression. Update only the appropriate
   status owner, references and controls. Check paths, anchors, diff and
   index, commit each verified responsibility separately, fetch before and
   after publication and verify remote commit, parent, tree and every file.
   No stage inherits a pass from an earlier implementation.

## Next investigation prompt

```text
Continue the revision 243 Browser Client Startup, Login and World
Preparation Parity Audit on rev243_pure_python. Investigation only.
Follow AGENTS.md and docs/README.md. Fetch and preserve concurrent work.
Read docs/plans/browser-entry.md, docs/reference/browser-entry.md and
docs/evidence/browser-entry.md plus all relevant linked owners in full.
Resume I1 at tests/test_web_welcome_login.py, the full four-login control.
Investigate crashes before reveal and later in verify_side_frame. Trace the
last confirmed worker, scene, actor, widget, draw and input boundaries.
Authenticate named.zip, D2 r243.zip, packed 2796 and GPU 1.13.10.
Keep revision 243 authoritative and preserve the complete osrs-dumps
symbol exception. No implementation, benchmark changes or service work.
Keep failed checks open. Publish verified documentation only, verify the
remote commit, parent, tree and every file, then stop at the next checkpoint.
```

## First implementation prompt

Use only after investigation acceptance and explicit implementation authorization.

```text
Implement S1 only of docs/plans/browser-entry.md on rev243_pure_python.
Follow AGENTS.md in full. Fetch, verify and preserve concurrent changes.
Read the plan, comparison, evidence and linked owners. Confirm investigation
prerequisites and a working full login control before editing. Start at
web/game/login/LoginRenderer.js createLoginRenderer. Compare Login.loginScreen
(ex.ab) and TitleScreenRenderer.drawTitle (qx.ar) in verified revision 243
named, direct and injected sources. Use packed cache 2796. Preserve all
osrs-dumps symbolic names, aliases, IDs and metadata. Reproduce title Enter
and form Escape first. Reuse Existing User and Back without duplicate
events. Preserve local creation, focus, composition, submit, connecting
cancel, storage, authentication and both clients. Remove superseded handling
only in this responsibility. Run the cumulative checks and inspect actual
browser focus and cancellation. Update the checkpoint and evidence, commit
and push only verified S1 work, verify remote parent, tree and every file.
Stop before S2. No benchmark changes or unrelated migrations.
```
