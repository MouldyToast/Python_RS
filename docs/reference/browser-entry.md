# Revision 243 browser startup, login and world entry

**Revision 243 comparison.** The ordinary desktop path has three
different boundaries. Before credentials, revision 243 establishes storage,
loaders, presentation resources and an empty view. After the first rebuild it
can construct the specific scene. Only after publication can normal packet
processing expose the server's Welcome interfaces. A browser can have a valid
session, a committed grid and a visible interface while other work remains.
The [frame controls](../evidence/browser-entry.md#draw-input-and-replacement-controls)
show the local player before NPCs on fresh entry and a later minimap
input boundary after Welcome. An indexed location miss can also leave a
playable but incomplete scene under a controlled fault.

See the [evidence and raw descriptor index](../evidence/browser-entry.md)
for the exact source snapshot, direct declarations, bytecode E1–E9, packed
controls, isolated execution and limits. The [plan](../plans/browser-entry.md)
owns open checks. Within each section the named and raw owners and the
browser paths apply to the corresponding inventory rows. Browser paths
start at [web/](../../web/) unless marked repository-relative. Original here
means the supplied revision on its live path. The injected loader, wide art,
callbacks and enabled GPU plugin are explicitly distinguished. Server choices
below establish Python_RS behaviour only.

## Engine and archive order

**E1–E2.** Static client storage precedes the applet entry, including state 0,
the view manager, player slot/index tables of length 2,048 and a random
source future. GameEngine.initialize (`uu.initialize()V`) dispatches the
client initialization override (`client.acz()V`), which takes environment, language,
membership, build and world parameters. JagexCache.setupCache (`ll.ao`)
selects the game/build directory including beta differences, random file,
DAT2, master index and individual indices. GameEngine.startThread (`uu.ahb`)
starts through TaskHandler with 765×503, revision 243, subrevision 1.
The literal Client.init (`client.init()V`) is a different path. The
[dispatch check](../evidence/browser-entry.md#native-entry-and-exit-dispatch)
separates all three copies and the later container size. GameEngine.run (`uu.run`) installs
the canvas, calls Client.setUp (`client.ip`) and advances logical cycles from
the clock wait (20 ms, minimum sleep argument 1). Graphics ticks are separate.
Account for the injected start delay when enabled.

Setup establishes ports, URL requester, keyboard handlers (widget input
slot 0 and key state 1), mouse, wheel, clipboard, archive 255 disk,
preferences and window mode. Client.doCycle (`client.ia`) advances cycle,
services JS5, drains disk responses, processes sound/music and snapshots
input including wheel before state-specific work. WorldEntityInterpolator.updateGameState
(`jw.au`) handles entry/exit effects. A state number alone misses them.

| State | Cycle and presentation |
|---|---|
| 0 | Advance loading, reset timing. GameEngine.drawInitial (`uu.pv`) paints black, bold Helvetica 13, RGB 140/17/17, 304×34 at (width/2−152,height/2−18), inner fill 3×percent by 30. Later beta loading has a vertical offset. Fallback draws directly. |
| 5 | Title input, stages and timing reset. The title has its own progress bar. |
| 10, 11 | Title input and draw, including authenticator. |
| 20, 50 | Title handling plus the login machine, including date-of-birth submission. |
| 25 | Poll root and child builds. Loading message and stage-dependent progress when available. Both pending conditions must clear. |
| 30 | A separate test can run the logged-in cycle in the very cycle that left 25. Draw game and interfaces. |
| 40, 45 | Login machine for lost connection or transfer, with distinct loading messages. |
| 1000 | Fatal path. No normal retry through the game loop. |

Client.doCycleJs5 (`client.it`), connection step (`client.iy`) and error
handling (`client.id`) service JagNetThread.processNetwork (`vu.ao`).
Priority and ordinary queues allow up to 200 outstanding each. A queued
ordinary request can move to priority. Check idle/connection limits around
30 seconds, alternate ports, full responses 7/9, obsolete 6, four CRC
failures and four I/O failures (startup fatal versus later backoff).
Archive.load (`vv.rd`) checks reference CRC and version and validates group
CRC excluding the two version bytes. Separate protocol framing, the index
version integer and disk group suffix. Archive.loadAllLocalInternal (`vv.ag`)
queues nonempty groups for disk validation on ArchiveDiskActionHandler
(`vt.run`). Completion returns via the client. Invalid groups can trigger
background transfer. Archive.getUpdateCheckPercent (`vv.al`) can hold at 99
with an index but pending validation. Readiness or a special empty state can
yield 100. This says little about decoded models.

Archive.createArchive (`br.ad`) enables mismatch retrieval for both
waves. Release packed groups after unpacking for 2,5,6,13,17. Use shallow
file storage except for 2 and 13. Index 22 is special. Metadata 23 uses a
separate constructor with special and range-exception flags. Distinguish
group disposal, file disposal, disk retention and replacement of a decoded
definition cache.

### Loading gates

Client.runLoadingStages (`an.av`, E3) advances by branch on repeated ticks.
Numbers are the outer display setting. Text percentages use integer division,
including truncation per term. A stage can finish between rendered frames.

| Display | Condition and work before advancing |
|---|---|
| 20 → 30 → 40 | Connecting to update server. Create indices 4,6,8,10,13,14,15,17. Checking for updates shows a nonzero sum with weights 53,5,36,1,1,2,1 and one point for fully available defaults. At 100 register loaders and decode GraphicsDefaults (`abo.pp`). Loaded update list. |
| 60 | Prepared sound engine. Stereo depends on memory mode. PCM buffer 512 samples per channel, target 2,048, capacity 4,096, mixer, three MIDI streams with program (9,128), scheduled service every 10 ms, silent fallback. |
| 80 | Loading fonts by count then Loaded fonts. Plain 11/12, bold 12, Verdana 11/13/15 and platform information. |
| 90 → 100 | Loading title screen. Required named art plus optional entries present in the index, loaded count divided by target. Loaded title screen advances to the **second archive pass** on ordinary worlds. |
| 20 → 30 → 30 | Same update messages. Create 0,22,1,2,3,5,7,9,11,12,18,19,20,21,23. Weights in that order 4,1,2,1,1,10,65,1,1,6,2,1,2,1,2. At 100 register animation, map, model, jingle and overview loaders. Account for optional metadata. |
| 30 | Starting game engine... Read draw distance, create primary view and active pointer, allocate minimap, set far clip and visibility capacity. |
| 40 → 50 | Loading config waits for config groups, then waits on DB index 21 while displaying 80 + script archive progress / 6. Loaded config wires definition archives and model/sequence relationships, varp count from group 16, persistent Varcs and type registries, interface repositories and map elements. |
| 70 → 60 | Loading sprites counts compass, edge, map scene, PK/prayer/hint heads, markers, crosses, dots, scroll bars, moderator art and two heading models. Test ≥13 while displaying count ×100/14. Bind icons, adjust map scene colour, report Loaded sprites. |
| 70 → 80 → 90 | Loading textures waits on index 9, creates provider (20 entries, preferred brightness, 128), binds rasterizer, builds palette (`fk.at`) then polls referenced sprite availability (`ef.ao`). Loaded textures does not guarantee residency of every raster. |
| 92 → 94 | Loaded input handler starts MouseRecorder (`dy.run`, 50 ms, 500 samples). Loading wordpack waits for Huffman data in 10 before Loaded wordpack. This is later than registering mouse listeners. |
| 96 → 98 | Loading interfaces waits on 3 and metadata 23 with 4p/5, scripts 12 with 80+p/6, fonts 13 with 96+p/50. Loaded interfaces and optional version.dat. Widget trees and listeners remain demand-driven. |
| 100 | Loading world map waits on details in 19, displays group progress divided by 10. RenderOverview.initialize (`xg.ao`) links 19,18,20, fonts and scene icons, reads areas and selects main. WorldMapArchiveLoader (`xo.ao/al`) separately advances composite map, optional texture and remaining area data through 33,66,100. Loaded world map leads to 10. |

**Beta exception.** After title assets, 5 then 10. A successful response
can resume secondary initialization in 0, then state 20 at sendArchiveChecksums.
Do not apply this path to the configured ordinary world.

### What exists before coordinates

WorldViewManager.createPrimaryWorldView (`cr.ao`), WorldView (`df`) and
Scene (`eu`) establish 104×104×4, height vertices 105² per plane, settings,
collision, two ground grids, actor draw bookkeeping and player, NPC and
world entity tables. Primary hash bucket counts are 512,128,32 versus
8,8,1 for children. Active NPC and world entity lists start at 149 and 25.
These capacities do not limit the total addressable slot count. Tables and scene slot arrays reserve capacity. The
[evidence](../evidence/browser-entry.md#independent-replays) distinguishes
empty slots from rendered objects. A separate 512² minimap sprite has no
starting floor. AbstractRasterizer.setFarClipFromDrawDistance (`fl.aj`)
uses distance ×210 with preference default 25. Scene.allocateVisibilityMaps (`eu.cb`) reserves bitsets
over pitch, yaw and sides 2d+1 and 2d+3 with an extra pitch layer for the
latter. Projection tests, occluders, camera tracking and actual floor imagery
still need a scene or viewport. The GPU path has its own culling rules.

**Some map bytes and models really can be present.** Disk validation can
touch archive 5 before login. World map metadata is decoded, including
WorldMapElement.initializeWorldMapElements (`db.ao`) over 1,266 files.
Two heading model data loads are explicit. Definitions and animation
repositories bind to archives. No starting-square terrain decode, placement,
local appearance, populated NPC list or universal mesh/pose warmup was found
on this path. Server-wide collision preparation is a separate responsibility.

The [screen brightness](../../web/ui/ScreenBrightness.js) slider uses
1−value/200, default 40 → 0.8. WorkerPaletteSync seeds the initial gamma,
debounces changes by 250 ms and checks generation before redraw. The
[injected comparison](../evidence/browser-entry.md#independent-replays)
establishes CPU palette equivalence at the default and endpoints. It does
not establish when a worker, minimap or GPU texture observes the change.

### Browser dependency chain

1. Repository [start.py](../../start.py), [web launcher](../../web/__main__.py),
   [browser server](../../net/browser_server.py) and [cache transport](../../web/cache_transport.py)
   prepare static server data before listening (automatic worker cap four,
   separate scene service with two workers by default). validate_cache checks
   selected manifest references. This cannot establish per-group client readiness.
2. [index.html](../../web/index.html) imports [OsrsClientApp](../../web/game/OsrsClientApp.js) directly.
   [app.js](../../web/app.js) is an alternate import of that module. Renderer selection needs
   WebGL2. [OsrsClient](../../web/game/OsrsClient.js) binds preferences,
   brightness and worker palette synchronization, resets session state,
   creates ECS, child WorldViewManager and renderer. Side panel, plugins,
   GameContainer, worker pool, cache promise and title listeners precede
   usable input. Audio unlock needs a gesture.
3. [Caches.loadCacheFilesAuto](../../web/game/Caches.js) uses schema 5,
   index 255 and indices, Range capability, entity/version and length,
   stored full or sparse bytes, merged eager extents and fallback delivery.
   Indices 0,4,6,7,14,18,20,22 are deferred under the sparse policy.
   Index 5 is eager. See the [observed cold and repeat requests](../evidence/browser-entry.md#browser-observations).
   OsrsClient.initCacheSystem connects main-thread range delivery, optionally
   BroadcastChannel and chunk notifications. Workers can also fetch separately.
4. prepareClient → initCache starts initWorkerCache alongside runPhasedLoading.
   Set brightness, read sequence 2/12, NPC 2/9 and texture 9/0 concurrently,
   seed workers with indices, config, texture transparency and cache files.
   Presentation waits through 5 background, 15 logo (disabled), 25 map scenes
   and title sprites, 35 fonts 496/494/495, then prepareCache at 45 joins
   workers. Sequence, NPC and world entity loaders initialize together,
   then locations. 55 effects/music, 65 varbit/Varc persistence, 75 map
   index, WorldMapController.load with composite/icon work, worker binding
   and queued default avatar. These waits are on the path to the form.
5. At 90 install widget manager and loop, initialize renderer cache, prepare
   CS2 types/database and widget overlay. At 95 initialize overlays, then
   LOGIN_SCREEN and show title. The phase yield is independent of real
   byte progress. The logical loop uses 20 ms timeouts after asynchronous
   widget work (resize, Varcs, transmits, timers, scripts and model steps).
   runClientTicks separately bounds player catch-up to 50 steps per call
   and clamps prior time to the last 2 seconds. No claim of identical
   catch-up or background-tab timing. The non-phased initCache path lacks
   the title sequence. It is not the page's second startup.
6. initCache failure can close coordination and subscriptions, terminate
   workers, dispose startup rendering and stop the loop. prepareClient also
   terminates workers on failure. Earlier manifest failures have a different
   boundary. Sparse prefetch checks LOGGED_IN, an unmasked world and scene
   readiness, retrying after 100 ms. This delays optional model/animation
   requests even while Welcome is visible.

### Startup dependencies and failure ownership

The [archive flag matrix](../evidence/browser-entry.md#archive-flags-and-title-gates)
distinguishes the two special archives. Only metadata 23 bypasses the
range check. Neither special flag implies that a missing ordinary model
is ready. On ordinary login screen entry the injected
Client.postGameStateChanged (`client.jj(I)V`) also calls
Client.initVarbitCache (`client.yh()V`). When the sorted table is absent,
Client.getVarbit (`client.getVarbit(I)Lnet/runelite/api/VarbitComposition;`)
resolves every 2/14 file on the client thread. One table sorts parent
varp and id pairs, the other packs parent and bit endpoints by id.
[Dat2CacheLoaderFactory](../../web/rs/cache/loader/Dat2CacheLoaderFactory.js)
loads 2/14 and 2/19 at phase 65. [ArchiveTypeLoader](../../web/rs/config/TypeLoader.js) decodes and retains
individual types when requested. Preserve that distinction between group
availability and definition work.

**Graphics boundary.** GPU 1.13.10 GpuPlugin.startUp (lines 362–405)
initializes buffers, VAO, program and interface texture, installs callbacks
and flags, sets expansion and resizes. Only an already logged-in client
takes startupWorldLoad. A startup exception schedules plugin disable and
stop. Python_RS requires WebGL2 for this page. Its renderer support check,
phase 90 resource allocation and subsequent consumption are distinct.
[disposeStartup](../../web/render/render/init/cache.js) can release an
assigned bundle. An exception during its construction precedes assignment.

| Launch boundary | Actual dependency and failure owner |
|---|---|
| Module evaluation | No supported renderer explicitly shows failure. GameContainer and worker creation precede prepareClient. The [pool](../../web/game/worker/RenderDataWorkerPool.js) disposes earlier members if construction throws. That throw bypasses the page error handler. |
| Before initCache | Manifest HTTP, parse and identity failures reach prepareClient, which terminates the pool and shows failure without an ERROR transition. initCacheSystem is also outside the inner try, after transition to LOADING. |
| Sparse or group delivery | Missing index, unsuitable length or absent ETag can decline sparse startup. Sparse exceptions fall back to manifest-only groups unless the supplied signal aborted. A matching stored full file can bypass sparse setup. After binding, [CacheIndex.read](../../web/rs/cache/CacheIndex.js) tries the store, requests missing sectors, retries and decompresses. Failure falls back to HTTP for that group. A missing manifest file list returns no archive before fetch. Split and consumer errors are later. |
| Worker delivery | Shared delivery can use [WorkerJs5Coordinator](../../web/rs/cache/js5/Js5Coordinator.js), coalescing by index and group. Failure, replacement or a 30 s timeout with data absent rejects the request. Chunk arrival can satisfy it. A worker without the channel can use its own range client. No store selects group HTTP. |
| 5–35 | Require sprite and font indices and sprite names. Background uses the **first indexed** name. Missing file or failed decode there does not try the next image. Map scenes use defaults or 317. Titlebox, button, radio frames and runes are required. Numbered lookup stops at the first gap. Absent mute frames hide the control. 496 requires 256 glyphs and 257 metrics bytes. Absent 494/495 can be omitted, but a rejected fetch rejects the join. |
| 45–75 | Worker initialization starts before art. Its early catch observes rejection without replacing the original promise. Phase 45 joins that promise, including palette, configuration, policy and all init replies. WorldMapState.load awaits details and composite together, tolerates absent index and catches per-area decode errors. Group rejection or map element initialization failure can still block the form. Default avatar is awaited on the cache path. |
| 90–95 and inner failures | Start the widget loop, initialize GL, join CS2 type and DB work, create widgets and await overlays. The inner catch closes coordination, unsubscribes chunks, terminates workers, disposes startup resources, stops the loop and enters ERROR. Rethrow reaches prepareClient. Its second terminate is guarded. No general in-page restart was found. |

A [worker operation](../../web/game/worker/RenderDataWorker.js) can return
an error for one id. A worker error instead stops the member, rejects all
pending ids and retains failure for subsequent requests. A caller abort
can reject before worker acknowledgement. The pool has no general reply
deadline equivalent to the coordinator timeout. The [fault controls](../evidence/browser-entry.md#startup-fault-replay)
separate construction failure, request rejection, worker stop and delay.

**Technique comparison.** Refreshed [TSPS main](https://github.com/RSPSApp/tsps/tree/1b490377760f5a2170eff8d76cac349240cbe976/client/game).
Caches.ts loadCacheFilesAuto falls back to loadCacheFiles.
OsrsClient.ts runPhasedLoading warns on several title failures and
RenderDataWorkerPool.ts initCache uses per-worker initialization.
VarcPersistence.ts offers unbind and dispose. Python_RS uses its own
group fallback, mandatory art, explicit promise join and page-bound
persistence. TSPS does not establish native prerequisites.

### Preferences and listeners

Client.setUp (`client.ip`, BCI 475) reads Preferences.readPreferences
(`ii.ao(I)Lci;`) before applying window mode. Failed reads can retain
defaults. Version 13 includes title mute, window mode, parameters,
remembered name, Hide, brightness, volumes, terms version, FPS and draw
distance. A parameter can be used in the login request. On successful
account header read, flag 1 consumes four stream values for
Preferences.putParameter (`ci.bg(Ljava/lang/String;IB)V`). The other path
skips the four plain bytes without consuming those stream values.
Preferences.updateRememberedUsername (`ci.wh(Lci;Ljava/lang/String;I)V`)
and the asynchronous write request (`id.al(B)V`) precede the rebuild.
The bridge receives flag zero from Python_RS. Browser LoginState instead
changes saved identity on login_ok. Device FPS, fullscreen, idle and
brightness settings are read during client construction.

Varcs (`dx.<init>()V` at `an.av` 3270) reads 2/19 flags and types, then
loads preference file “2” (`dx.ak(I)V`). Versions 0–1 restore eligible
integers and discard legacy strings. Versions 2–3 use typed entries.
Varcs.write (`dx.au(I)V`) emits version 3. Reset (`uu.ai`) clears
transient entries (`dx.af(I)V`). During play tryWrite (`dx.ag(I)V`)
checks elapsed time strictly over 10 s, advances the check time and
writes if dirty. Shutdown also tests dirty state.

The browser restores persistent integer and string pairs under
`osrs.varcs.oldschool.v1`, shared by accounts at that origin. This
snapshot has no typed-array or long collection. resetWidgetSession
attempts a dirty write and replaces the VM and manager when present.
The loop checks for 60 s since the last write. Pagehide and beforeunload
also flush. Denied storage can lose the attempted change. See the
[packed and live reads](../evidence/browser-entry.md#packed-login-scripts-and-preferences).

The page installs form, connecting Escape, mute, audio unlock, resize,
motion, visibility and bitmap label observers outside individual login
attempts. prepareLoginScreen subscribes once. Re-entering title schedules
music and starts the guarded loop. [GameContainer](../../web/game/GameContainer.js)
returns disposal for FPS, responsiveness and sidebar subscriptions, but
the page does not retain the function. Fullscreen restoration uses a
one-shot pointer listener when enabled. Socket callbacks belong to each
sendLogin call. closeSession tests socket identity. Widget work checks
the session token, root request, mount and listener identity where
applicable. Prepared scripts can run immediately. A deferred load
rechecks ownership, and listener errors can be reported once and return
false. Page teardown and late completions remain separate lifetime checks.

## Title, input and world choice

**E4.** Login.initializeLoginScreen (`gu.al`), injected background hooks
(`client.hx/lo`), TitleScreenRenderer.drawTitle (`qx.ar`) and
Login.loginScreen (`ex.ab`) share a 765-wide logical canvas. Let P be
(width−765)/2 using integer division and C=P+382. Draw wide art first.
An open selector takes over ordinary title drawing. Otherwise draw the
mirrored title halves at P and P+382, logo centred on C at y18, then
progress, connecting or titlebox, then runes clipped to the central strip
at P−22 and P+659, mute at P+725,y463 and world control after state 5.
Base art is title.jpg. Distinguish the injected titlewide.png mirror with
one-pixel overlap. Sprite sizes and actual file names are in the packed controls.

Login's required lists include title.jpg, logo, logo_deadman_mode,
logo_seasonal_mode, titlebox, titlebutton, titlebutton_large, play_now_text,
titlebutton_wide42,1, runes, title_mute, options_radio_buttons variants
0/2/4/6, sl_back, sl_flags, sl_arrows, sl_stars and sl_button. Optional
entries are logo_speedrunning, logo_ugc_world and sl_button9. The UGC
lookup during actual selection uses logo_hcmain. A preload list alone
would give the wrong name for this lookup.

State 5 uses white bold text at 225, red 304×34 outline at C−152,233,
inner black border and fill from C−150,235, label baseline 256.
State 20 centres titlebox on C,271. Yellow response lines at 201/216/231.
Except indices 4,10,1, draw login and masked password at 253/268.
Clip username at the trailing end while connecting and leading end while
editing. Escape brackets. States 10/11/50 draw the 360×200 box at P+202,171.
Standard sprite origin is centre minus (73,20), size 147×41. Normal hit
test ±75 and ±20 inclusive. Paired centres are C±80. Standard button
labels are white with black shadow at y+5. Initial buttons use a 144×40
text box instead. All y values below are logical, not CSS element tops.

| Login index | Rendered control and dispatch |
|---|---|
| 0 | Yellow heading 251, New User and Existing User 291. External creation versus warning check on Existing or Enter. Login.tryShowWorldWarning (`ga.ag`) covers no-save, PvP and high risk. Credential/migration routing depends on mode. |
| 1 | Warning, Continue/Cancel 321. Enter continues, Escape returns. |
| 2 | Response triplet as above. White login label C−110, text C−70, password C−108, field baselines 253/268. Field clicks in [y−12,y+2). Width cap 200 pixels. Yellow cursor when cycle mod 40 <20. Remember and Hide at C−117 and C+24,y277 with 0/2/4/6 radio sprites and plain yellow labels offset width+5,y+13. Login/Cancel 321. Plain help link 357 varies with support type. |
| 3 | Invalid credentials, retry and support at 276/326. |
| 4 | Six-digit authenticator, trust region C−9 through C+130,y263–296, Continue/Cancel 321, assistance 357. |
| 5 | Recovery entry and paired controls 321. Draw and input exist. No stock inbound path found in the injected scan. |
| 6 | Response with Back 321. Vertical hit test, Enter or Escape. |
| 7 | Eight DOB cells in C−150 through C+155,y231–271 or external prompt according to capability. Submit/Cancel 321. Valid local submission enters 50. |
| 8, 9 | Privacy/Back 321 versus retry 311. |
| 10 | Token Play Now, large button C±109,y209–277, text offset depends on stored identity. This is separate from Welcome Play. |
| 12, 13 | Linked terms with Accept/Decline 311. Decline opens 13. Back drawn at 311, input centred on 321. |
| 14 | Restriction-specific appeal/recovery 276, Back 326. |
| 24, 32 | Logout notice OK 301 versus web DOB/Back 321. |
| 33, 34 | Launcher or change-world action 276, Back 326. |
| 38, 40 | Migration information 291, download/login pair or mandatory download at 321. Escape resets both. Enter prompts for credentials at 38 and opens the download at 40. |

Login.resetLoginScreen (`nv.av`) selects terms 12, token 10 or 0.
Login.promptCredentials (`lr.as`) can route to 10, blocked 40 or 2.
The migration dispatcher (`gb.an`) can interpose 38/40. Key codes
13/85/80/84 map to Escape, backspace, tab and enter. Input caps are 320 and 20. Remember and Hide are independent.
The remembered-name helper (WorldEntityViewSettings, `jk.ax`) restores a stored name only into an empty field. The focus helper
(UrlRequest, `ds.aj`) selects password for a remembered nonempty name.
Tab and Enter advance from username. In password, both return focus
to username and Enter additionally validates and submits. Password paste
uses modifier 82 or 87 and key 67, clips to remaining space and validates
the entire candidate before appending. An invalid character routes to 3.
Turning Remember off removes an existing stored name immediately.
Turning Hide off clears both current and saved name and recomputes focus.
In index 2, Escape and Cancel return to 0 and clear name, secret, OTP
and trust choice (reset to true). Index 4 Cancel and Escape also clear the strings and numeric OTP but
do not explicitly reset trust. In the [focus replay](../evidence/browser-entry.md#focus-and-cancellation)
DOB Escape retained the fields. Cancel cleared the cells but left the
cursor index unchanged on return to credentials. [Injected dispatch](../evidence/browser-entry.md#title-dispatch-checks)
found no internal entry to 5. Preserve the distinction between retained
code and an available service.

Without a warning, parameter 15 modes 2 and 4 select the credential
helper. Other modes route through migration (38 or 40 according to
parameter 30). A warning changes this decision. On index 1, Continue
and Enter use the token path if available. Otherwise both call `gb.an`
even in mode 2. For example, a PvP warning can lead to 38 where ordinary
Existing User reached 2. The [mode and response replay](../evidence/browser-entry.md#mode-and-response-replay)
also distinguishes Back paths that retain both fields (14 and 34) from
those clearing the password (6, 7, 8, 32, 33 and 38). Mobile changes
the response to code 6 and disables local DOB entry.
[Proxy configuration](../../main.py)
rewrites 12 and 17, leaving 15 and 30 dependent on the supplied config.
The [matched replay](../evidence/browser-entry.md#matched-title-and-input-replay)
chooses a branch explicitly. See also [link hit regions](../evidence/browser-entry.md#link-hit-regions).

This inventory covers drawing and dispatch. It does not establish that every
index can be reached from Python_RS or that each external link still works.

Browser [createLoginRenderer](../../web/game/login/LoginRenderer.js) uses
[assets](../../web/game/login/renderer/assets.js) in PNG-wide, JPG-wide,
JPG order. createImageBitmap is closed after mirroring. Sprite lookup tries
a sheet then numbered groups. [constants](../../web/game/login/renderer/constants.js)
disables the sole default logo loader. [titleScene](../../web/game/login/renderer/render/titleScene.js)
uses ResizeObserver and scaled layout. [CSS](../../web/style.css) hides
early progress before art unless failed. Box y170, input tops 228/243,
remember top 268, buttons 321 and status 375 use DOM layout. The selector
`#login-:where(#login) form` cannot match one element with two different IDs.
[Flames](../../web/game/login/renderer/flames.js) use animation frames and
visibility/motion policy. LoginState local storage persists mute and a
remembered name. Startup music is scheduled with a 100 ms delay on the
title path. Mute control toggles preference and callback. Native title initialization resets OTP and trust, starts or stops title music
according to preference (MouseHandler title audio, `uy.am`, volume 255 when enabled),
clears queued songs and signals JS5. Native mute hit area begins P+715,453 and extends to the lower right.

Both browser actions open one local form with different copy, focus and
autocomplete. Back clears password and restores the initiating button.
The username input has maxlength 20. The required password has no such
DOM limit. The submit listener trims the name, clears the password input
and delegates. Back keeps the entered name in the form.
Escape only cancels the connecting view in this handler. No Hide, warning,
account-management, terms, OTP, DOB or response-index renderer was found.
The [DOM controls](../evidence/browser-entry.md#browser-observations)
confirm keyboard and logo differences. Preserve local registration, password
manager access, keyboard accessibility, responsive layout and gesture rules.

[Chromium focus replay](../evidence/browser-entry.md#browser-title-and-cancellation-replay)
distinguishes unfocused title Enter from normal focused-button activation.
Tab from password reaches Remember. Connecting Escape closes the socket
and returns to the title with focus on body. The name and hidden connecting
label retain text. Unchecking Remember leaves the saved name through
cancellation and rejection. The [application handler](../../web/game/OsrsClientApp.js)
writes or removes it on login_ok. The browser has no native Hide equivalent.
Reduced motion stopped canvas changes and restoring normal motion resumed
them with a single canvas. Mute survived reload where storage was available.

**Title lifetime.** WorldEntityInterpolator.updateGameState (`jw.au`)
retains title resources across the login substates and releases titlebox,
button, backgrounds, logo, mute, rune buffers and related sprites on the
exit branch. It clears music with (0,100), signals JS5 and clears wide art.
LoginScreenAnimation.draw (`cy.aj`) is gated by
Client.setShouldRenderLoginScreenFire. It advances by positive cycle deltas,
discarding gaps of at least 256 cycles. The second side uses the same cycle.
The browser retains the DOM. Its MutationObserver and motion listener stop
or restart flame frames when hidden, loading or reduced motion changes.
The browser consumes elapsed time in 20 ms steps capped at 500 ms per
frame. It paints the same resulting buffer twice and resets the timestamp
on suspension. Pause recovery therefore differs from native cycle handling.
[MusicSystem.playLoginMusic](../../web/game/audio/MusicSystem.js) caches
the pending track, drops failures and rechecks intent before starting.
prepareLoginScreen stops playback on transitions out of title other than
LOADING. Window keydown and pointerdown unlock listeners remain registered.
Check re-entry and page destruction independently.

### World list and changing host

**E5.** The lower left control starts at P+5,448 with a tiled background,
width based on text plus 24 with a 120 minimum, height 50, rounded up to
tile multiples when the sheet is available. WorldSelectController
readiness (`wf.sv`) joins asset loading (`wg.al`) and list polling (`wo.ac`).
Check sl_back, sl_flags, sl_arrows, sl_stars, side arrows and options.
World.loadWorlds (`aq.al`) polls an asynchronous URL request. Failure
resets the request, allowing a later attempt. Consume header int, unsigned
short count, then unsigned short id, int property bits, CP1252 zero-terminated
host and activity, unsigned byte location and signed short population.
World.sortWorldList (`bq.at`) chains directional keys 0 id, 1 population
(−1 sorts as 2001 ascending), 2 location, 3 membership, 4 activity ranking.

WorldSelectLayout (`vw`) defines header (0,0,765,23), grid (4,27,552,472),
side controls (560,27,205,476), **Confirm** (712,3,50,17). Draw (`wf.ac`)
uses flags, membership and type-dependent tiles. Population display
(`jy.ao`) shows OFF at −1 and FULL above 1,980. Display alone does not
establish click eligibility. Hover (`mi.ax`) sizes the tooltip to text+6
by baseline+8. Input (`wf.iw` → `yx.ao`) handles Escape 13, page keys
96/97 and arrows, sorting, location/type filters, hover and mapping the
filtered selection back to its world. A valid row click stores the mapped
index and returns false immediately. Confirm and Escape also close the
controller. Login applies a valid changed selection on return. No population
test intervenes in the inspected row-click branch. An OFF or FULL label
cannot guarantee whether the server will admit a login.

WorldSelectFilters (`wm.ab`) combines category, location and membership.
Empty category or location bitsets are unrestricted. Membership and free
eligibility start enabled independently. The side panel packs categories
one per row, locations three per row. With tile height h and arrow height a,
rows = (472−23−a)/h truncated. Use two columns or 552/tileWidth when the
compact flag is set and count exceeds two columns. After removing grid
origin and header, map a cell to page×rows×columns + column×rows + row.
The page bound uses ((count−1)/rows−1)/columns with integer division.
The [injected grid test](../evidence/browser-entry.md#packed-selector-and-title-inputs)
gave 21 rows. The [input replay](../evidence/browser-entry.md#selector-input-replay)
verified that the next page is clamped back when the excess over a full
page is just 1–21 worlds. A simultaneous key and click can still commit
a transient target. This is a reference quirk to document before considering
any browser behaviour. The controller and its sort, page, compact and
filter settings are discarded on close. The [painted controls](../evidence/browser-entry.md#selector-images-and-flags)
showed Page 1/1 with the partial last column absent at 43 and 127.

[Readiness and controller replay](../evidence/browser-entry.md#list-readiness-and-controller-lifetime)
separates pending, malformed, empty and populated results. An asset
check can succeed with an empty star array or a missing radio element.
The ready controller skips further polls. Opening a new
controller after Escape starts with fresh filters. Rows must match any
selected category as well as the location and membership filters. The first matching category takes
precedence after the seasonal Deadman test. Thus PvP plus beta can be
classified as PvP while still selecting the beta cache on a change.
Changing only the world id left the serialized preferences unchanged.

World.setWorld (`pp.aa`) invalidates membership-sensitive item definitions
on change, picks deadman, seasonal, speedrunning or UGC logo_hcmain with
logo fallback, sets host, id, location, properties, beta cache suffix, game
and JS5 ports (43594/443 live or 40000+id/50000+id), resets current port
and reloads on crossing beta mode. Client.postWorldChanged (`client.ap()V`) follows that
branch. The logo tests in priority order use bits 536870912, 1073741824,
256 and 2048. World.isBetaWorld (`cu.ae`) uses 65536. The local
`WorldFlag.BETA_WORLD` value 33554432 is mapped to NOSAVE_MODE and is
the no-save warning bit, distinct from beta cache selection. The private
world has only bit 1. Current in-memory selection does not prove persistence
through restart. Client.processServerPackets (`client.jz`)
has a transfer path to 45 that closes the old connection and changes world.
Persisted selection, reconnect and a server-issued hop are different contracts.

[main.create_proxy_http_server](../../main.py) has native /worldlist.ws
and /worlds.js support. [WorldList.create_private_server](../../net/world_list.py)
provides configured world 1, members, Python_RS, location 0, population 0.
That zero is configuration, not live occupancy. Loopback address mapping
does not provision additional worlds. The browser launcher uses a different
HTTP path and same-origin /game. [logout_tab](../../content/interfaces/logout_tab.py)
and [browser_widget_actions](../../net/browser_widget_actions.py) do not
supply a working browser hop. The [world switcher listener](../evidence/browser-entry.md#world-switcher-listener)
on 69:0 reaches unsupported opcode 6500 in packed script 747. Native
Interpreter.handleWorldListOpcode (`cp.br(ILbm;ZB)I`) polls the same
World.loadWorlds operation as title selection. Opening the switcher and
using logout succeeded despite this error. The [packed consumer trace](../evidence/browser-entry.md#packed-list-consumers)
shows why the list cannot recover. Both the immediate draw and the
timer installation follow the failed instruction.

The list failure masks a second issue in group 69. Native
Interpreter.handleClientInfoOpcode (`pr.bu`) returns the configured
world for 3318. [ClientOps](../../web/rs/cs2/handlers/ClientOps.js)
returns 301 regardless of configuration. The native proxy sets parameter
12 to 1. A shared current-world value affects script 7271's heading,
960's current-row comparison and ten other packed readers. This does
not establish that any particular selector row appeared in the browser.
The [Friends header](../evidence/browser-social.md#browser-boundary)
did display World 301. [Social 2A](../plans/browser-social.md#stage-2--friends-panel-worlds-sorting-and-notices)
owns the shared opcode correction.
A selector needs a configured source and honest availability. A switch
needs an authorized destination and orderly session transfer. Reconnect
needs server support. Without those dependencies, only display of
existing configuration is in scope.

## Authentication, initial packets and failure

**E6.** Client.doCycleLogin (`client.ie`) progresses when each socket or
future has data. Several transitions can run in a single call.

1. Initialize login, await random source, discard prior socket state.
   Token flow waits for refresh and/or one-time token. Connect through
   the task handler, send 14, require status 0 and collect the eight-byte seed.
2. Send length-framed 16 or reconnect 18 with revision 243, subrevision 1,
   client options, credentials or continuation material, username, viewport,
   platform and archive information. Ordinary login carries checksums.
   Beta splits them between initial and deferred writes. See the
   [exact writer sequence](../evidence/browser-entry.md#checksum-and-allocation-cross-checks). Apply the session packet streams.
3. The [response branches](#response-and-retry-boundaries) distinguish
   status handling, transfer, challenge and the shared retry allowance.
4. On ordinary success read preference flag and four bytes, persist the
   remembered-name choice, read staff and player mod, slot, membership
   and three longs. The 34 bytes plus the local three-byte first packet
   header satisfy the 37-byte wait. There is no padding.

5. Once the first payload is complete, reset state (`uu.ai`), initialize
   player slots (`db.fc`), choose camera focus (`aa.by`), read normal
   rebuild (`ia.dk`). Reconnect uses the other slots call. Login success
   alone provides neither a playable scene nor a Welcome decision.

Response dispatch (`bx.az`) normally returns to 10/index 9. Exceptions
include 3→3, 4/18/32→14, 12→34, 16→33, 55→8, 56/57→state 11,
61/71→7, 72→32, 73→6 and 76→40. Distinguish timeout/no reply,
already online 5, desktop update 6, full 7, offline 8, limit 9, session
10, restriction 11/17/19/26/31/37/38/74, server 13/14/20/22–25/27,
attempt 62/63/65/67 and update 68. In this build
Client.markGameUpdateReloadAttempted (`client.ax(I)V`) sets the flag on
entry. Even the first 68 shows the restart response in the
[dispatcher replay](../evidence/browser-entry.md#title-dispatch-checks).
A dispatch result alone does not establish local server support.

### Response and retry boundaries

Read [the injected and bridge splits](../evidence/browser-entry.md#injected-login-and-fragmented-bridge-headers)
with Client.doCycleLogin (`client.ie(I)V`). Login.setLoginState
(`mo.hd(Lch;I)V`) sets `lv.ly` independently of the game state.
On entry to 20, 40, 45 or 50, `jw.au` selects init and resets both
counters. The injected first-init check can interpose a launcher update.
Connect and handshake then advance through `ch.al/at/ax/aj/ac/ab`.
Seed reads accumulate across cycles. A nonzero handshake result dispatches
immediately. Cycles that reach the timeout check increment the counter
and trigger timeout handling when it exceeds 2,000. The following
branches are after the login request.

| Input | Next read or action |
|---|---|
| 2 ordinary | `ch.an` validates 37. `ch.av` waits for **all 37** before reading the 34 account bytes. `ch.ae` parses the variable opcode and explicit size. `ch.ar` waits for the payload, returning early on a short read. That return bypasses the ordinary timeout increment. |
| 2 beta | `ch.ay` resumes secondary loading via state 0. At completion `ch.ah` sends the remaining checksums before `ch.an`. |
| 15 in 40 | `ch.ai` starts with unknown length, waits for two length bytes, reads the reconnect payload and checks the final slot offset. Other states reach response dispatch. |
| 21 in 20 | `ch.ak/as` reads a byte, sets (byte+3)×60 and counts down immediately. The display divides by 60. The unit is a login cycle. |
| 23 | First retry shares the counter with timeout and I/O, without changing port. Exhaustion dispatches 23. Timeout and I/O switch ports on the first retry and dispatch −3 and −2 respectively on exhaustion. |
| 29, 64 | `ch.ad/aw` reads a two-byte length and three strings before returning to 10. `ch.af/au` reads a one-byte length and consumes the complete extra body before another status. |
| 61 | Only exactly one available trailing byte is tested for 1. Setting `ch.ac` does not prevent fall-through to dispatch and DOB presentation. |
| 69 | `ch.aq/ag/ap` reads a two-byte length, waits for the challenge and then the asynchronous result. Failure paths dispatch 22. A completed reply returns to the response wait. External service behaviour is untested. |

The bridge reads a fixed 35 bytes after status 2. It ignores the length
value, validates the slot and can return before any rebuild bytes arrive.
Its initial_position read is a separate gate. A new browser attempt opens
a new socket. The injected state 20 input handler skips the 10/11 form
branch, so the browser’s connecting Escape is a local cancellation action.

### Python_RS transport and presentation boundary

1. OsrsClientApp.startLogin guards one connection. [sendLogin](../../web/network/serverConnection/login.js)
   opens same-origin ws/wss /game. On protocol 1 and matching revision
   welcome it sends login, username, password, NPC capability and mobile
   hint. This transport welcome is unrelated to the game interface.
   Clear the captured password on send/close. Error and login_error lead
   to close. Browser cancellation closes this attempt.
   The OPEN check drops subsequent messages on a closing socket. A
   [synthetic duplicate welcome](../evidence/browser-entry.md#isolated-wire-and-lifecycle-replay)
   caused a second send on the same open socket after the captured password
   was cleared. The current bridge sends one transport welcome.
2. [authenticate and handle_browser](../../net/browser_server.py) wait
   30 seconds for the first message, validate local name (1–20 permitted
   characters with an alphanumeric) and printable password. [NativeClientR243.connect](../../net/native_client_r243.py)
   checks CP1252, uses loopback with separate 10-second connection and
   exchange waits and sends the compatible minimal login without the full
   archive block. Offset 14 is a local presentation hint only.
   [handle_game_login](../../net/game_login.py) rejects 18 with 10, checks
   revision, account and slot and writes _login_ok before admission.
   Bridge errors 3/5/6 have explicit text, others such as 7 use generic text.
3. NativeClientR243.initial_position consumes [decode_login](../../net/rebuild.py)
   for rebuild login (25). [PlayerLoginProcess._prepare](../../engine/process/player_login_process.py)
   restores the player and initializes the build area, gameframe 161,
   login packets including variables, plugin state, scripts 626/876 and
   stats, saved settings including 876, then initial actor tick and Welcome
   decision. The bridge waits for initial position and, for bound sessions,
   validates slot/name and waits for login_ready (10-second waits).
   This allows the first packet to arrive before preparation completes.
4. login_ok supplies identity, current position, buildBase, optionChatVarp,
   walking capability, sceneryVars and welcomeScreen. Concurrent relay_ticks
   and relay_input follow. The first completion ends the pair. Finally cancel
   and gather tasks, unbind per-client state and close native.
5. handleGameMessage resets the session, applies inbound state, installs
   NPC loaders, saves remembered choice, sets Welcome/mask and scenery
   vars, then starts showPosition for an indexed square. Tick updates
   continue while pending. A later position can trigger a deferred start.
   State flow via [GameStateMachine](../../web/game/state/GameStateMachine.js)
   includes 10 → 20 → 25 → 30. Enum entries 40/45/50 do not establish
   live reconnect, hop or DOB implementation.

### When a player is admitted

[The live interruption checks](../evidence/browser-entry.md#setup-cancellation-and-admission)
distinguish five events. Only the engine publishes a player to the world.

1. [handle_game_login](../../net/game_login.py) checks duplicates before
   and after asynchronous password work, rechecks new registration,
   allocates a slot, writes the native success reply and enters add_player
   without yielding between the reservation checks and insertion.
2. [PlayerLoginProcess](../../engine/process/player_login_process.py)
   inserts the session before awaiting preparation. Exception or cancellation
   queues login_setup_failed. Success enqueues the session. The login
   handler sets login_ready in finally for WEB and MOBILE, including
   failure. Native and PREVIEW do not have this event.
3. The [interactive bridge](../../net/browser_server.py) checks slot and
   exact name after the rebuild, waits for the event, checks logged_in,
   binds browser state and attempts login_ok. It neither waits for
   fully_ready nor re-reads the player table after the wait. Input relay
   starts after the send. During setup there is no concurrent receive
   loop that withdraws the pending native login. Preview without game
   skips binding. The separate [binary gateway](../../net/browser_gateway.py)
   uses PREVIEW and a handshake after its login reply.
4. Each process pass examines up to 100 queued sessions after logout.
   It skips logged-out entries, checks slot identity, closing writer
   and EOF, then registers, sets fully_ready, occupies the tile and
   publishes session_engine_login. An exception resets readiness and
   queues logout. A still-live session starts the packet reader.
5. [Logout](../../engine/process/player_logout_process.py) marks the
   player offline and reserves removal before cleanup. The drain saves
   eligible fully_ready players and protects replacement slots by
   identity. The bridge finally cancels and gathers relays, clears browser
   bindings and closes upstream. Returning to title alone cannot tell
   whether a new account was saved. A close observed before admission
   and a close observed after admission have different outcomes.

### Order within send_login_packets

On a loaded save, apply_entity and restore_private_filter precede
send_login_packets. After IF_OPENTOP, chat filters precede session_login
subscribers (including social initialization), operation
visibility, interaction modes, varp reset, forced clientcode values, quest
values, overlays, grants and player_login subscribers. Flush changes before
2498, camera reset, 828, 5141, 626 and 876. Stats and the later run and
saved-setting synchronization must survive callback writes in order. The
second 876 follows restored values on loaded saves. Private mode is
reapplied after reset, its parent excluded from the template baseline
and its validated bits protected when the saved parent is restored.
Friend presence is an engine admission callback.

[The packed and returning controls](../evidence/browser-entry.md#packed-login-scripts-and-preferences)
show different string reads across the two 876 calls. On root 161,
handleWidgetPayload snapshots panel 171 before each call. If the script
leaves −1, its finally block restores the prior panel or inventory 3.
Keep both passes. Compare
[interface restoration](webgl-interfaces.md#login-and-restoration) and
[social delivery](browser-social.md) for their independent owners.

## From the first rebuild to a drawable scene

**E6–E8.** PlayerUpdateManager.initializePlayerSlots (`db.fc`) resets slots,
imports bits, reads 30 bits for local plane/X/Y (2/14/14), stores one active
index, then iterates slots 1–2047 excluding self, 18 bits each (2/8/8),
and returns to byte position. At slot 1 this is 4,608 bytes, then six footer
bytes. Client.readRebuildNormal (`ia.dk`) brackets the read with snapshot
hooks, consumes short-add-LE, unsigned-short-add X, unsigned-short-add-LE Y.
MapLoaderStateSnapshot.buildStaticRegions (`yd.bl`) iterates X outside Y
over [(chunk−6)>>3,(chunk+6)>>3] inclusive per axis, packed (X<<8)+Y.
The [reader replay](../evidence/browser-entry.md#independent-replays)
shows why a fixed nine-square requirement would be wrong.

1. Client.loadTopLevelMap (`nv.dr`) checks forced or changed centre, guards
   concurrent loading, captures callbacks, snapshot, plane and expanded range.
   Base per axis = (chunk−6)×8. Outside 30 apply the base and enter 25
   before starting. In 30 preserve previous snapshot and plane, mark pending.
   Root loading on the supplied path uses the injected RuneLiteMapLoader.
2. start (`rl4.bf`) submits to the loader executor. run (`rl4.run`) calls
   load (`rl4.rg`), sleeping 20 ms on a miss. Require archive 5 file 0
   terrain and 1 locations where the group exists. Keep completed inputs.
   Missing indexed data blocks. An absent group can reach missing-land
   handling. areRegionObjectModelsLoaded (`rl4.zt`) scans incremental
   smart object IDs and smart position deltas, checking interior or instance
   definitions via ObjectComposition.needsModelFiles (`oa.os`), including
   impostors under GPU flag 16. This gate concerns locations. It cannot
   ensure that the player appearance and all NPC poses have arrived.
3. Use separate candidate scene and arrays, root padding 40 each side,
   active expansion in eight-tile chunks. Expanded neighbours outside the
   normal set are best effort, requiring both files and models to use.
   Decode ordinary terrain before scenery. Missing land can get edge fill
   under the centre-Y threshold 800. Instances use template/rotation branches.
4. decodeRegionTerrain (`rl4.to`) → decodeTerrainTile (`rl4.os`) consumes
   unsigned short opcodes even for excluded tiles. Zero yields negative
   noise ×8 with world offsets 932731/556238 or previous plane minus 240.
   One reads explicit height (1 becomes 0), negative ×8 relative to zero or
   the preceding plane. 2–49 read signed overlay id, shape (op−2)/4 and
   orientation (op−2+rotation)&3. 50–81 set flags op−49. Higher values
   set underlay op−81.
5. decodeRegionObjects (`rl4.ru`) accumulates position delta−1, extracts
   plane/X/Y, shape and orientation. addObject (`rl4.ds`) and placement
   (`lk.as`) use footprint, height, static or dynamic models and collision.
   Distinguish bridge-adjusted collision from render plane. buildScene
   (`rl4.hn`) resolves floors, local lighting, blended underlay/overlay
   colour and textures, tile surfaces, bridge links and occlusion, with
   model lighting (−50,−10,−50). Reset temporary object model data and
   entity caches. Preserve the [scene trace](webgl-scene.md) for deeper
   placement, visibility and instancing distinctions.
6. Select minimum level. A normal root prioritizes the one-region outer
   ring around the ±6 chunk footprint. Compute zone bounds, extract heights
   and flags. Child callbacks differ. Root builds map render tile data
   (`client.ob`), posts PreMapLoad and invokes both loadScene signatures.
   This prepares minimap inputs, not proof of a visible minimap. For GPU
   1.13.10 compare GpuPlugin.java startup near 360, loadScene 1668, reuse
   around 1942 and swapScene 2070. Resource staging, compatible zone reuse,
   visibility, upload and draw have separate lifetimes. These are plugin
   decisions, not a general Java client requirement.
7. Client.processTopLevelMapLoader (`er.du`) can start a missing loader,
   or on isDone detach the pending reference and apply plane, base and
   completion. isDone alone does not distinguish exceptional completion.
   Client.applyCompletedMapLoader (`client.dh`) transfers draw/roof/hover,
   selection and camera terms, swaps scene, detaches old dynamics, installs
   heights, flags and collision, reconciles pending spawns and ambient sound,
   updates 104² current-plane piles, posts loaded and spawn events, clears
   loading, swaps matching callbacks, queues completion (`client.nk()V`)
   and refreshes dynamic varp state. A changed callback can force another load.
8. Wait for child and root conditions before 30. Client.doCycleLoggedIn
   (`client.in`) includes doNetworkCycle (`client.jh`) with pending map
   handling, up to 100 packets or continuation of an active group, then
   completed-load processing. Normal actor updates, interpolation, camera
   follow, interface dispatch and draws can now contribute to a frame.
   No universal guarantee of a fully posed actor on the first draw follows.

### Browser construction and display

[showPosition](../../web/game/OsrsClientApp.js) resolves the root position,
updates an existing scene or owns one pending AbortController. Stale results
are disposed. [WebGLOsrsRenderer](../../web/render/WebGLOsrsRenderer.js)
delegates to [loadScene and drawScene](../../web/scene.js). With rendererAssets
the normal cache path skips the synchronous centre fallback. The old export
path can still read a required centre and refresh borders as neighbours arrive.
[Startup resources](../../web/render/render/init/cache.js) provide WebGL2,
draw backend, shader program, avatar geometry/buffer, texture array and samplers.
takeSceneResources consumes that bundle once. Bind overlay, frame scheduler,
camera, [MapManager](../../web/game/MapManager.js), local player, NPC poses,
ground items, effects, projectiles, world entities and minimap providers.

[readSquare and queueLoadMap](../../web/render/render/streaming2.js),
[worker pool](../../web/game/worker/RenderDataWorkerPool.js) and
[RenderDataWorker](../../web/game/worker/RenderDataWorker.js) deliver square
jobs. Follow [SceneBuilder](../../web/rs/scene/SceneBuilder.js) and
[SdMapDataLoader](../../web/render/loader/SdMapDataLoader.js) through terrain,
locations, missing models, meshes, collision, material and minimap results.
SceneBuilder.readSceneFile distinguishes an unindexed hole (no missing
flag), empty indexed or unknown file (missingFile) and a thrown read
(propagated). A RangeError near the archive end can set shortTerrain.
These flags mark an incomplete square. A missing model on the rest-pose
path can also set missingModel and then incomplete. On an ordinary miss,
buildCompletedSquare clears attempt.key, still derives compact resident
data outside location updates and proceeds to terrain. The
[dispatch control](../evidence/browser-entry.md#independent-controls)
isolates that decision before any real downstream builders run.

[The fault replay](../evidence/browser-entry.md#square-fault-and-first-frame-replay)
reached a visible incomplete scene. Suppressing the indexed location
result for the player’s square removed buildings and the fountain while
the local player, terrain and walk input survived. A thrown read instead
returned to login. Of 2,964 archive 5 groups, 25287 is auxiliary.
All 2,963 maps have both files. In 427 the location file consists only of
a zero terminator. Empty scenery is valid. The injected missing return is a test
of the boundary. It does not imply ordinary HTTP failure silently loses
scenery.

### Which work gates a browser frame

1. [MapManager.update and orderStream](../../web/game/MapManager.js)
   derive a grid from position, scene base, view distance, padding,
   cache budget and available terrain. Preserve the head within its tier,
   near before other visible before offscreen. With scene-base streaming
   the near test uses at most 25 tiles. waitForVisible selects all visible
   targets. Otherwise the near set gates publication. Offscreen preload waits for
   transition completion and checks policy and outstanding work.
2. For ordinary builds the pending descriptor goes to the integrated
   map job. [SceneBuilder.buildSceneSteps](../../web/rs/scene/SceneBuilder.js)
   reads a 64×64 core with six tiles of padding on each side from as many
   as nine regions. Missing centre terrain throws. Missing outer terrain
   can use fill. A missing location result permits an empty contribution.
   The indexed file test uses membership of the requested file ID.
   Native load checks group existence. A real hole can be outside the
   planned grid and still fall inside a neighbouring job’s reads.
3. Apply terrain before locations. Rotate the footprint, sample heights
   and retain render and collision levels. Plane-one flag 2 lowers
   collision for both locations and blocked floors. Keep bridge links
   for surface choice. Resolve variable-driven alternatives, static
   and animated models, lighting and seam normals. Compare
   [placement and model lighting](webgl-scene.md#b--construction-lighting-and-animation).
   A missing rest model can leave a placement and collision without
   the corresponding drawable mesh. The combined incomplete bit
   cannot distinguish required scenery from an optional border.
4. [buildMap](../../web/render/render/streaming2.js) checks current
   window, detail, location version, revision and tracked variable reads.
   For the ordinary full job it constructs the new source from resident,
   revision and detail. It waits for materials and the requested static
   NPC loads. That wait does not cover all later animated poses.
   [Streaming](../../web/render/render/streaming.js) discards obsolete
   work and respects grid head, upload slices and batch policy before
   [installation](../../web/render/render/map.js). Cancel unused
   prepared [buffers](../../web/render/WebGLMapSquare.js) on exit.
5. isTargetGridReady checks every target. isTargetMapReady accepts
   known invalid keys or requires source, mesh,
   appropriate detail, current revision and reuse eligibility. There is
   no independent required-file or pose check. Commit the target grid,
   resolve initialWindow true, request draw. A required failure when
   every target is either ready or failed resolves false. A deferred
   retry timer does not reverse a settled initial promise.
   [waitForInitialWorld](../../web/scene.js) reselects on scene change.
   [enterWhenReady](../../web/game/OsrsClientApp.js) checks the scene,
   socket identity and OPEN before setting worldReady on success or
   closing on failure. This protects the initial entry only.
6. [Frame render](../../web/render/render/frame/render.js) draws before
   applying ready stream and queued uploads. A [held frame](../../web/render/SceneFrameHold.js)
   needs a valid prior image and lasts at most ten seconds per hold.
   It still advances upload work, clears interaction view and scene
   geometry, runs mouse-following timers and can refresh the minimap.
   Hold expiry alone cannot establish completeness.
7. In a normal draw, derive camera follow height and viewport, update
   frustum, visible maps, roof cutaway, interaction ray and projected
   geometry. Submit visible terrain and scenery, poses, effects and
   ordered translucent work. Resolve, draw overlays, present, mask
   when required, then publish the minimap. Keep [camera and minimap](minimap-camera.md)
   bridge, projection and click geometry distinct. GPU zone culling and
   depth differ from browser bounds, roof masks and LEQUAL. A placement
   occlusion flag or tile lighting shadow alone cannot prove final visibility.
   See [camera and depth](webgl-scene.md#d--camera-depth-visibility-and-passes).
8. Preserve ordinary and urgent NPC uploads, batched materials and
   dynamic location invalidation. [Actor selection](webgl-actors.md) filters by plane, view, tile
   ownership and spawn. preparePoses, actor grounding and face order
   precede local submission. NPCs additionally need a suitable installed
   bundle, usable pose or fallback and visibility. [Frame and travel checks](../evidence/browser-entry.md#draw-input-and-replacement-controls)
   separate these draws from publication. A plane change clears scene
   interactions and roof state. Entering a template scene suspends the
   ordinary grid and changes the readiness promise. Keep instance exit,
   changing destination, late jobs and stale menu targets in scope.
   [Click dispatch](../../web/render/render/interact/check.js) checks
   socket, current interaction, raycaster, map collection, area and
   selections around the asynchronous pick. Reusing an index does
   not establish spawn identity.

**Neighbour priority.** The native loader can use expanded data without
waiting for it and separately prioritizes an exterior ring. Browser
square borders feed the current build. Optional later square work follows
grid policy. [Sparse prefetch](../../web/game/OsrsClient.js) checks
logged-in state and polls for an unmasked ready scene at 100 ms intervals
after the initial zero-delay check. [Its range pass](../../web/game/Caches.js)
targets models and animations. It does not reproduce the native map ring.
The [GPU checks](../evidence/browser-entry.md#required-files-and-the-gpu-path)
also distinguish load, zone reuse, swap, draw and final presentation.

**Technique comparison.** At [TSPS main](https://github.com/RSPSApp/tsps/tree/b3e0ff077a84cf2455b571256e2b49abd96b8341/client),
game/MapManager.ts checks gatesScene, canRender(frameCount) and detail.
render/loader/SdMapDataLoader.ts drives rs/scene/SceneBuilder.ts
buildSceneSteps. render/render/frame/render.ts applies a generation
batch then takes a prepared queued map. Keep Python_RS revision-aware
resident checks, cancellation and incremental uploads. Neither browser
defines the native model gate.

### Ground piles and completion signals

Client.updateItemPile (`client.re(Ldf;III)V`) delegates to
GroundItemPile.updateItemPile (`lc.ev(Ldf;IIIB)V`). Select the most
valuable stack, accounting for stackability and the maximum-count
case, then up to two other distinct IDs. [Browser visibility](../../net/browser_server.py)
filters by observer, area, zone, plane or deck. [GroundItemStore](../../web/game/data/ground/GroundItemStore.js)
preserves stack identity and orders the top value for the
[menu](../../web/render/render/interact/check.js).
refreshGroundItemMeshes supplies all stacks to [GroundItemMeshes](../../web/render/render/draw3.js).
The [draw loop](../../web/scene.js) uses quantity variants, sample plane,
surface height and depth. The [five-stack control](../evidence/browser-entry.md#draw-input-and-replacement-controls)
found different draw eligibility. Preserve menu and server targeting
independently of any future display decision.


The native [MAP_BUILD_COMPLETE](../../net/protocol_defs_r243.py) is
opcode 61 with zero payload. [Input processing](../../engine/process/player_input_process.py)
admits it even during Welcome and publishes map_build_complete. The only
production subscriber found is [ConstructionPlugin._on_map_built](../../content/skills/construction/construction.py).
It requires a pending house, closes its loading overlay, plays the entry
sound and applies nexus overrides. Browser house ticks instead call the
same operation for a pending in-bounds browser occupant once root_scene is
`(None, active.region.uid, True, True)`. [Build area processing](../../engine/process/player_build_area_processor.py)
sets that tuple after queuing the pinned region rebuild. This says nothing
about GL completion. Neither route gates ordinary login or Welcome on an
acknowledgement. Preserve the house distinction without adding an entry wait.

## Welcome through the first interaction

**E8–E9.** There is no distinct Welcome game state in the traced path.
Client.processServerPackets (`client.jz`) receives top/sub changes, including
bulk paths. WidgetDefinition.loadInterfaceInternal (`lm.gc`) and Widget.decodeIf3
(`lw.aj`) supply definitions. Compare WidgetInteractionHandler open and
on-load operations (`pb.ao/at/au`) and action dispatch (`dp.ax`, `lt.fh`).
The client owns decoding, script execution, layout, input and drawing.
A server selects eligibility, mounts and content. A stock live-service
packet schedule cannot be deduced from the interface archive.

| Boundary | Native path against this server | Browser path against this server |
|---|---|---|
| Eligibility | [welcome_screen](../../content/interfaces/welcome_screen.py) after actor tick. New accounts, mobile, preview, selected Wilderness areas and saved Fight Cave runs bypass. | Same decision supplied via login_ok. No second client decision. |
| Installation | Transfer gameframe panes to 165 and mount 378 at 165:40. State 30 processing can dispatch after the initial build. | Root 378 replaces the gameframe. Tick relay and asynchronous widget preparation can progress during 25. updateWidgetsOverlay refuses presentation before worldReady. |
| Content | 378:0 init 312, including 4729,1188 and key setup 2350. Text 6, Play 72 with label 77, hover 2810 and op 489, banner 76 via 1207. Check varps 261/1781, timer 4220 and sound 2266. | OsrsClient widget preparation, CS2 repository, open listeners, transmits, text and event grants. Packed script and VM checks cover a subset. See the [injected font comparison](../evidence/browser-entry.md#membership-panel-geometry). |
| Visible | The viewport remains mounted behind the modal. Normal logged-in processing can continue. Exact covered pixels, camera steps and draw suppression remain unverified. | presentGame hides login and enters 30. The overlay is visible, worldImageMasked conceals scene output. Actor ticks and scheduled scene work can continue. Optional sparse prefetch remains gated. |
| Input | [PlayerInputProcess](../../engine/process/player_input_process.py) blocks gameplay before plugin dispatch. Allow operational traffic, Play, Escape or banner op 1 and applicable native modal close. | Widget input is available. Walking/world actions are gated. No walk from the sampled masked click. Full hotkey and menu coverage remains separate. |
| Dismissal | Close 165:40, restore the saved root and move current panes once. | Replay overlays, modal/grants and ranges. Wait for 161 with 162 at 161:96 and 163 at 161:93. Clear mask, request draw and focus canvas. Direct entry also checks mounts. |

[Delayed opens and dismissal](../evidence/browser-entry.md#welcome-mounting-and-release)
show why the state number, requested root, installed mounts and actual
image need separate checks. [WidgetManager](../../web/widgets/WidgetManager.js)
sets the root ID before awaiting group preparation. It rechecks the
request token before activation. An interrupted preparation left no
scene or visible root in the tested case. During Welcome the world
still drew and animated. Removing hidden draws or a chat mount wait
could change first input, resources or script order.

[Matched images](../evidence/browser-entry.md#matched-welcome-images)
showed the same membership clipping under both hosts in the browser.
At matched geometry the injected font also overflows the parent. The
browser further clips type-4 text to the child intersection, including
the outer lines of 378:66. A wider clip alone cannot fit nine lines
in this panel. Keep the shared interface owner involved in any change
to text, clipping, hit bounds or damage redraw. A live RuneLite pixel
comparison remains separate from these controls.

Preserve [shared Welcome behaviour](webgl-interfaces.md#login-and-restoration).
First truly playable means the intended current scene, actor and interface
are visible, focus and picking agree with that scene, a movement command
works and no prior account input can execute.

## Lifetime and ownership matrix

| Boundary | Reference ownership | Browser ownership and reuse constraint |
|---|---|---|
| Start and title | Cache files, preferences, audio, registries, empty root and title assets. | Page, pool, cache generation, title DOM, persistent storage, client config and initial GL bundle. Reuse only on compatible generation, settings and context. |
| Failure before login_ok | Login socket, response state, retry counter, title retained or re-entered. | sendLogin closes, closeSession checks identity and resets UI even before a scene exists. Browser name may remain. Never reuse secrets or an old connection. |
| Success and construction | Reset client state, slots and focus, candidate loader owns scene until publication. | resetSession creates client and NPC state, clears widgets, assigns vars. Pending controller, workers and uploads can outlive a request. Validate owner at completion. |
| Welcome | Server return root, modal, script listeners, live view. | Same scene under mask. Session mounts and input use page-owned manager and overlay objects. Preserve ticks and script order. |
| Play | Primary view, live actors, transient effects, piles, camera and interface parents. | Meshes, animation poses, NPC bundles, effects, minimap floors and picks depend on scene/settings. Immutable cache bytes can outlive them. |
| Walking and region change | Changed centre triggers replacement, old dynamics detached at apply. | MapManager target/active sets, revisions, held frame, invalidation and eviction. Reuse only compatible detail, borders, variables and materials. |
| Plane change | Plane-dependent piles, bridge, render and visibility state. | scene.update resets NPC bundles, interactions and roofs on plane or world-entity change. Recheck camera height and minimap. |
| Teleport | Rebuild or reposition depends on centre and force. | View jumps and replacement grids can race updates. Never accept prior picks or meshes on position alone. |
| Instance entry and exit | Snapshot, template rotation, distinct child/root callbacks. | [Instance path](../../web/render/render/instance.js), instance readiness, template meshes and deck state. Invalidate placements even when source data is reused. |
| Hop | 45 and World.setWorld. Membership and beta changes invalidate assumptions. | No verified live path. Never carry private UI, host, vars, entity IDs or stale membership products into a different world. |
| Loss and reconnect | Client.handleConnectionLost (`xf.bg`), state 40 and separate reconnect payload or logout. | closeSession returns to title/form. A new login is a new session. Server rejects 18. |
| Logout | Client.logOut (`iy.ay`) closes, Client.clearAllCaches (`lv.bf`) clears selected repositories, WorldViewManager.clear (`cr.on`) retains the cleared primary, WorldView.clear (`df.pf`) clears contents. Slots reset before 10. | closeSession clears camera, sound, minimap, widget/loc state, visible actors, contacts and mask, aborts pending work, disposes scene and clears frame. Page resources survive. Verify late script jobs and ownership of retained state. |
| Subsequent login | No ordinary repeat of the entire archive bootstrap. Cleared products can decode again. | resetSession calls resetWidgetSession again. loadScene on hasLoadedScene calls pool.initCache without cacheFiles. Pool advances epochs, cancels poses and queued jobs. Worker closes sparse coordination and replaces state. Startup GL bundle has already been consumed and deleted with the prior scene. |
| Shutdown | GameEngine.kill (`uu.ahq`) → Client.shutdown (`client.iv`), task closure and final hook. | Scene disposal removes resize callback, queues, maps, effects, buffers, textures, samplers and program. Pool termination, worker failure, startup disposal and page unload are distinct. Forced context loss persisted in the sampled interval. Page reclamation remains unmeasured. |

The [same-page replay](../evidence/browser-entry.md#same-page-and-account-changes)
confirmed that the two later scene initializations omitted cacheFiles
even with the original page intact. The worker module’s initCache closes
sparse coordination and passes an undefined reader into the new factory.
CacheIndex then defaults to fetchGroup on non-preloaded misses. Preloaded
data and completed squares can still succeed. This explains why a working
second login does not demonstrate retention of the original cache binding.
The four-login test creates a new page each time, so it cannot cover this
transition.

### Native return, transfer and shutdown

Client.logOut (iy.ay) closes the packet writer before clearing products
and world views. WorldViewManager.clear (cr.on) runs removal callbacks
and stops ambient sound. It can reinsert the same primary at key 0.
WorldView.clear (df.pf) clears active IDs, actor and entity tables,
effects, spawns, ground items, scene and collision. It does not assign
every field such as base, map regions or heights. Slots, input and audio
are reset before state 10. The title initializer can reuse already loaded
art. On a fresh initialization its JS5 mode change uses the existing
connection where available. Interface parents, transient Varcs, friend
state and containers also have **later** reset work in
SecureUrlRequester.resetClientState (uu.ai) on ordinary success.
Failure returning to a form does not imply this sequence.

Client.clearAllCaches (lv.bf) resets definitions, models, item sprites,
hit splats and fonts, map and entity icons, params, varps, DB products,
player compositions, animated data, chat heads, widget products, texture
provider, scripts and head icons. Conditional file clears include animation
and skeleton data, title, scripts, config, DB, defaults, fonts, widgets and
metadata, effects, jingles, maps, tracks, models, patches, sprites, textures,
samples and overview archives. Clearing decoded files preserves a different
layer from clearing archive groups, JS5 queues or DAT2. This is no precedent
for indefinite model residency across accounts.

During play Client.processPendingMapLoads (`client.pv()V`) can promote a
completed replacement and change state **before** packet dispatch.
Client.processCompletedMapLoadInternal (`client.ws()V`) can then run
**after** a logout or hop handler returned false. The
[packet-loop trace](../evidence/browser-entry.md#native-entry-and-exit-dispatch)
bounds a possible stale apply. It does not establish a stale frame or a
requirement to publish one. Keep the initial loader, child processing,
replacement, logout, network loss, connection transfer and final shutdown
distinct. Timed logout intent can change loss into logout. Otherwise state
40 can retain a detached socket and use a separate response-15 slot reset.
A hop closes the socket and selects the world in 45. Neither is the browser
return-to-form path.

GameEngine.kill (uu.ahq) is terminal and guarded. Client.shutdown (client.iv)
writes dirty Varcs, stops mouse recording, closes packet output, releases
input and PCM, closes JS5, requests disk worker shutdown, closes the URL
requester and cache files and requests executor shutdown. Queue clearing
does not guarantee every pending write finishes. Frame exit can precede task
closure. Connection teardown, loader completion, client kill and plugin
shutdown have separate owners. In GPU 1.13.10 an invalid frame cannot be
blitted from the cached scene target. Dropping below loading invalidates it
without destroying the entire renderer. Removing a child frees its context.
The root follows replacement or plugin shutdown. Reuse depends on the active
state, instance templates, neighbours, initialization, dirty zones and roofs.

### Page and cache lifetime

Follow [OsrsClient](../../web/game/OsrsClient.js) from initCacheSystem,
initWorkerCache and prepareCache through the [pool](../../web/game/worker/RenderDataWorkerPool.js)
to the [worker](../../web/game/worker/RenderDataWorker.js). There are three
distinct layers of reuse.

| Layer | Owner and invalidation | Consequence on return |
|---|---|---|
| Bytes | Caches.js checks schema 5, revision and cache. The DAT2 cache name includes revision, cache, length and version. Full stored data requires policy and matching length. Sparse uses sector presence, ranges, stored reads and queued writes. Shared memory requires isolation and excludes Safari and iOS. Manifest/group fallback still works without files. | Logout does not evict CacheStorage. The idle prefetch timer checks state, mask and grid before beginning. Once started the page has supplied no session cancellation to the background transfer. A changed version, denied storage and unavailable sharing are separate cases. |
| Page readers | initCacheSystem closes the previous channel and unsubscribes its chunk callback on replacement. A store-backed fetchGroup closes over store and JS5. Config, definition, model, animation, sprite/font, widget, script/DB, audio, renderer and map repositories can capture readers or cache their own products. getSpriteCache also keys on manifest identity. | The page keeps the same pool, cache, coordinator and subscriber on session close. Shared requests are served through the page range client and broadcast completion or override. A new fetchGroup property alone cannot rebind earlier captures. No supported live generation switch was established. |
| Worker readers | Initial indices, preloaded groups and transparency are accompanied by a fifth files/sparse argument when available. Full files use a store. Shared sparse uses WorkerJs5Coordinator and page chunk posts. Without a channel the sparse worker builds its own Js5RangeClient and persistence. Without files CacheIndex defaults to HTTP for misses. | The first scene consumes the startup preparation. After hasLoadedScene is set, even a later failure can leave the next scene on the four-argument path. That path closes the worker coordinator and replaces the factory without its store. Page readers stay bound. Neither a valid local hit nor selective HTTP success proves equivalent ownership. |

On replacement, old coordinator waits reject. CacheIndex.read can fall
back to HTTP even for that old request. A **new** direct fetchGroup miss
bypasses the read catch and its httpFallback counter. Range validation,
group coalescing, foreground priority, overrides, persistence and the
coordinator timeout are independent of scene abort. A post to a closed
page channel can be dropped. Chunk fan-out errors are ignored.
addCacheChunk has no generation field. Without a sparse store,
earlyDat2Chunks collects by index until the next init consumes or discards
the entries. This permits late data to need validation. No mixed generation
was observed. See the [same-worker control](../evidence/browser-entry.md#same-worker-replay).

CacheFiles.openCache tries CacheStorage, then IndexedDB, then memory.
Its fallback database caches an opening promise, resets on rejection and
lacks the separate blocked/versionchange handling of MapSquareCache.
Js5Persistence merges pending runs on a timer and serializes range writes.
A persisted range is different from a full DAT2 entry. Neither page exit
nor logout guarantees that queued writes finish. Js5RangeClient can
disable unsupported ranges and reject queued groups. Its fetchRange has
no scene signal. The separate settled wait does not cancel HTTP.

The worker module retains its square store and SdMapDataLoader.
initWorker replaces workerState and its loaders, NPC pose job, animation,
texture and tile owners, clears actors and requests abort of in-flight
loads without waiting for them. The chunk WeakMap is keyed by state.
runSceneLoad captures the loaders it clears in finally, with an ordinary
loc-update exception. Completed hits can bypass that scope. These controls
do not isolate every later read of mutable module state.
MapSquareCache uses separate square 14, terrain 67 and completed v1
namespaces. The completed key includes reference hashes and build inputs,
not the DAT2 ETag. Exclusions, selector reads, materials, volatile actor
refresh and completeness still matter. IndexedDB open failure, blocked
upgrade, versionchange, aborted transaction and eviction differ from
resetting memory. A blocked square open disables that instance's storage
and closes a delayed success. A version change closes and resets the
opening promise. A repeat hit cannot establish safe persistence after a
changed input or an interrupted write.

### Requests, cancellation and failure

| Path | What settles or survives |
|---|---|
| Pool | Constructor failure disposes created members. initCache advances map and pose generations, cancels pose consumers, clears reservations and affinity and rejects waiting jobs. Policy and initialization go directly to all members. A rejected Promise.all does not roll back siblings. Brightness has separate synchronization. |
| Loads | Square affinity, priorities and actor pins affect queued map, terrain, model, minimap, animation and actor work. Aborting queued work removes it. Dispatched cancellation rejects the consumer and posts cancelLoad. The descriptor remains occupied until the original request settles. Worker controllers are per load ID, checked before transfer and removed in finally. A transferred buffer, a delivered reply, a valid upload and an installed draw are distinct. |
| Poses and tiles | Pose abort or 3 s timeout settles the consumer. A reservation can last until reply, failure or reset. Reservation identity protects replacements. Worker zero serves the world map. Pool epoch, job abort and image/area checks reject old tile results. setVars lacks that epoch. loadScene resends the captured vars after awaiting init and **before** checking abort. A late update can replace the map icon selector input independently of scene publication. |
| Failure | A worker error stops that member and rejects pending requests. The descriptor remains in the pool with a sticky failure. Later direct requests reject and scheduled work can still select it. No general deadline for a silent worker or message decoding failure was found. The 30 s sparse coordinator timer is narrower. terminate rejects queued work and stops members. Ordinary logout never calls it. A member error, silent loss, explicit termination and partial GL failure need different recovery controls. |

The worker dispatcher has several callers with distinct release rules.

- render/render/streaming2.js queues square, map and terrain work.
  instance.js and worldEntity.js share instance-terrain. SparseRetry.js
  checks abort around one pass and balances scenePasses. The dedicated
  scenery-animations dispatch is exercised by tests/test_web_scenery_animation.mjs
  in the repository. Normal combined builds also carry scene tracks.
- prepareCache queues default-avatar. PlayerRenderer requests worn-player
  or npc-model under entry controllers. GroundItemMeshes and SpotAnimGpuCache
  recheck signal and entry after model and material awaits. A live error
  can set a 3 s retry. HeadingIndicators uses the client's main model
  loader. An all-worker reset cannot account for those main-thread reads.
- scene.js requests npc and possibly npc-geometry. npc_pose_cache.js
  re-exports AsyncNpcPoseCache operations. NpcInstanceFlushController
  serializes snapshots. clearLocal drops the pending snapshot and retry
  timer without retracting a dispatched send. Scene disposal marks disposed
  before releaseNpc, so the normal forget-actor message is skipped.
  Actor bindings, affinity and the last instance snapshot can survive
  until worker reinitialization.
- GameRenderer.clearMinimapSources replaces the **requests** WeakMap.
  The source WeakMap is still keyed by square. requestMinimapFloor checks
  manager, attachment, previous floor, request identity, signal and
  brightness. A one-second retry checks currency. WorkerPaletteSync seeds
  on startup and debounces changes for 250 ms. It redraws only for the
  current generation after success. A failed send is swallowed after
  recording the requested gamma. Check actual worker colours on recovery.

### What clearing releases

[closeSession](../../web/game/OsrsClientApp.js) ignores an old socket.
It resets camera targets, sound, minimap requests, floors and scenery,
widgets and loc updates, hides the overlay, clears the mask and entry
flags, aborts pending construction and detaches the renderer. It disposes
the current scene, clears the frame and follow focal point, position,
visible player/NPC collections, contacts and app scenery vars. It returns
to title or form. This is **visibility and ownership change**. The old
name, client state (including effects), NPC ECS, decoders and types, ground
items, world views, entity IDs and client-side variable state can still
be referenced. On login_ok resetSession replaces the session stores,
clears hints and entity locs and resets modes. The app then assigns the
new name, state, vars and position. Retention alone establishes neither
a memory leak nor display to another account.

- resetWidgetSession stops the widget clock, writes dirty Varcs, clears
  map images and widget groups, replaces queue and CS2 token, chat,
  inventories, predictions, stats, viewport and transmit state. A rebuilt
  VM shares context repositories and gets a new variable manager.
  The original clientVars field remains referenced.
  prepareLoginScreen restarts ticking on return to title. On success
  Welcome, a moved root with parents or a completed submount can start it
  again. setRenderer separately controls the player timer and NPC owner.
  Thus the two resets straddle live work.
- WidgetManager and OsrsClient check request, mount, loop and session
  identities. WidgetActionRouter can retain a successful pendingRoot
  compared by identity. WidgetInteractionController has separate held
  and pendingPress state and pointer release checks. Hiding a canvas is
  insufficient evidence that every press settled. Already running
  listeners, lookup awaits and plugin promises
  need their own guards. A rootless lookup can compare two undefined
  requests across reset. A pending ground marker clipboard action can
  write through the current client. See the
  [delayed controls](../evidence/browser-entry.md#delayed-writes-and-failure-controls)
  for the normal mounted counterexample and the limits of these probes.
- WorldMapImageCache clears tile images, textures and icons and cancels
  jobs. WorldMapController, its state and composite texture cache have a
  longer lifetime. Group 595 open/close can cancel input. Reset alone
  does not recreate the controller. Composite loading uses a per-area
  pending sentinel and a later callback. Failure can leave a null entry.
  Login and composite ImageBitmaps close in finally. No production object
  URL creation was found under web. DOM images, decoded products and GL
  texture references still have owners.
- WidgetsOverlay.setVisible(false) stops scheduled paint and clears hits
  and menu state. The widget canvas, GL renderer, sprite/font/item texture
  cache, 2D models, chat heads, animation callbacks and resize observer
  persist. The combat overlay belongs to the scene. Page input, idle,
  keyboard, fullscreen, resize, plugin/config, sidebar, FPS, font and
  title-motion subscriptions persist. RuneLite.start retains its first
  client, state and tick bridges. EventBus discovers `on<EventName>` methods
  through prototypes. GameContainer returns cleanup which
  the page does not retain. Sound effect clear invalidates playback and
  stops sources. Title music is gated on state and gesture. The audio
  contexts survive. VarcPersistence pagehide/beforeunload flush is no
  general disposer. No complete app teardown or back-forward cache
  restoration contract was found.

### Scene and context ownership

[showPosition](../../web/game/OsrsClientApp.js) keeps one pending controller.
A late returned scene is disposed if aborted. Identity protects the pending
slot. [loadScene](../../web/scene.js) links cancellation, while drawScene
takes or creates the [startup resources](../../web/render/render/init/cache.js)
and binds the combat overlay. Normal disposal signals cancellation, wakes
waiters, clears instance/deck state and local NPC batches, cancels streams
and pending uploads, drains upload waiters, removes controls, scheduling,
visibility and resize work, and detaches matching map, interaction and pick
state. It releases map meshes and VAOs, combat, player, heading, effect,
pile and NPC products, buffers, samplers, textures, draw backend and
program. Held frame attachments have their own clearSceneFrame owner.
The next scene can recreate resources even with a valid context.

Startup disposal can release only products already assigned and still
held there. Indexed remapping is initialized later on the draw path.
Once resources are taken, a throw before drawScene returns its disposer
leaves only partial cleanup. Aborting the signal does not issue all GL
deletes. Frame scheduling can continue after a draw exception until
disposed. No production lost/restored handler was found for these canvases.
PerformancePolicy's disposable probe and profiler observation do not
restore a playing context. A reload, same-page retry, explicit loss,
browser destruction and hardware reset carry different guarantees.

### Other callers and server ownership

index.html loads OsrsClientApp.js directly. app.js is a separately served
import of the same module. The terrain and immersive-roof
profilers use nonphased initCache and call viewport setup directly.
scene_hooks matches source text. Shared-scene tests and offline
export_scene.mjs also use direct paths. The latter passes a **fetch
function** as argument five to renderDataWorker.initCache, bypassing the
pool message and sparse setup. The server can serve an exported manifest
and square JSON through scene_dir while supplying available cache indices.
The manifest-only and center-square branches are therefore live
compatibility surfaces. No deletion follows from absence on the default page.

Requested logout passes widget validation and area/combat policy. EOF
can queue removal independently. A normal relay logout_response, binary
preview acknowledgement, connection closure, removal and successful save
are different events. PlayerLoginProcess checks a predecessor and can call
save_before_relogin before loading its replacement. A failed write is
not transactional rollback. Shutdown unwinds the browser listener and
native server, handlers, world and store. Static terrain, scenery and
collision preparation belongs to the server launch, outside page, account
and renderer lifetimes. The [ownership evidence](../evidence/browser-entry.md#server-and-alternate-callers)
also separates TSPS browser techniques from revision behaviour.

## Discrepancy inventory

Read each ID with its section
above for the execution path, the [E-number and declarations](../evidence/browser-entry.md#control-flow-checks)
for direct and injected evidence, and the [stage table](../plans/browser-entry.md#implementation-sequence)
for dependencies, retirement, risk, acceptance and tests. High means a
direct branch or bounded replay, medium indicates an inferred downstream
effect, and open means the observation needed to decide is missing. Costs
below are expectations only. Browser-specific requirement and intentional
improvement are preservation decisions.

| ID · stage | Classification · confidence | Revision → browser owner and difference | User effect and possible cost | Decision and unresolved check |
|---|---|---|---|---|
| A1 · S2 | Browser-specific requirement · high | E1 uu.run/Client.setUp → OsrsClientApp and OsrsClient tick loop, DOM, RAF and audio unlock | Tab suspension and gestures affect first sound and input | Preserve separate clocks. Check resume without duplicated listeners or bursts. |
| A2 · S2 | Incorrect execution order · high | E2–3 an.av → runPhasedLoading uses cosmetic phases, title before config and delayed effects, CSS hides initial progress | Blank interval or misleading readiness, serial waits | Expose actual readiness and failure. Verify early progress before art and first input after prerequisites. |
| A3 · S3 | Intentional improvement · high | E2 vu.ao/vv.rd → Caches and initCacheSystem use sparse versioned range persistence | Repeat title avoided the large range. Missing bytes still cost requests | Preserve conditional delivery. Check changed index, denial and fallback. |
| A4 · S3 | Partially matching · high | E2 archive validation → loadCacheFilesAuto eager map extent | Cold transfer can delay unrelated title work | Separate validation need from range policy. Prove first demanded square and fallback before changing eagerness. |
| A5 · S3 | Incorrect execution order · medium | E3 xg.ao/xo.al → prepareCache awaits overview work and a default avatar | Optional overview or model failure can hold the form | Verify dependency and first-use races before deferral. No guessed spawn. |
| A6 · S3 | Partially matching · high | E3 cr.ao/df/eu → resetSession reserves state, drawScene creates root-dependent stores later | Extra post-login allocation possible, copying empty Java arrays would cost memory | Reuse only demonstrably independent state. Check camera and minimap first-use placement. |
| A7 · S3 | Partially matching · high | E3 an.av/fk.at/ef.ao → loadFonts, initCacheDependent, initTextures and HeadingIndicators | Different font set, palette timing, heading models on demand and deferred material uploads can move work into play | Test brightness, glyphs, sprite availability and first heading. Do not prebuild every pose. |
| A9 · S3 | Matching · high, bounded | E3 Rasterizer3D.buildPalette → ColorUtil.buildPalette matched all entries at three gamma settings | No CPU colour difference in these controls. Rebuilding unchanged palettes adds work | Keep current algorithm. Verify live brightness propagation separately. |
| A8 · S2 | Unnecessarily duplicated · high | E1–2 client.id/uu.ahq → initCache and prepareClient both terminate on inner failure, earlier failures differ | Termination is guarded. A constructor throw bypassed failure presentation while init errors reached ERROR | Consolidate only overlapping finalization. Replay construction, delayed replies, manifest failure and reload. |
| A10 · S3 | Partially matching · high | E3 dx.ak/ag/af → VarcPersistence and VarManager restore a narrower set, flush at different times and share a browser key | Denial can restore older values. Recreating the manager discards transient data | Preserve the 876 passes and packed persistence flags. Verify actual typed consumers before extending the format. |
| T1 · S1 | Incorrect · high | E4 qx.ar/ex.ab → createLoginRenderer keyboard dispatch | Enter at title and Escape in form failed observed routes. No meaningful performance cost | Implement local routes without double submit or trapping assisted input. |
| T2 · S4 | Missing · high | E4 gu.al/qx.ar → SHOW_CLIENT_LOGO false, loadTitleLogo default only | Absent identity and variant cue, unnecessary phase | Derive supported variant from configuration. Verify fallback assets. |
| T3 · S4 | Partially matching · high | E4 qx.ar → assets, titleScene and style.css | Wide mirror exists. Box, button and mute geometry, cursor, text and clipping differ. Resize can repaint | Compare logical baselines, hit edges, motion and mute. Retire impossible selector after coverage. |
| T4 · S4 | Missing · high | E4 ex.ab → LoginState and form only remember after success, no hide | Name retained on cancellation. A rejected login leaves the saved name in storage after unchecking | Verify clearing and masking on form, connection and shared machines. Preserve local rules. |
| T5 · S5 | Browser-specific requirement · high | E4 nv.av/lr.as → openForm handles local creation and ordinary sign-in | No account portal trip. Local validation differs | Retain local creation and autocomplete. Never redirect local credentials to external accounts. |
| T6 · S5 | Missing · high | E4/E6 bx.az → LOGIN_ERRORS and show(form) flatten failures | No distinct retry, restriction or help presentation. Repeated attempts possible | Cover emitted codes first. Gate OTP, terms, recovery, migration, DOB and launcher paths on actual services. |
| W1 · S6 | Missing · high | E5 wf.sv/wo.ac → main native provider only | No title control. In-game 69:0 reaches unsupported list opcode 6500 | Bind only truthful configuration. Verify failure, empty list, keyboard and actual row states. |
| W3 · S6 | Incorrect · high | E5 pr.bu → registerClientOps MAP_WORLD returns 301 against configured world 1 | Friends header showed 301. W1 blocks the group 69 selector. Twelve packed readers | Social 2A owns the shared source. S6 verifies integration and current-row styling. |
| W2 · S7 | Missing · high | E5 pp.aa/client.jz → fixed sendLogin, no selectable hop route | No host switch, warning, membership refresh or beta cycle | Require real routing and transfer first. Persistent selection open. |
| L1 · S5 | Browser-specific requirement · high | E6 client.ie → sendLogin/authenticate/NativeClientR243.connect | Fixed 35-byte read after status accepts a changed length. login_ready can precede admission | Preserve local framing. Verify length handling, retry and late results against the split controls. |
| L4 · S5 | Partially matching · high under controlled delay | E4/E6 ex.ab skips form Escape in 20. Browser returnToStart closes the socket while handle_browser can still finish binding | A new player was saved after Escape when the write was held across admission | Preserve cancellation and server authority. Verify closure before and after admission, unbind, save and retry. No guarantee of rollback from UI state. |
| L2 · S7 | Missing · high | E6/E9 client.ie/xf.bg → closeSession and handle_game_login reject continuation | Disconnect requires a fresh build | Keep clean return. Require independently supported reconnect before exposing retry-as-resume. |
| L3 · S8 | Matching · high, bounded | E6 db.fc/ia.dk → rebuild_r243 and decode_login | Injected readers recover the generated ordinary local coordinate and footer | Preserve this case. Other planes, active neighbours and partial packets require separate coverage. |
| B1 · S8 | Incorrect under controlled fault · high | E7 rl4.rg/zt → buildCompletedSquare clears the cache key but publishes a compact resident through buildMap | Missing core locations reached first unmasked output and input. Thrown reads returned to login | Distinguish required input, unindexed holes and optional borders. Keep valid cache reuse and test missing models separately. |
| B2 · S8 | Partially matching · high | E7–8 client.dh → MapManager and enterWhenReady precede later draws and picks | Local samples preceded NPC submission on direct entry. After Escape a frame with NPC samples preceded minimap hit geometry | Preserve incremental uploads and holds. Establish which visible poses and input must coincide before changing release. |
| B3 · S8 | Partially matching · high | E7 rl4.rg → orderStream and startSparsePrefetchWhenSceneReady | Native outer ring, browser border reads and deferred model and animation ranges serve different work | Keep foreground ahead of optional work. No travel cost inferred. |
| B4 · S8 | Browser-specific requirement · high | E8 client.nk()V → Construction uses root_scene on browser house ticks in place of packet 61 | House overlay release can precede presentation. Ordinary login has no such gate | Keep entry independent. Verify house overlay timing in its owner before changing the signal. |
| B5 · S8 | Partially matching · high on selection | E8 client.re/lc.ev → refreshGroundItemMeshes passes all visible stacks | Five mesh callbacks including duplicate IDs versus three distinct native display slots | Compare overlap and surface height with scene owner. Preserve menu and pickup targeting. |
| U1 · S9 | Partially matching · high | E8–9 pb.ao/at → updateWidgetsOverlay uses replacement 378 and a scene mask | Scene draws and animation continued behind Welcome. Matched browser hosts looked alike | Preserve one server eligibility decision, live viewport and return path. No proof that hidden draws can be skipped. |
| U2 · S9 | Partially matching · high at matched geometry | E9 gh.at/abq.bh → renderWidgetTree clips text to child bounds. Restoration checks 161 and both chat mounts | Child clip removed 202 additional foreground pixels at 378:66. Focus returned before minimap geometry | Separate paragraph overflow from clipping. Preserve mount guards. Check native composition and damage redraw with interface owner. |
| R1 · S10 | Incorrect · high | E2/E9 vv.rd/cr.on → loadScene repeats pool.initCache without files | Same worker made direct group requests after both returns. Extra bytes and delay unquantified | Scene 3A owns binding. Check full, sparse, private and no-store cases plus version change and early chunks. |
| R2 · S10 | Partially matching · high on repetition | E9 client.iv/iy.ay → closeSession and resetSession both reset widgets. Scene GL products are recreated | Live title work intervenes. Reuse could preserve stale state | Keep both until equivalent invalidation, callbacks, compatible contexts and a measured benefit are proved. |
| R3 · S10 | Incorrect under controlled failure · high | E9 uu.ahq/client.iv → stopped pool member, partial scene construction and unhandled GL loss | Retry failed after worker error. Loss left the session active. Explicit deletion differed on a forced throw | Scene 3E owns recovery. Check silent loss, rollback, context policy, listener teardown and settled memory. No confirmed permanent leak. |
| R4 · S10 | Intentional improvement · high | E7–8 client scene build → start_server prepares static collision independently | Avoids per-login server world preparation | Preserve server, packed readers, optimized terrain, scenery, workers and collision. Verify unchanged launch and movement. |
| R5 · S10 | Incorrect under controlled delay · high on dispatch | E8–9 client.pv/ws/iy.ay → loadScene sends old map vars after cancellation. Widget lookup and plugin callbacks can cross reset in synthetic cases | Late work can target a replacement owner. Ordinary disclosure or wrong pixels unproved | Guard each mutation at its owner. Coordinate scene 3E and interface checks. Preserve valid title work and persistent preferences. |
