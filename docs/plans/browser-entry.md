# Revision 243 browser entry roadmap

**Investigation complete within the recorded limits. Implementation requires a separate request.**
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

**I1–I5 review complete. Awaiting acceptance and explicit S1 authority.**
The [coverage review](../evidence/browser-entry.md#coverage-review) assigns
each discrepancy and distinguishes reproduced failures from open conditions.
It supports the bounded keyboard change only. No implementation has started.

- [x] I1. [Entry control](../evidence/browser-entry.md#runner-diagnosis-and-entry-control) and [same-page replay](../evidence/browser-entry.md#same-page-and-account-changes) distinguish fresh page, rejection, retry and account replacement. Preserve both controls.
- [x] I2. [Input](../evidence/browser-entry.md#browser-title-and-cancellation-replay) and [selector consumers](../evidence/browser-entry.md#packed-list-consumers) establish T1 and W1/W3. Index 5 has no identified internal route. External services, beta reload and desktop clipboard remain bounded.
- [x] I3. [Startup and authentication](../evidence/browser-entry.md#startup-and-authentication-controls) separate archive gates, two response readers and admission after cancellation. Preserve both 876 passes and server authority.
- [x] I4. [World preparation](../evidence/browser-entry.md#world-preparation-and-presentation-controls) separates required files, poses, piles, first pixels, input and house completion. Preserve server Welcome, both mount guards and separate overflow and clipping evidence.
- [x] I5. [Ownership](../reference/browser-entry.md#lifetime-and-ownership-matrix) and [failure replays](../evidence/browser-entry.md#delayed-writes-and-failure-controls) distinguish logout, reset, worker rebinding, stale writes, partial construction and final shutdown. No handling retired. Intervening title work and separate cleanup owners preclude assuming duplicate calls are redundant.

**Next decision.** Accept the investigation and separately authorize S1,
or hold implementation. On authorization refresh the branch and pins,
repeat the unmodified four-login control and reproduce T1 before edits.
Start at [createLoginRenderer](../../web/game/login/LoginRenderer.js).
Trace initial body focus, root and document keys, native button activation,
openForm, Back, submit, connecting onCancel and App returnToStart against
Login.loginScreen (`ex.ab`) and TitleScreenRenderer.drawTitle (`qx.ar`).
A key pressed outside the root may never reach its listener. Check both
focused title choices, mute, form controls, held keys and composition.
Only the unhandled title action and form Back belong to S1. Keep S2 closed.

### Decisions that gate later work

- S2 owns visible progress and startup failure reporting. S3 must first
  distinguish required assets from movable waits and prove compatible
  cache generations. Neither changes scene lifetime or recovery by proxy.
  S4 needs configured variants, accessibility, privacy and visible checks.
  S5 needs an explicit supported response set and cancellation semantics.
  Preserve local creation, both framing contracts, slot release and save
  outcomes. Returning to title on Escape cannot promise rollback.
- W1 in this audit concerns list availability. W3 is the current-world
  mismatch. [Social 2A](browser-social.md#stage-2--friends-panel-worlds-sorting-and-notices)
  owns 3318. S6 checks its result and the configured list source with the
  [interface owner](webgl-interfaces.md). The interface backlog has its own
  W numbers. No new list service, OTP, recovery, migration, terms, launcher,
  beta, hop or reconnect contract is assumed. S7 can end with verified
  refusal. A positive transition needs separately approved infrastructure.
- Respect the [scene contract](webgl-scene.md#checkpoint-contract).
  Stage 0 remains incomplete. Complete it before production scene changes.
  3A requires 0D and owns cache binding. Keep 3B scheduling separate,
  3C after 3A, 3D after 3C and recovery 3E after 3A–3D decisions.
  [4D](webgl-scene.md#stage-4) needs 3A, 3C and 2A. Reveal 4E needs
  4C and 4D with their prerequisites. S8 checks integration after those
  decisions. Keep required versus optional data, first visible poses,
  pickup targets and the B4 Construction house exception separate.
  S9 defers shared rendering to the interface owner. Preserve the
  [verified Welcome decision](webgl-interfaces.md#shared-welcome-checkpoint).
- S10 checks the owners' results. Decide clean failure/reload versus
  recovery for worker and context loss, and test partial throws, silent
  jobs and late map, widget and plugin writes. Keep contacts with
  [social](browser-social.md). Preserve direct export and diagnostic
  callers. Do not claim restored contexts, no memory growth, reduced
  latency or desktop acceptance from software rendering. Leave failed
  checks open at their owner. No later row inherits an earlier pass.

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
| S1 · I1–I5 accepted, explicit S1 request, working entry control | T1. game/login/LoginRenderer.js createLoginRenderer, game/OsrsClientApp.js returnToStart. Login.loginScreen (`ex.ab`) E4 | Route unhandled title Enter through the Existing User action. Route form Escape through Back. Preserve focused buttons, form submit, connecting cancellation, text composition and assistive input. Replace only overlapping key/click branches. | Prevent duplicate socket, accidental creation, lost focus and retained password. Test keys from each focus, repeated press, Back, storage denied, failed attempt, cancel and retry. Inspect focus ring and panel in a real browser. Stop after one action per input and no credential regression. |
| S2 · S1 | A1,A2,A8. game/OsrsClientApp.js prepareClient, game/OsrsClient.js initCache/runPhasedLoading, game/state/GameStateMachine.js, style.css. E1–3 GameEngine.run (`uu.run`), Client.runLoadingStages (`an.av`) | Expose the earliest valid loading surface and truthful phase completion. Separate progress from eligibility. Give each failed operation one cleanup owner. Retire hidden initial progress, redundant termination or artificial yields only when replacement covers first paint and failure. | Cold, restored and failed manifest, delayed worker, missing art, invalid GL and tab suspension. Confirm readable progress, error, no stuck requests, double listeners or premature form. Stop before moving asset work. |
| S3 · S2 and valid cache-generation controls | A3,A4,A5,A6,A7,A9,A10. game/Caches.js loadCacheFilesAuto, game/OsrsClient.js initWorkerCache/prepareCache, game/vars/VarcPersistence.js, game/worldMap/WorldMapController.js, rs/map/WorldMapArea.js, render/render/init/cache.js, render/HeadingIndicators.js. E2–3 Archive.load (`vv.rd`), WorldView (`df`), RenderOverview.initialize (`xg.ao`) | Decide eager ranges, overview work, mandatory fonts/config, model/heading availability, brightness and safe coordinate-free preparation separately. Retain worker overlap, generation checks, fallback, gesture unlock and empty-view semantics. Remove only displaced waits, duplicate reads and unused placeholders with proved consumers migrated. | Missing metadata 23, missing 5/7, denied storage, retained Varcs and both 876 calls, version flip, early map open, first texture, heading, camera and minimap. Verify no unknown spawn decode, incorrect colours or lost requests on abort. Stop at first-use equivalence. Leave scene-owned binding changes to 3A. |
| S4 · S3 and I2 art/input evidence | T2,T3,T4. game/login/renderer/constants.js, game/login/renderer/assets.js, game/login/renderer/render/titleScene.js, game/login/renderer/flames.js, game/login/LoginRenderer.js, game/login/LoginState.js, index.html, style.css. E4 Login.initializeLoginScreen (`gu.al`), TitleScreenRenderer.drawTitle (`qx.ar`) | Restore supported logo and conventional geometry, hit tests, radio states, clipping, cursor, remember/hide and audio preference. Preserve responsive, reduced-motion, password manager and storage fallbacks. Remove dead CSS and displaced geometry/feature switches in the owning change. | Compare 765×503 and resized screenshots, button edge ±1, long name, paste, masking, sound on gesture, denied storage, return, account change. Never expose a hidden name on connection. Stop before adding response screens. |
| S5 · S4 and verified local response set | T5,T6,L1,L4. network/serverConnection/login.js sendLogin, game/OsrsClientApp.js startLogin/closeSession, game/login/LoginRenderer.js. Compare repo/net/browser_server.py authenticate, repo/net/game_login.py and repo/net/native_client_r243.py. E4/E6 response dispatcher (`bx.az`), Client.doCycleLogin (`client.ie`) | Represent supported response and retry states, preserve local creation, bridge, native wire, hints and validation. Use one failure path per attempt. Retire displaced generic handling only where structured cases exist. No invented external service flows. | Reject, duplicate account, invalid name, slow welcome, code 6/7, close during submission, wrong protocol, split success header, late login_ok and cancellation on either side of admission. Check slot release and save outcome. Check message and retry focus, native login, no stale bind or retained secret. Stop at supported responses only. |
| S6 · S5, verified configuration source and social 2A for W3 | W1,W3. game/login/LoginRenderer.js and game/login/renderer/assets.js, game/OsrsClientApp.js, repo/net/world_list.py WorldList, repo/main.py create_proxy_http_server and repo/net/browser_server.py HTTP handling. E5 World.loadWorlds (`aq.al`), selector (`wf.sv/iw/ac`) | Use the authoritative existing source if available to the browser. Gate unsupported controls. Reuse list encoding and revision assets. Remove duplicate configuration only if encountered. Check 69:0 and rs/cs2/handlers/ClientOps.js registerClientOps with the interface owner. Verify all twelve readers after social 2A. Do not introduce a second ID owner. No fabricated occupancy or new worlds. | Check native list unchanged, unavailable, retry, cancel, sort/filter/page and tooltip in isolated parser fixtures, configured single row in live UI. Verify keyboard dismissal and no connection change. Stop at honest current-world display, or document missing source. |
| S7 · S6 and separately authorized infrastructure if it exists | W2,L2. network/serverConnection/login.js, game/state/GameStateMachine.js, game/OsrsClientApp.js. Inspect repo/net/game_login.py handle_game_login and repo/net/browser_server.py. E5–6/E9 World.setWorld (`pp.aa`), Client.handleConnectionLost (`xf.bg`) | Capability decision first. Preserve clean fallback while transfer and reconnect are unsupported. Only with a real contract add supported transition, resource invalidation and rollback. Retire unreachable routes only after verifying consumers. No independent service migration. | Verify current disconnect, retry, native 18 rejection and no phantom selector. With real destinations require successful and failed switch, membership, logo, beta isolation and reconnect. Stop at documented unsupported boundary or accepted supported flow. Later local work does not require new worlds. |
| S8 · S3, S5, S7 disposition and applicable scene 4D–4E decisions | L3,B1,B2,B3,B4,B5. game/worker/RenderDataWorker.js buildCompletedSquare, render/loader/SdMapDataLoader.js, game/MapManager.js, scene.js, render/render/frame/render.js, game/OsrsClientApp.js. E6–8 initializePlayerSlots (`db.fc`), RuneLiteMapLoader.load (`rl4.rg`), Client.applyCompletedMapLoader (`client.dh`) | Integrate verified required-input and publication conditions with existing active grid, hold, uploads and frame lifecycle. Distinguish optional neighbours, actor availability and server acknowledgement. Retire superseded gates only under [scene 4D–4E](webgl-scene.md#stage-4) where owned. Preserve export fallback. Review pile display separately with the scene owner. Keep all valid pickup targets. | Missing core and border files, thrown read, missing model and impostor, stacked duplicates, late upload, empty group, stale generation, pending disconnect, boundary, forced rebuild, bridge, teleport, instance and plane. Inspect first unmasked actor, NPC, scenery, animation, minimap, click and movement. Stop only on complete current scene or clean failure. |
| S9 · S8 and shared interface controls | U1,U2. game/OsrsClientApp.js updateWidgetsOverlay, game/OsrsClient.js widget preparation, scene.js mask, widgets/gl/widgetsOverlayFactory.js. Inspect repo/content/interfaces/welcome_screen.py and repo/engine/process/player_input_process.py. E8–9 Client.processServerPackets (`client.jz`), openSubInterface (`pb.at`) | Keep eligibility and one-shot return server-owned. Correct proven display-order defects. Separate 378:66 overflow from child clipping with the interface owner. Remove only redundant waits or hidden passes after proving script, tick, upload, chat and interaction equivalence. No second Welcome authority. | Native modal, browser root, bypasses, delayed 378/161 and both chat mounts, Play, Escape, banner, repeated click, loss during dismissal. Compare matched modal and root images, text and damage clips, focus, camera, actor motion and first click. Stop at one restoration, no title flash or hidden input. |
| S10 · S9 and applicable scene 3A, 3E, 4D, 4E decisions | R1,R2,R3,R4,R5. scene.js loadScene/dispose, game/worker/RenderDataWorkerPool.js and game/worker/RenderDataWorker.js initCache, game/OsrsClient.js resetSession/resetWidgetSession, game/worker/WorldMapTileJob.js setVars, widgets/WidgetManager.js loadGroupForCs2Lookup, game/plugins/groundmarkers/GroundMarkerSharingManager.js promptForImport, render/render/init/cache.js. E2,E7–9 WorldViewManager.clear (`cr.on`), GameEngine.kill (`uu.ahq`) | Adopt existing [worker lifetime decisions](webgl-scene.md#stage-3). Separate cache/GL generation from session jobs. Preserve server static preparation. Check ownership before writes and after awaits. Retire redundant resets, program recreation or stale subscriptions only with verified invalidation. | Same account twice then different account, changed cache, storage denial, worker loss, failed init, abort across account change, late widget and plugin writes, partial GL acquisition, context replacement, page exit and shutdown. Verify no stale UI, actors, contacts, effects, uploads or surviving jobs. Stop after both clients and cumulative controls, with residual gaps assigned. |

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

## First implementation prompt

Use only after investigation acceptance and explicit implementation authorization.

```text
Implement S1 only of docs/plans/browser-entry.md on rev243_pure_python.
Follow AGENTS.md in full including independent tracing and verification.
Fetch, verify and preserve concurrent changes. Read docs/README.md.
Read the plan, comparison, evidence and linked owners. Confirm investigation
prerequisites and a working full login control before editing. Start at
web/game/login/LoginRenderer.js createLoginRenderer. Compare Login.loginScreen
(ex.ab) and TitleScreenRenderer.drawTitle (qx.ar) in verified revision 243
named, direct and injected sources. Authenticate named.zip, D2 r243.zip,
GPU 1.13.10 and packed cache 2796. Refresh TSPS for techniques. Preserve all
data/osrs-dumps symbolic names, aliases, IDs and metadata including varp.sym
long markers as the permanent exception. Reproduce title Enter
and form Escape first. Reuse Existing User and Back without duplicate
events. Preserve local creation, focus, composition, submit, connecting
cancel, storage, authentication and both clients. Remove superseded handling
only in this responsibility. Run the cumulative checks and inspect actual
browser focus and cancellation. Update the checkpoint and evidence, commit
and push only verified S1 work, verify remote parent, tree and every file.
Stop before S2. No benchmark changes or unrelated migrations.
```
