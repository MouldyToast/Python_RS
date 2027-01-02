# Browser entry evidence for revision 243

Use with the [chronological comparison](../reference/browser-entry.md) and
[open investigation](../plans/browser-entry.md). These are bounded checks,
not visual acceptance or performance measurements.

## Provenance

Python_RS source control `3a2de5523392fea235a8cd743715537ca1a3753c`,
tree `25432444c848b889de45ff1eae7d5c0b80bfc8ad`, branch
`rev243_pure_python`. The revision symbol tree is
`00342ee959371f6bf50897652a868586bca5d446`. No server behaviour is inferred
from the client alone. The reference is the supplied injected build. Where
RuneLite replaces code, a separate uninjected executable path has not been proved.

1. Compare SHA-256 with [cache inputs](cache-readers.md#inputs-and-reproduction)
   and [GPU controls](webgl-controls.md). Verified named.zip `d9a12288`,
   D2 r243.zip `b32fee18`, injected JAR `61a4e006`, mapping methods `e761f263`,
   candidates `b07183af`, packed 2796 ZIP `3d8b8dac`, DAT2 `0518d2aa`
   and GPU 1.13.10 `e70ac1fb` against the full digests there.
   Uncompressed path sets and bytes agreed for all 2,499 named files.
   D2 `tools/verify_bundle.py` passed 4,611 digests, 32 JARs, declaration
   checks, 14,184 current links and both readable JARs. Use the D2
   handoff over historical notes. No regeneration or matcher run.
2. On OpenJDK 21 use `javap -p -s -c -classpath input/injected-client-1.13.10.jar`
   followed by the raw class names below. Resolve named leads with the raw
   descriptor and exclude null-only receivers. BCI means bytecode instruction
   offset within that exact method. Follow branches, not ascending offsets.
   Lines in the tables are 1-based declaration starts under the mapped
   package in named/src and in direct/RAW.java. The last BCI is a quick
   version check, not proof of reachability. A dagger marks a descriptive
   name. Use the operation and raw identity even for named methods.
3. For packed checks use a fresh CacheStore and ArchiveIndex.parse with
   read_group_files from [cache_store.py](../../api/cache/cache_store.py).
   SHA-256 of the raw 255/2,5,7,8,9 reference groups agreed with
   [game-cache.json](../../web/game-cache.json). Archive 23 is absent
   in this disk snapshot. Do not make it an unconditional browser dependency.
   For the enabled GPU path use the supplied GpuPlugin.java and DrawCallbacks.java,
   separate from the injected client. Check the archive's SHA256SUMS.

The comparison also covers the documentation-only fast-forward to
`549e1f335591be16638e40d68264596cc09b8be2`, tree
`96300a2c9cebeac2134579a6c9753a1eb2231d7e`. The production and test
trees did not change between those commits.

## Independent replays

Use the injected JAR first on the class path with D2 tools/runtime/*.jar.
Compile a temporary default-package caller outside the checkout. No patched
classes, launch credentials, live game service or complete RuneLite runtime
are needed for these calls.

| Control | Observed result | Limit |
|---|---|---|
| Call Scene.allocateVisibilityMaps via `eu.cb(d)` for 25 and 50. Read `eu.ds.size()`, `ds.cardinality()` and `ee.cardinality()`. | BitSet storage 707,520 and 2,774,720 bits respectively. Both cardinalities zero at each distance. | Capacity rounds to words. This does not build a populated visibility solution. These are probe distances. |
| Call Rasterizer3D.buildPalette via fk.at(double) at 0.5, 0.8 and 1.0. Write each fk.at array entry as big-endian int. Compare each with [ColorUtil](../../web/rs/util/ColorUtil.js) HSL_RGB_MAP at 0.8 and buildPalette(gamma,0,512) at the endpoints under Node. | Zero differences in 65,536 entries at each of three settings. Default SHA-256 `8abf30cea8e57c63f482a72fc4ec8232eb775a4b2aba6b7117c3adb49037e22d`. | CPU palette only. No assertion about shaders, sampler or display. |
| Construct WorldView via `new df(0,104,104,d,eo.ao)`, the mode passed by `cr.ao`. Inspect af, au, ax, at.hm and at.kx. | Four planes, height side 105, setting side 104, four collision maps, 65,536 paint slots, 327,680 object slots, zero non-null objects at both distances. | Isolated constructor, before region replacement. |
| Generate [encode_rebuild_login_v2](../../net/rebuild_r243.py) for slot 1, tile (3222,3218,0), no other actors. Copy into `new zd(4614).au`. Use `zd.tx(buf,1615608594)`, `buf.ap(30,(byte)104)`, 2,046 reads with `ap(18,(byte)124)`, then `zd.en(buf,1419647236)`. Consume `ey(-411329798)`, `eb((byte)46)`, `en(490401126)`. | Decoded plane 0, X 3222, Y 3218, all remote words zero. Footer hex `800001121201` decoded 0,402,402. | Executes original readers, not the complete packet handler or player renderer. |
| Invoke `yd.bl(new yd(),x,402,-337429942)` retaining the receiver and reading al. | X 402 and 405 give 12593–12595, 12849–12851, 13105–13107 in that order. X 406 and 408 remove the first three. | Non-null path. `yd.aq` and `db.al` are decoys. |
| Write 0x11223344 into a fresh zd(16) with cm(n,599875178), ef(n,−1029306178), ze.km(b,n,1661030006) and fw(n,(byte)1). | Hex 11223344 44332211 33441122 22114433. | Exercises injected Buffer integer writers independently of login. |
| Set three temporary cu objects with setPlayerCount(−1), 0 and 1981. Invoke World.sortWorldList via `bq.at(a,0,2,new int[]{1},new int[]{dir},-674762892)`. | getPlayerCount gives 0,1981,−1 for dir 1 and 1981,0,−1 for dir 0. | Comparator test values only. No advertised worlds, population estimates or click eligibility inferred. |
| Read 17/3 file 0 and split 7/57378 and 7/57379. Inspect 2/35 and 5/12850. | Defaults length 85, tail `05 0000e022 0000e023 00`. Each heading model has 463 bytes. 1,266 element files. Group 12850 file lengths 60,239, 11,135, 228, 2, 1. | Only files 0 and 1 are used by this terrain and location path. Presence alone says nothing about upload. |
| Resolve title names using signed group hashes. Read image headers or sprite footer dimensions. | Archive 10 groups 0, 2, 3 are title.jpg 383×503 and titlewide.jpg/png 545×671. Group 1 is the 256-byte word pack. Archive 8 has logo 498 (297×132), titlebox 499 (360×200), titlebutton 500 (147×41), options_radio_buttons,0 697 (17×17), sl_back 814 (88×19), sl_flags 815 (17×19), sl_button9 8928 (10×10). | Sheet dimensions. Check individual offsets before adjusting CSS. |
| Split 3/165 and 3/378, and archive 12 groups 312, 489, 1207, 2350, 2810, 4729, 1188. | 43 and 85 widgets. Script bytes respectively 462, 77, 1,467, 44, 62, 182, 719. [Welcome script test](../../tests/test_web_cs2_welcome.py) passed in Chromium. | Browser VM execution, not native pixel or callback equivalence. |

## Control flow checks

| Reference | Injected evidence and boundary |
|---|---|
| E1 Engine | Client.init BCI 628 opens cache. 723–735 passes 765, **503**, 243, 1 and guard 114 to startThread. The named height 1380216496 is wrong. The acb.at factors 644387507 and 1906994299 multiply to 1 modulo 2³². GameEngine.run 35/39/98/122/138/146 initializes canvas and setup, waits, ticks, conditionally draws and posts. |
| E2 Progress | Client.doCycle calls JS5 at 66, stages at 515/556, map poll at 524, logged-in cycle at 434. Client.draw 200 calls drawInitial, 299/446/575/743 drawTitle, 753 drawLoggedIn. Archive.loadAllLocalInternal 135 queues disk reads. JagNetThread.processNetwork 1954 calls Archive.write. Check group trailer handling at direct/vv.java in rd. |
| E3 Preparation | Client.runLoadingStages 223/256 contain 53/36, 505 decodes defaults, 2349 contains 65. 2717–2757 constructs the 104×104 view, 512² sprite and calls far clip then visibility. 3320 initializes map elements. 3962/4053 load model data. 4090/4128 use 13/14. 4344/4353/4375 use 20, 128 and palette construction. 5249 initializes the overview. 5316/5325 change state and login step on beta. |
| E4 Title | TitleScreenRenderer.drawTitle 3 calls the injected wide background, 106 draws selector. Login.loginScreen 67/78/133 dispatch input, retrieve selection and set world. 791/809 check readiness and layout. 1222 tests warning, 1274/1401/1518 route migration. 2017/2889/3857/4397 are state calls. Verify Login.promptCredentials alongside resetLoginScreen and the response dispatcher. |
| E5 Selector | WorldSelectController readiness wf.sv 24 and 65 loads assets and list, wo.ac 2/116 requests then sorts. Input wf.iw 38 reaches yx.ao. Do not use the null calls at 7/12 of wf.sv/iw. Client.processServerPackets 7731/7749 changes state then sets world on hop. |
| E6 Login | Client.doCycleLogin 1591 requests socket. 4234–4550 contain response dispatch transitions. 6835/6844/6849/6863 reset, initialize slots, select camera focus and read normal rebuild. 7353 is a different slots call on reconnect. PlayerUpdateManager.initializePlayerSlots 66/221 read the bit counts. Client.readRebuildNormal 28/52 calls the snapshot builder then top-level loader. |
| E7 Build | Client.loadTopLevelMap 113/203/292 constructs, conditionally applies and starts. RuneLiteMapLoader.start 26 submits. run 1/11 loads and sleeps on misses. load 76/131 reads, 248 tests models, 331 builds Scene, 1230/1318 decode terrain, 1598/1682 objects, 1933/2256 instance paths, 2287 builds, 2489 prioritizes neighbours, 2508 computes bounds, 2567 makes minimap data, 2611/2628 call both root callback forms. buildScene 1685 applies model lighting. |
| E8 Publish | Client.processTopLevelMapLoader 146 checks done, 199/203 applies base then scene. Client.applyCompletedMapLoader 200 detaches old dynamics, 359 updates piles, 405 posts tile events, 433 conditionally swaps, 438 queues build completion, 445 refreshes dynamics. Use client.nk()V 12/22, not the actor overload. Client.doCycleLoggedIn 210 runs network, doNetworkCycle 1/98/160 checks pending, reads packets and finishes. |
| E9 UI and exit | Client.processServerPackets 2857/7995 sub and 7877/15316 top opens include bulk and single paths. Compare lm.gc, lw.aj, pb.au, dp.ax and lt.fh. Client.logOut 5/10/18/42/107 closes, clears caches and views, resets slots and returns to title. GameEngine.kill 40/102/113 invokes shutdown, task closure and final hook. |

### Checksum and allocation cross-checks

Client.doCycleLogin (`client.ie(I)V`), direct/client.java 2354–2384
and the later ARCHIVE_CHECKSUMS branch use the archive lookup
`an.aw(Lvm;I)I` (direct/an.java 1164). Match Js5Archive (`vm`) by
its second constructor argument for the index. The first is the switch
key. A missing selected archive gives zero. The literal zero slot below
is distinct from archive 0. The suffix names denote the independently
executed writers above, B = cm, L = ef, M = km, I = fw.

| Branch · BCI | Index and writer in call order |
|---|---|
| Ordinary 3518–3950 | 7I 17L 10I 0B 1L zeroI 4M 22L 15B 9M 5B 12B 6M 8M 11M 18L 2B 20M 14M 3M 19B 21B 13L |
| Beta initial 3379–3501 | 14I 6L 15L 4L 8M 13I 10M |
| Beta deferred 5574–5864 | 3L 0B 9B 17B 2B 20M 21L 11L 18I 19B 22I 7M 5I 12I zeroL 1L |

Compare direct/an.java 27–34 and 306–319 with Archive.createArchive
(`br.ad(IZZZZB)Lvv;`) and the separate metadata constructor. Preferences
(`ci.bk(I)I`) reads ar with multiplier −301851143. The default stored
−1831863519 decodes to 25 modulo 2³². A saved preference can replace it.

### Selector dispatch

WorldSelectController draw (`wf.ac`) reads kt.mj at BCI 695, direct/wf.java
223 and direct/kt.java 105. The label is Confirm. WorldSelectInput
(`yx.ao`) calls grid lookup, filtered index mapping, hover and selection
at 1250,1300,1312,1343. Check direct/yx.java 322–350. WorldSelectLayout
grid lookup (`vw.ax(IIIZI)I`, direct/vw.java 532) divides at 79,110,156.
The page limit (`vw.ac(IZI)I`, line 144) divides at 10,20. Preserve Java
truncation toward zero.

### Packed selector and title inputs

With archive 8 resolve each lowercase name via name_hash and name_to_group,
read file 0 and take the last unsigned short as count. Read sheet width
and height at length−7−8×count. Confirm font groups also exist in 13.

| Inputs in listed order | Groups | Sheet sizes or counts |
|---|---|---|
| p11_full, p12_full, b12_full, Verdana regular 11/13/15 | 494,495,496,1442,1445,1447 | 256 glyphs each, matching nonempty 13 groups |
| logo, deadman, seasonal, speedrunning, ugc_world, hcmain | 498,1228,2269,2243,6786,8921 | 297×132,409×175,168×151,230×145,168×151,265×150 |
| titlebox, titlebutton, titlebutton_large, play_now_text, titlebutton_wide42,1 | 499,500,1649,2133,2137 | 360×200,147×41,218×68,96×32,288×42 |
| runes, title_mute, options_radio_buttons 0/2/4/6 | 501,811,697/699/1211/1213 | 12 at 96², two at 36², radio states 17² |
| sl_back, sl_flags, sl_arrows, sl_stars, sl_button, sl_button9 | 814–818,8928 | 18 at 88×19, 58 at 17×19, four at 14², two at 10², 100×35, nine at 10² |
| leftarrow, rightarrow | 308,309 | 45×36 each |

Execute the injected layout constructor using wg.ao = [new zw(88,19)],
wg.ab and ac as zr with ax=45 and aj=36, and wg.at as a single zr with
ax=aj=14. Construct vw(assets,1,1) and run ax(x,y,0,compact,−360391940),
al(compact,1546715556) and ac(count,compact,2077765841). These isolated
dimensions do not create a server listing.

- Both modes had 21 rows. At x=4, y=49,50,448,449 mapped to −1,0,20,−1.
  At (280,50) the result was 21 for two columns or 63 for six. The last
  cell (555,448) gave 41 or 125. x=556 was outside.
- At counts 42,43,64 the two-column page helper returned 0,0,1.
  For six columns counts 126,127,148 gave 0,0,1. Do not treat this
  helper in isolation as a conventional last-page formula. The input
  branch increments on ≤ and subsequently clamps. Test end-to-end page
  transitions before asserting accessibility of a partial final column.

## Browser observations

Use [cache_server](../../tools/profile_terrain_draw.py) with the extracted
cache and the production page, default Chromium context at 765×503, then
reload in the same context. Observe DAT2 Range headers until Existing User
appears. Read getBoundingClientRect, press Enter with no control focused,
click Existing User and press Escape in the username field. Do not log secrets.

- Chromium 149.0.7827.0 requested bytes 44452720–56610839 inclusive
  before first title. Recomputing [computeIndexRegion](../../web/rs/cache/store/SparseMemoryStore.js)
  on index 5 gives sectors [85486,108867), 23,381 × 520 = 12,158,120 bytes.
  With the actual nonempty indices including 24, the eight cold eager
  extents sum to 35,407,320 bytes. This is a layout calculation. It excludes
  probes, index files, further group misses and overlap outside the eager
  loop. The large map range did not recur on reload. Smaller ranges still did.
- Both visits had a zero-size hidden logo, mute at (720,458) 40×40,
  New User and Existing User at approximately (233.23,269.90) and
  (388.14,269.90), each 142.32×39.70 CSS pixels. Enter left the form
  hidden. Click focused username. Field tops were 228.75 and 243.27,
  remember 267.48. Escape left the form visible. This is a DOM check,
  not matched native raster capture.
- With Python 3.12.16, both cache environment variables set, and the
  project-cached Chromium 149, run `python -m tools.verify tests.test_web_cache_startup tests.test_web_cs2_welcome tests.test_game_login tests.test_web_welcome_login tests/test_web_sparse_dat2.mjs tests/test_web_scene_frame_hold.mjs`.
  The six Node controls and 21 of 22 Python controls passed. The first
  interactive page crashed after login_ok and ticks before visible session.
  Repeating with `tests.test_web_welcome_login tests.test_welcome_screen`
  passed the four Welcome unit cases and reproduced the renderer crash.
  A focused `tests.test_web_welcome_login.WelcomeLoginTests.run_play`
  also reached LOADING_GAME then crashed. Diagnostic state was available,
  screenshot capture failed on the crashed page. Failed DAT2 request
  entries alone cannot diagnose the cause, especially given deliberate
  cancellation of the range probe. Earlier runs using the broken system
  Chromium wrapper failed to launch. No assertion or timeout was relaxed.
  Keep the historical [shared Welcome acceptance](../plans/webgl-interfaces.md#shared-welcome-checkpoint)
  separate from reproduction on this host.
- A subsequent full-sequence attempt again crashed on first login. With
  `DEBUG=pw:browser` and the unchanged `tests.test_web_welcome_login`
  selection, another run **did reach LOGGED_IN**. It passed the first
  bypass, minimap, XP orb and world-map checks before a renderer crash
  during verify_side_frame at the group wait in test_web_welcome_login.py
  line 511. The last recorded action was 629:2 followed by a tick. This
  was still scenario first, before the returning Play check. The crash
  point varies. No unique causal connection to a widget or startup stage
  follows from these results.

## Declaration index

### Engine

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `Client.init` | `client.init()V` | 9488 | 31620 | 738 |
| `Client.getRevision` | `client.getRevision()I` | 8844 | 14388 | 7 |
| `GameEngine.startThread` | `uu.ahb(IIIIB)V` | 649 | 382 | 222 |
| `GameEngine.run` | `uu.run()V` | 1127 | 1551 | 172 |
| `GameEngine.clientTick` | `uu.ahl(B)V` | 267 | 1432 | 148 |
| `GameEngine.graphicsTick` | `uu.da(Luu;I)V` | 1192 | 918 | 449 |
| `GameEngine.drawInitial` | `uu.pv(Luu;ILjava/lang/String;ZZI)V` | 1379 | 459 | 550 |
| `Client.setUp` | `client.ip(I)V` | 4086 | 15465 | 699 |
| `Client.doCycle` | `client.ia(I)V` | 2088 | 34810 | 967 |
| `Client.draw` | `client.ih(ZI)V` | 3207 | 1343 | 921 |
| `WorldEntityInterpolator.updateGameState` | `jw.au(II)V` | 74 | 34 | 723 |
| `Client.runLoadingStages` | `an.av(I)V` | 13373 | 23 | 5353 |
| `JagexCache.setupCache` | `ll.ao(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;III)V` | 92 | 3481 | 2207 |
| `Preferences.readPreferences` | `ii.ao(I)Lci;` | 738 | 29 | 186 |
| `MouseRecorder.run` | `dy.run()V` | 36 | 26 | 136 |

### Archive and world preparation

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `Client.doCycleJs5` | `client.it(I)V` | 4219 | 1638 | 117 |
| `Client.doCycleJs5Connect` | `client.iy(I)V` | 4367 | 14521 | 733 |
| `Client.js5Error` | `client.id(IS)V` | 2255 | 1668 | 361 |
| `JagNetThread.processNetwork` | `vu.ao(B)Z` | 332 | 740 | 2127 |
| `JagNetThread.queueRequest` | `vu.ap(Lvv;IIIBZB)V` | 561 | 201 | 468 |
| `Archive.getUpdateCheckPercent` | `vv.al(I)I` | 246 | 152 | 168 |
| `Archive.loadAllLocalInternal` | `vv.ag(B)V` | 181 | 425 | 205 |
| `ArchiveDiskActionHandler.readArchiveDiskDataAgain` | `aae.ax(ILvn;Lvv;I)V` | 81 | 268 | 95 |
| `ArchiveDiskActionHandler.run` | `vt.run()V` | 28 | 24 | 284 |
| `Archive.load` | `vv.rd(Lvv;Lvn;I[BZI)V` | 671 | 61 | 684 |
| `Archive.write` | `vv.lc(Lvv;I[BZZI)V` | 613 | 307 | 389 |
| `GraphicsDefaults.decode` | `abo.pp(Labo;Lvs;I)V` | 125 | 232 | 648 |
| `WorldViewManager.createPrimaryWorldView` | `cr.ao(IIIB)Ldf;` | 134 | 73 | 45 |
| `WorldView.<init>` | `df.<init>(IIIILeo;)V` | 139 | 1271 | 435 |
| `Scene.<init>` | `eu.<init>(ZIIIILeo;[[[I)V` | 420 | 345 | 994 |
| `Scene.allocateVisibilityMaps` | `eu.cb(I)V` | 5337 | 1757 | 196 |
| `AbstractRasterizer.setFarClipFromDrawDistance` | `fl.aj(I)V` | 132 | 84 | 14 |
| `WorldMapElement.initializeWorldMapElements` | `db.ao(Lvs;Lvs;I)V` | 308 | 2992 | 177 |
| `TextureProvider.getLoadedPercentage` | `ef.ao(I)I` | 104 | 15 | 192 |
| `Rasterizer3D.buildPalette` | `fk.at(D)V` | 186 | 55 | 8 |
| `RenderOverview.initialize` | `xg.ao(Lvs;Lvs;Lvs;Labd;Ljava/util/HashMap;[Lzr;I)V` | 420 | 85 | 372 |
| `WorldMapArchiveLoader.setMapData` | `xo.ao(Lgc;B)V` | 64 | 16 | 109 |
| `WorldMapArchiveLoader.load` | `xo.al(B)I` | 25 | 35 | 281 |

### Title and selection

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `Login.initializeLoginScreen` | `gu.al(Lvs;Lvs;Labo;ZII)V` | 1384 | 86 | 825 |
| `Client.applyLoginScreenBackground` | `client.hx(Lvs;Lvs;Labo;ZI)V` | 10617 | 24175 | 314 |
| `Client.drawWideLoginBackground` | `client.lo(Labd;Labd;Labd;)V` | 10868 | 14139 | 124 |
| `TitleScreenRenderer.drawTitle` | `qx.ar(Labd;Labd;Labd;B)V` | 41 | 100 | 7568 |
| `Login.loginScreen` | `ex.ab(Luu;Labd;Labd;I)V` | 261 | 63 | 8349 |
| `Login.resetLoginScreen` | `nv.av(ZB)V` | 1523 | 8 | 181 |
| `Login.promptCredentials` | `lr.as(ZI)V` | 1468 | 211 | 202 |
| `WorldMapData0.callSetLoginIndex_An` † | `gb.an(I)V` | 78 | 71 | 54 |
| `Login.tryShowWorldWarning` | `ga.ag(B)Z` | 1345 | 487 | 310 |
| `GraphicsObject.updateGameUpdateLogoutAttempted_Az` † | `bx.az(II)V` | 222 | 332 | 1703 |
| `WorldSelectController.readStoredFilteredWorldList_Al_Sv` † | `wf.sv(Lwf;Lvs;I)Z` | 208 | 58 | 121 |
| `WorldSelectController.readStoredFilteredWorldList_Al_Iw` † | `wf.iw(Lwf;IIIIZI)Z` | 180 | 338 | 66 |
| `WorldSelectController.callFillRectangle_Ac` † | `wf.ac(IILabd;Labd;B)V` | 47 | 159 | 787 |
| `FilteredWorldList.updateStoredWorldArray_Ao_Ac` † | `wo.ac(B)Z` | 62 | 359 | 537 |
| `WorldSelectAssets.updateStoredSpritePixelsArray_Ao_Al` † | `wg.al(Lvs;I)Z` | 88 | 24 | 456 |
| `WorldSelectLayout.<init>` | `vw.<init>(Lwg;II)V` | 44 | 343 | 806 |
| `WorldSelectInput.computeFlagViaGetKeyboardState_Ao` † | `yx.ao(IIIIZLwo;Lwh;Lvw;S)Z` | 24 | 134 | 1452 |
| `GameBuildHelpers.callGetProperties_Ao` † | `jy.ao(Lcu;ZIILwg;B)V` | 14 | 74 | 498 |
| `CacheFileState.callReadActivity_An_Ax` † | `mi.ax(IILwo;Lwh;Lwg;Lvw;B)V` | 28 | 213 | 306 |
| `World.loadWorlds` | `aq.al(B)Z` | 247 | 119 | 311 |
| `World.sortWorldList` | `bq.at([Lcu;II[I[II)V` | 286 | 201 | 1228 |
| `World.setWorld` | `pp.aa(Lcu;I)V` | 450 | 310 | 610 |

### Login and construction

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `Client.doCycleLogin` | `client.ie(I)V` | 2291 | 1755 | 7686 |
| `SecureUrlRequester.resetClientState` | `uu.ai(B)V` | 174 | 2771 | 918 |
| `PlayerUpdateManager.initializePlayerSlots` | `db.fc(Ldb;Lzd;B)V` | 953 | 3053 | 311 |
| `SoundSystem.updateCameraFocusEntityId_By` † | `aa.by(B)V` | 41 | 139 | 45 |
| `Client.readRebuildNormal` | `ia.dk(Lzd;I)V` | 17247 | 45 | 83 |
| `MapLoaderStateSnapshot.buildStaticRegions` | `yd.bl(Lyd;III)V` | 150 | 373 | 221 |
| `Client.loadTopLevelMap` | `nv.dr(Lyd;IIZI)V` | 18111 | 116 | 295 |
| `Client.applyTopLevelMapLoader` | `client.rh(Lrl4;)V` | 11712 | 719 | 1767 |
| `RuneLiteMapLoader.<init>` | `rl4.<init>(Lnet/runelite/api/hooks/DrawCallbacks;ILdf;Lyd;)V` | 127 | 679 | 356 |
| `RuneLiteMapLoader.start` | `rl4.bf()V` | 168 | 673 | 34 |
| `RuneLiteMapLoader.run` | `rl4.run()V` | 1090 | 715 | 30 |
| `RuneLiteMapLoader.load` | `rl4.rg()Z` | 668 | 187 | 2634 |
| `RuneLiteMapLoader.areRegionObjectModelsLoaded` | `rl4.zt([BII)Z` | 1117 | 626 | 246 |
| `ObjectComposition.needsModelFiles` | `oa.os()Z` | 1267 | 2333 | 6 |
| `RuneLiteMapLoader.decodeTerrainTile` | `rl4.os(Lze;IIIIII)V` | 607 | 58 | 397 |
| `RuneLiteMapLoader.decodeRegionTerrain` | `rl4.to([BIIII[Lgj;)V` | 1063 | 1130 | 192 |
| `RuneLiteMapLoader.decodeRegionObjects` | `rl4.ru(Ldf;[BII[Lgj;)V` | 1003 | 486 | 230 |
| `RuneLiteMapLoader.addObject` | `rl4.ds(Ldf;IIIIIILgj;)V` | 1224 | 140 | 17 |
| `WorldView.addObjectToScene` | `lk.as(Ldf;IIIIIILgj;I)V` | 1504 | 13 | 3677 |
| `RuneLiteMapLoader.buildScene` | `rl4.hn()V` | 316 | 859 | 1745 |
| `Client.buildMapRenderTileData` | `client.ob(Leu;)V` | 11164 | 9092 | 311 |
| `Client.processTopLevelMapLoader` | `er.du(S)V` | 15761 | 409 | 282 |
| `Client.applyCompletedMapLoader` | `client.dh(Lrl4;)V` | 10285 | 7103 | 448 |
| `Client.sendMapBuildCompletePacket` | `client.nk()V` | 11098 | 28345 | 25 |

### Play and release

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `Client.doCycleLoggedIn` | `client.in(I)V` | 3344 | 17320 | 7073 |
| `Client.doNetworkCycle` | `client.jh(I)V` | 4555 | 3780 | 249 |
| `Client.processPendingMapLoads` | `client.pv()V` | 7577 | 17282 | 200 |
| `Client.processCompletedMapLoadInternal` | `client.ws()V` | 7887 | 30290 | 66 |
| `Client.processServerPackets` | `client.jz(Ldo;B)Z` | 4741 | 32271 | 18065 |
| `Client.drawLoggedIn` | `client.iw(S)V` | 4294 | 3592 | 738 |
| `WidgetDefinition.loadInterfaceInternal` | `lm.gc(Llm;II)Z` | 336 | 433 | 695 |
| `Widget.decodeIf3` | `lw.aj(Lze;B)V` | 1079 | 5364 | 1784 |
| `WidgetInteractionHandler.openTopLevelInterface` | `pb.ao(IIILwx;Lqe;I)V` | 450 | 109 | 144 |
| `WidgetInteractionHandler.openSubInterface` | `pb.at(IIILwx;Lqe;I)Lpg;` | 1256 | 176 | 158 |
| `WidgetInteractionHandler.runWidgetOnLoadListener` | `pb.au(ILwx;I)V` | 1275 | 467 | 205 |
| `WidgetEventHandler.widgetDefaultMenuAction` | `dp.ax(IIIILjava/lang/String;I)V` | 792 | 1159 | 39 |
| `Client.widgetDefaultMenuAction` | `lt.fh(IIIILjava/lang/String;I)V` | 17744 | 279 | 473 |
| `Client.handleConnectionLost` | `xf.bg(I)V` | 18800 | 42 | 101 |
| `Client.logOut` | `iy.ay(I)V` | 17381 | 61 | 158 |
| `Client.clearAllCaches` | `lv.bf(I)V` | 17852 | 9 | 1031 |
| `WorldViewManager.clear` | `cr.on(Lcr;I)V` | 294 | 21 | 190 |
| `WorldView.clear` | `df.pf(Ldf;B)V` | 970 | 952 | 262 |
| `GameEngine.kill` | `uu.ahq(B)V` | 287 | 711 | 141 |
| `Client.shutdown` | `client.iv(I)V` | 4261 | 15363 | 219 |
