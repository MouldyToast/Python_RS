# Browser entry evidence for revision 243

Use with the [chronological comparison](../reference/browser-entry.md) and
[roadmap](../plans/browser-entry.md). These are bounded checks,
not visual acceptance or performance measurements.

## Provenance

Python_RS source control `3a2de5523392fea235a8cd743715537ca1a3753c`,
tree `25432444c848b889de45ff1eae7d5c0b80bfc8ad`, branch
`rev243_pure_python`. The revision symbol tree is
`00342ee959371f6bf50897652a868586bca5d446`. No server behaviour is inferred
from the client alone. The reference is the supplied injected build. Where
RuneLite replaces code, a separate uninjected executable path has not been proved.

The extended title and list controls use `6e65e9e2` and `df777d14`.
The latter includes Stage 5A. The compared browser handlers, native list
provider and revision symbol tree were unchanged between them.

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
| E1 Engine | GameEngine.initialize at 8 dispatches to the client override (client.acz). BCI 628 calls cache setup. 723–735 passes 765, 503, 243, 1 and guard 43 to startThread. See [dispatch](#native-entry-and-exit-dispatch). The acb.at factors 644387507 and 1906994299 multiply to 1 modulo 2³². GameEngine.run 35/39/98/122/138/146 initializes canvas and setup, waits, ticks, conditionally draws and posts. |
| E2 Progress | Client.doCycle calls JS5 at 66, stages at 515/556, map poll at 524, logged-in cycle at 434. Client.draw 200 calls drawInitial, 299/446/575/743 drawTitle, 753 drawLoggedIn. Archive.loadAllLocalInternal 135 queues disk reads. JagNetThread.processNetwork 1954 calls Archive.write. Check group trailer handling at direct/vv.java in rd. |
| E3 Preparation | Client.runLoadingStages 223/256 contain 53/36, 505 decodes defaults, 2349 contains 65. 2717–2757 constructs the 104×104 view, 512² sprite and calls far clip then visibility. 3320 initializes map elements. 3962/4053 load model data. 4090/4128 use 13/14. 4344/4353/4375 use 20, 128 and palette construction. 5249 initializes the overview. 5316/5325 change state and login step on beta. |
| E4 Title | TitleScreenRenderer.drawTitle 3 calls the injected wide background, 106 draws selector. Login.loginScreen 67/78/133 dispatch input, retrieve selection and set world. 791/809 check readiness and layout. 1222 tests warning, 1274/1401/1518 route migration. 2017/2889/3857/4397 are state calls. Verify Login.promptCredentials alongside resetLoginScreen and the response dispatcher. |
| E5 Selector | WorldSelectController readiness wf.sv 24 and 65 loads assets and list, wo.ac 2/116 requests then sorts. Input wf.iw 38 reaches yx.ao. Do not use the null calls at 7/12 of wf.sv/iw. Client.processServerPackets 7731/7749 changes state then sets world on hop. |
| E6 Login | Client.doCycleLogin 1591 requests socket. 4234–4550 contain response dispatch transitions. 6835/6844/6849/6863 reset, initialize slots, select camera focus and read normal rebuild. 7353 is a different slots call on reconnect. PlayerUpdateManager.initializePlayerSlots 66/221 read the bit counts. Client.readRebuildNormal 28/52 calls the snapshot builder then top-level loader. |
| E7 Build | Client.loadTopLevelMap 113/203/292 constructs, conditionally applies and starts. RuneLiteMapLoader.start 26 submits. run 1/11 loads and sleeps on misses. load 76/131 reads, 248 tests models, 331 builds Scene, 1230/1318 decode terrain, 1598/1682 objects, 1933/2256 instance paths, 2287 builds, 2489 prioritizes neighbours, 2508 computes bounds, 2567 makes minimap data, 2611/2628 call both root callback forms. buildScene 1685 applies model lighting. |
| E8 Publish | Client.processTopLevelMapLoader 146 checks done, 199/203 applies base then scene. Client.applyCompletedMapLoader 200 detaches old dynamics, 359 updates piles, 405 posts tile events, 433 conditionally swaps, 438 queues build completion, 445 refreshes dynamics. Use client.nk()V 12/22, not the actor overload. Client.doCycleLoggedIn 210 runs network, doNetworkCycle 1/98/220 checks pending, reads packets and finishes with the live guard. See [replacement](#native-entry-and-exit-dispatch). |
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

### Matched title and input replay

Isolated injected software raster, with no login service. Use the packed
groups above, archive 10 group 3 for the wide image, and decode font
metrics from 13 with matching glyphs from 8. Bind the mirrored wide image
as in `client.hx`, default logo, radio states, mute, runes and world assets.
Set state 10, world 1, property bit 1, cycle zero and empty credentials.
Use zero-initialized preferences and a client shell with inert event
callbacks to isolate drawing and input from the applet. Bind a fresh RGB
buffer in `zk.de`, call TitleScreenRenderer.drawTitle (`qx.ar`) with
496/494/495, and inspect the resulting title and form pixels. These are
still frames. They do not test the desktop window, plugin overrides,
animated flame progression, audio output or preference writes.

For the credential branch set `client.gp = ya.at` and `client.gx = true`.
Supply the last left press to Login.loginScreen (`ex.ab`), resetting index
0 per sample, or enqueue key 84 then 13 via `fn.ax` and advance `fn.al`
before each dispatch. For Chromium use cache_server, device scale 1, no
focused button, and resize the same page after the fixed-size test. Wait
two animation frames after resize. Probe integer page coordinates with
actual mouse clicks, using Back after each hit. Results below are sample
edges, not a DOM rounding rule.

| Viewport | Injected Existing User | Chromium Existing User |
|---|---|---|
| 765×503 | At y291 x386/538 missed and 387/537 hit. At x462 y270/312 missed and 271/311 hit. | At y290 x387/531 missed and 388/530 hit. At x459 y269/309 hit and 310 missed. |
| 1000×640 | At y291 x503/655 missed and 504/654 hit. At x579 y270/312 missed and 271/311 hit. | At y359 x491/640 missed and 492/639 hit. At x566 y338/379 hit and 380 missed. DOM rect 492.5,338.5 at 147×41. |

Enter reached index 2, Escape returned to 0 on both injected sizes. A
separate non-credential mode with gx true reached 38. Chromium left the
title and form respectively unchanged. The wide scene and paired buttons
were visible on both paths. The injected frames included logo, world tile,
Hide and help. Browser frames lacked these, with the right toolbar taking
space at the larger size and the form shifted down. Compare the actual
viewport and stage width before attributing a delta to the sprite.

### Focus and cancellation

For a separate credential replay initialize the applet shell with inert
event callbacks, initialized preferences and a sink for asynchronous
preference writes. Set 17×17 radio hit sizes. Draw index 2 before input
to establish the centres. Use Login.promptCredentials (`lr.as`) with
clearing enabled, and test only synthetic empty or nonempty values.

- Empty name and no saved name selected field 0. Two Tab events moved to
  1 then 0. Enter on the empty name selected 1. Enter there with no
  credentials returned focus to 0 without leaving index 2.
- Restoring a saved name into an empty field selected 1. Clicking Remember
  at 265,277 removed the saved value while leaving the displayed value and
  focus intact. A second click alone did not restore storage. With a saved
  value supplied again, turning Hide on then off at 406,277 cleared both
  values and selected field 0. No disk write or restart was tested.
- With trust false and both fields occupied, Escape from 2 and 4 cleared
  both fields and selected index 0. Only 2 reset trust to true. With local
  DOB enabled and mobile false, Escape on 7 left the populated first
  cell and cursor index 1 intact. Cancel at 462,321 returned to 2 and
  replaced the eight cells with empty slots. Cursor index remained 1
  immediately after dispatch.

### Mode and response replay

Repeat [focus and cancellation](#focus-and-cancellation) at 765×503 with
a fresh preference object, inert callbacks and scheduled-write sink. Use
`fn.ac` for synthetic characters before advancing the input queue. Stop
at the state write, without running the socket loop. For submissions set
`hd.bj` true after binding title resources. Omitting this flag in an
isolated shell re-enters archive initialization with a null archive.

| Control in Login.loginScreen (`ex.ab`) | Injected result |
|---|---|
| Existing via Enter, property 1, no token | With parameter 30 true, parameter 15 modes 2 and 4 gave index 2 and mode 0 gave 38. False gave 40 for all three. |
| Mode 2, parameter 30 true, properties 4, 1024, 1028 or 33555460 | Index 1 with PvP, high risk, both or the no-save warning respectively. Continue via Enter gave 38 in all four cases. Clicking Continue in 1 also gave 38. Property 65536 alone gave 2 directly. |
| Inert OtlTokenRequester present, migration flag false | Reset `nv.av` gave 12 when the required terms version exceeded the stored version by one, 10 at equality. Prompt `lr.as` gave 10. No token requested. |
| Response `bx.az` with mobile disabled then enabled | Code 6 changed from restart to the same fallback as 99. Code 68 stayed on restart in both runs. All selected 9. |
| Index 4, click 373,263 then type a letter and seven digits | Trust toggled off. Six digits retained. Backspace then Enter left five digits and stayed on 4. A separate six-digit Enter from state 11 cleared the text, selected `eq.ax` and reached state 20. The true branch selects `eq.al`. |
| Local index 7, letter and two digits | Two cells filled, cursor 2. Delete (101) cleared the empty current cell without moving. Backspace (85) moved to 1 and cleared that cell. Enter with incomplete cells stayed on 7. Clicking 523,251 selected 7. |

DOB validation (`li.ap(I)Z`, guard −676910062) uses strict `ddMMyyyyHH`
with noon appended. In a UTC JVM, 31 February 2000 and 31 December 1899
failed. Both 1 and 2 January 1900 passed in this run. The floor (`of.af`)
retains local time of day when resetting the date to 1 January 1900.
The displayed “after” date therefore has a time-dependent boundary.
A 2020 input yielded 8388607 on the younger branch. Leap day 2000 yielded
−729 and Enter reached 50. Check BCI 4, 339 and 362. No dates were sent.

With both credential fields initially occupied, no stored name, terms
satisfied, no token and migration flag true, use the [button centres](../reference/browser-entry.md#title-input-and-world-choice)
and inspect field **presence** after each click.

| Index and input | Next index | Fields still occupied |
|---|---|---|
| 1 Cancel, 13 Back | 0 | Neither |
| 3 retry, 9 retry, 24 OK | 0 | Both |
| 6 Back (even at x=0), 7 Cancel, 8 Back, 32 Back, 33 Back, 38 login | 2 | Name |
| 14 Back (reason 0), 34 Back | 2 | Both |
| 12 Decline | 13 | Both |

At x=382, y=300 missed 13 Back and 301 hit it. Follow `ph.ao` calls
without opening external pages. Index 0 targets creation, 2 selects
support by help type, 3 combines launcher and support, 4 opens assistance
and 5 has a recovery link. External 7 and 32 target DOB, 8 targets
privacy, and 14 selects appeal, recovery or unpaid balance for reasons
0/1/2. Those DOB, privacy and restriction actions select 6. Terms,
privacy and both EULA regions on 12 open links in place. The launcher
action on 33, 38 and 40 uses `kt.on`. The information links on 38 and
40 differ (`kt.mt` and `kt.ma`). See [link bounds](#link-hit-regions).
No account service, external link availability or legal acceptance tested.

Native password paste in `ex.ab` reads the AWT clipboard on modifier
82/87 with key 67. Only the prefix fitting 20 characters is checked
against both the character test and `by.du` before any append. Failure
of a character check selects 3. This is a branch trace. The headless
JVM had no desktop clipboard. Mute stayed off at 714,453 and 715,452
then toggled at 715,453. The preference write was isolated from disk.

Send batches of 100 printable characters across four input frames and
25 to the password field. Typed lengths stopped at 320 and 20. For a
preference round trip serialize `ci.ax(0)` and pass only the written bytes
(`ze.ak × −836564043`) to `ci(ze)`. With a six-character synthetic name,
Hide and mute on, the 29 bytes restored all three. Turning Hide off gave
23 bytes, no remembered name, Hide off, mute still on. Changing only
`client.cj` from 1 to 2 did not change either byte sequence. This checks
the version 13 payload, without touching a user profile.

### Title dispatch checks

- Scan the 769 injected classes for invocations of Login.setLoginIndex
  (`sx.ay(II)V`) and writes to `by.cg:I`. There were 160 calls and 12
  writes including duplicate bodies. Inspect actual operands and incoming
  calls. No constant 5 setter. The live direct assignments outside the
  setter initialize/reset to 0, set the string response to 6 and decline
  terms to 13. For variable calls trace Login.resetLoginScreen (`nv.av`)
  to 0/10/12 and Login.initializeLoginScreen (`gu.al`) to 0/12, 0 or 4
  on connecting, 4 on authentication and 7 on DOB via `jw.au`. The
  injected setLoginScreen hook forwards the current index. No internal
  route into 5 was identified. This does not exclude external mutation.
- Replay the response dispatcher (`bx.az`, guard −67767209) with empty
  response fields and desktop mode. Preselect state 10/index 2 or state
  11/index 4 for 56/57 to isolate response selection from loading. Start
  each run with `client.kx` false. Client.markGameUpdateReloadAttempted
  (`client.ax(I)V`) at dispatcher BCI 1 sets it true before the test at
  291. Code 68 yielded the same restart prompt as 6 on the **first**
  call. The reload branch in the method body is misleading in isolation.
  These inputs exercise dispatch, not the network states before it.

| Codes in order | Render target or response meaning in order |
|---|---|
| −3, −2, −1 | Timeout, connection error, no response |
| 3, 4, 5, 6, 7, 8, 9, 10 | Invalid credentials, restriction 0, still logged in or prior world unavailable, restart, full, server offline, address limit, bad session |
| 11, 12, 13, 14, 16, 17, 18, 19 | Password risk, membership required, incomplete login, update in progress, launcher after excess attempts, leave members area first, restriction 1, closed beta |
| 20, 22, 23, 24, 25, 26, 27 | Invalid login server, disconnected, no reply with one-minute retry, profile failure, unexpected login-server reply, address blocked, service unavailable |
| 31, 32, 37, 38, 55, 56, 57 | Set display name, restriction 2, temporarily inaccessible, vote, privacy, OTP requested, OTP rejected |
| 61, 62, 63, 65/67, 68 | DOB format, attempt timeout, signed out, failed login, restart |
| 71, 72, 73, 74, 76, 99 | DOB update failure, web DOB, awaiting review, restricted world, mandatory migration, unexpected reply fallback |

### Selector input replay

Use the [injected layout](#packed-selector-and-title-inputs) with WorldSelectController (`wf`), a fresh
settings object, both location/category bitsets populated for one type,
sequential distinct world IDs and identical global and filtered arrays.
Send clicks via `wf.iw` through `yx.ao`, read selection with `wf.pm`.
These are synthetic rows. No connection or service was attempted.

- At (4,51), population −1, 0, 1980, 1981 and 2000 each selected row
  zero and closed the controller. OFF and FULL are presentation here.
- Advance key 97 alone, then click (4,51) in a second poll. Two columns
  stayed at 0 for 42,43,63 and reached page 1/index 42 for 64. Compact
  stayed at 0 for 126,127,147 and reached page 1/index 126 for 148.
- At 43 and 127 the **same poll** with key 97 and the cell click instead
  selected index 42 and 126 respectively. The row-click return precedes
  clamping. Distinguish a transient input target from a displayed page.
  Closing via Login.loginScreen clears `cg.dy`. A fresh controller allocates
  new settings. This says nothing about persistence by an external launcher.
- For a filter control set IDs 1–4 to populations −1,1981,0,1980,
  locations 0,0,1,1 and properties 0,1,0,1. Call the filtered-list
  rebuild (`wo.ab`) with settings from the controller. Population ascending
  returned IDs 3,4,2,1 and descending 2,4,3,1. With that order, disabling
  members gave 3,1, disabling both gave no rows and re-enabling members
  gave 2,4. Location 1 left ID 4 alone. Clicking its first cell returned
  original index 3. Clear the location bit to restore 2,4. In a separate
  two-row control with selection 1, Escape and Confirm (712,3) each
  returned false with selection 1 unchanged.

### Selector images and flags

Call WorldSelectController draw (`wf.ac`) at P,0 with 496/494, the
injected sprite decoder and packed groups 814–817, 308/309 and radio
variants 0/4/6. Use one category and location, sequential IDs starting
at 1, alternating free/member, first populations −1 and 1981 and distinct
sample activities. Select the first row, advance key 97 alone and hover
(P+8,70). Inspect the 765×503 and 1000×640 rasters.

- With 43 rows the two-column view showed IDs 1–42, activities inline
  and Page 1/1. With 127 rows compact showed IDs 1–126 and Page 1/1.
  The second entry was FULL and had its own hover tooltip in compact
  mode. The selected header stayed on the first OFF entry. Both views
  omitted the last row. The wider raster still used the 765×503 panel.
- Invoke World.isBetaWorld (`cu.ae(I)Z`, guard 426327338) with separate
  single-bit properties. Only 65,536 returned true among 1, 256, 2,048,
  65,536, 33,554,432, 536,870,912 and 1,073,741,824. Compare the raw flag
  read in World.setWorld (`pp.aa`) with Login.tryShowWorldWarning (`ga.ag`).
  This is a property replay without live host changes or beta services.

### Link hit regions

With packed 494 and 495, evaluate FontTypeFace.getSubstringBounds
(`abq.aa`) or getCenteredTextBounds (`abq.az`) with the strings, offsets
and baselines passed by `ex.ab`. Enumerate integer points via Bounds.contains
(`ve.aj`). At width 765 the following intervals include both ends. Add P
to x on resize. No links were followed.

| Index and control | x | y |
|---|---|---|
| 2 help, support type 1 / 2 | 325–439 / 317–447 | 346–360 |
| 3 launcher inline | 381–459 | 231–242 |
| 4 authenticator help | 348–416 | 351–363 |
| 5 recovery help if prior bounds exist | 306–458 | 346–360 |
| 12 terms / privacy / licence | 242–314 / 322–399 / 431–522 | 221–236 |
| 12 licence continuation | 331–430 | 238–253 |
| 38 / 40 information | 353–410 | 281–292 |

Indices 2 and 5 instead use the stored centre and half-width from the
form draw. Text widths were 115, 131 and 153. Index 4 uses constants.
The index 2 default text alone does not guarantee an action. Check the
support type at dispatch.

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

### Browser title and cancellation replay

Use the shared browser slot, [cache server](../../tools/profile_terrain_draw.py),
Chromium 149.0.7827.0 with SwiftShader and a fresh 765×503 context.
Grant clipboard access only to the isolated test context, paste generated
printable text and clear it afterwards. Record active id, hidden flags,
lengths, checkboxes and message types. Route /game locally with Playwright.
Hold the greeting, then on separate sockets send protocol 1 revision 243
welcome, withhold the reply or return synthetic login_error. The first
probe’s optional route close listener raised `KeyError('code')` in
Playwright for a code-less close. Removing that observer and repeating
the sequence exposed the page result without that observer error. No application
or browser flag change was needed for this error.

| Action | Result |
|---|---|
| Initial title, then focus Existing and press Enter | Initial focus was body. Focused button activation opened the form on username. This differs from [unfocused Enter](#matched-title-and-input-replay). |
| Empty Enter, Tab, Tab, Shift+Tab | Username, password, Remember, password. The browser followed DOM focus order. |
| Paste 25 characters in each field, Escape, Back | Lengths 20 and 25 before and after Escape. Back kept the name, emptied the password and focused Existing. |
| New User then Back | Selected all 20 name characters, switched autocomplete to new-password and returned focus to New User. Existing uses current-password. |
| Seed remembered name, reload, Existing, uncheck, submit | Password focused on open. Connecting took focus and the password input emptied. |
| Escape before welcome, then repeat after Signing in | Zero login messages on the first socket, one on the second. Both showed title with focus on body. Name input and hidden connecting label stayed populated. |
| Reject the next login then reload | Form returned with password focused and empty. The stored name survived both cancellations and rejection. Reload restored the checkmark. |
| Throw SecurityError on localStorage access | Started empty, allowed mute toggling, submitted and returned to the form on rejection. |

Compare the fire canvas twice 230 ms apart. It changed normally, stayed
hidden and unchanged under reduced motion, then resumed. Exactly one
canvas was present each time. Mute's aria-pressed changed from false
to true, persisted on reload and started false with storage denied.
These are UI and storage observations, without audio output verification.
An isolated [LoginState](../../web/game/login/LoginState.js) map also
confirmed save, remove and denied-storage defaults independently.

**Live storage and re-entry.** On `df777d14` use the [same-page fixture](#same-page-and-account-changes)
with temporary saves, four CPUs, one Chromium page and real loopback
connections. Compare stored and typed names case-insensitively, recording
only equality and presence. Turn mute on and check Remember before a
fresh login. After login_ok and after logout the saved name matched.
Uncheck and submit an incorrect password. After login_error the old
name was still stored. Successful unchecked retry with Welcome and Play
removed it. Logout left it absent. A different fresh account with Remember
checked stored the new name. At the observed world and logout boundaries
the password field was empty and mute remained on. One fire canvas was
hidden during play and visible again at both title returns. There was
no page crash. This checks UI lifetime separately from server admission.

### Runner diagnosis and entry control

The follow-up used `ae7047439807b81e1be7cf8f91d927ff26744b98`
(tree `1de78fe906e5bc06fd4210f3f07601212d584f1f`), same symbol tree,
packed 2796 and the project Chromium 149.0.7827.0 on Linux with SwiftShader.
Use the shared browser slot. Run `python -m tools.verify tests.test_web_welcome_login`
with `DEBUG=pw:browser`. Inspect python.log, scenario JSON and the masked
screenshot when available. Sample the host's /proc/vmstat oom_kill,
MemAvailable and individual Chromium VmRSS values outside the runner.

- On the failing first login the client reached LOGGED_IN, passed the
  bypass and minimap checks and sent 137:45. The page crashed during
  verify_xp_orb, before a screenshot could be taken. Within 337 ms the
  global kill counter went from 30 to 31 and one Chromium PID went from
  1,189 MiB RSS to zero. The other six remained. That PID then vanished
  and available memory went from 906,112 to 2,087,824 KiB. There was no swap.
- This strongly implicates runner memory pressure. The counter is global
  and the kernel victim log was unavailable. This does not identify the
  victim with certainty or assign the same cause to every earlier failure.
  The last widget action and interrupted cache requests do not establish
  the cause of a page crash.
- Move the audit's temporary reference copies, extracted copies and packed
  cache from memory-backed storage to disk, preserving content and paths.
  This freed about 1.2 GiB of memory-backed storage. Keep test inputs,
  browser, renderer, timeouts, assertions and the serial browser lock intact.

After disk staging, the unchanged full four-login discovery passed without
skips or additional OOM kills. The host counter stayed at 31. No failure
screenshot was generated on success. This is a working control on this
runner. It is not hardware approval or proof of a unique crash cause.

| Full control, one saved account and a fresh page per login | Last verified boundaries |
|---|---|
| First | login_ok without Welcome, visible gameframe, minimap click produced the expected walk tile, XP orb, world map, side frame, chat, equipment, fairy ring, combat-rejected logout and subsequent successful 69:25 logout to the title. |
| Returning Play | With initial world held, 378 existed while login stayed visible and overlay stayed hidden. Release reached state 30, masked black and red Play pixels, minimap maps without click geometry and scene animation 478. Double click sent only child 72. Roots 161→378→161, same scene and prepared frame/chatbox, no login/session visibility toggle. Minimap walk, resize, side frame, chat and inventory checks passed. |
| Returning Escape | Visible 378 in state 30. Escape sent only child 3, restored 161 and unmasked the same scene with prepared groups and no title flash in the observed attributes. |
| Mobile flag | `?mobile=1` produced a visible session, no Welcome flag and no root 378. This exercises the mode flag in desktop Chromium, without mobile device or touch sign-off. |

The [native comparison](#control-flow-checks) checks loader completion
and base/scene publication before normal network processing. Browser
login_ok and widget packets can arrive earlier. The Play hold demonstrates
that the world gate actually delayed presentation. The first unsupported
positive inference is that delivery of a packet, publication of a grid
or state 30 alone proves a complete first image. Observed draws, screenshots and successful
input checks establish later boundaries.


### Separately seeded returning sessions

After the concurrent cache and social updates, repeat the returning
controls at `87c75f94769aa66c6a91e9f3723e52d569d42045` with the same
cache and Chromium. Use `python -m tools.verify` with the three targets
below. All passed without skips and the host kill counter remained at 31.
This run includes the updated friend-dot handling. The full four-page
sequence above is pinned to the earlier source.

```text
tests.test_web_welcome_login.WelcomeLoginTests.run_play
tests.test_web_welcome_login.WelcomeLoginTests.run_escape
tests.test_web_cs2_welcome
```

Each focused case creates its own native account, waits for fully_ready,
stocks inventory, disconnects and enters through the browser. Play and
Escape independently restored the prepared frame and scene. The packed
Welcome script check ran separately. Chromium reported ReadPixels stalls
in the log. There was no page crash. These messages alone cannot establish
the cause of the earlier process loss.

### Same page and account changes

Separate diagnostic at `ae704743` with the [Welcome fixture](../../tests/test_web_welcome_login.py),
temporary saves, both loopback servers, instrument_http and live_playwright.
Keep one 1000×640 page and its context. Observe WebSocket message types and
the existing sceneProbe hooks for pool initialization, grid, replies, upload,
install, publish, draw and actorReady. Record first occurrences per step.
Read game state, root, mask, minimap and loc via the fixture's accessors.
Capture only after the session is visible. Use the 161:46 tab and 182:8
logout, wait for disconnect and reuse the title. No scene or packet overrides.

| Step | Observed result |
|---|---|
| Fresh save | login_ok with Welcome false. Both cacheFiles and sparse present on initCache. State 25, root 161 and hidden session during initial draw. Material preparation, queue, geometry slice, minimap 50,50 level 0, install 50,50 and apply preceded publication with four terrain entries. First observed ready unmasked draw had state 30 and root 161. The first observed NPC actorReady followed it. |
| Logout and incorrect password | Successful logout returned state 10, root −1 and no current scene. login_error showed the incorrect-credentials message with password focused and empty, state 10, root −1. No new scene. |
| Same save, valid retry | login_ok with Welcome true. Both binding fields absent. A worker load reply and installation preceded publication with four terrain entries. Ready draw under mask at 30/378, then animated NPC buffer notification, then unmasked draw at 30/161 after Play. Logout again returned 10/−1 and no scene. |
| Different fresh save | login_ok with Welcome false. Both fields absent again. Bundled animated NPC buffer notification preceded centre installation. Publication with four entries, ready unmasked draw at 30/161 and clean disconnect. |

All three successful entries exposed minimap maps and location 24970 at
3205,3221 with sequence 478. Captures show the local character, paths,
fountain, walls, minimap, side panel and chat after entry. The masked
capture shows the red Play button, banner and message panels over black.
Text at the top and bottom of the membership panel was cut off in this
frame. See the [later clip comparison](#membership-panel-geometry) for the
repeat frames and injected font replay. A screenshot after reveal cannot date the first
player pixel. actorReady follows an NPC buffer upload and can occur on
either side of a ready draw. It cannot identify the first local pose,
visible NPC draw or correctness of every location. The worker binding loss
was real even though these repeat entries succeeded. There was no measurement
of request cost or assertion that a particular archive missed.

### World switcher listener

On the first account, inspect the console after opening group 69 from
182:3 in verify_logout. OsrsClient.runWidgetListener warned that 69:0
listener 747 stopped on unsupported opcode 6500 at instruction 133.
Verify the distinction between opening the interface, filling the list
and dispatching its logout button.

1. Read cache 2796 archive 3 group 69 file 0 (149 bytes) and archive 12
   group 747 file 0 (1,210 bytes). With [WidgetLoader.decodeWidget](../../web/widgets/WidgetLoader.js)
   at UID 69 shifted left 16, onLoad has 19 entries starting with 747.
   [parseScriptFromBytes](../../web/rs/cs2/Script.js) gives 186 instructions.
   PCs 133–136 contain 6500, 0, 8, 6 with operands 0, 1, 1, 25.
2. In Interpreter.handleWorldListOpcode (`cp.br(ILbm;ZB)I`) compare 6500
   at BCI 1 and follow the valid guard to 1510. At 1532 it calls
   World.loadWorlds (`aq.al`) and pushes a readiness integer. This is the
   same underlying list poll used by the native title selector.
3. [Cs2Vm](../../web/rs/cs2/Cs2Vm.js) has no registered handler on this
   path. [OsrsClient.runWidgetListener](../../web/game/OsrsClient.js) reports
   the error once per message and returns false. Logout through 69:25
   still succeeded. This is a reproducible script gap, separate from
   renderer loss, and proves neither populated rows nor a working hop.


### List readiness and controller lifetime

Feed the injected client a pending UrlRequest (`acq.ak`), then its completed
bytes with status 200. Use `cp.br(ILbm;ZB)I` with guard 37 and empty
stacks except for opcode inputs. Use an inert callback recorder and the
unchanged [private list encoder](../../net/world_list.py) on loopback.

- 6500 returned readiness 0 while pending and retained the handle. A
  truncated two-byte completion logged a decode exception, returned 0 and
  cleared it. Supplying the private list next returned 1, cleared the
  request and posted WorldListLoad. 6501 produced integer stack
  `[1,1,0,0]` and string stack `[Python_RS,127.0.0.1]`. 6506 with id 1
  agreed. 6502 at end and 6506 for a missing id gave `[-1,0,0,0]` and
  two empty strings. A valid zero count returned 1 then the same end
  marker without a last-row event.
- Encode three synthetic rows (id, flags, location, population) in order
  (4,1,1,−1), (2,4,0,1981), (3,1,7,10). Enumeration gave 2,3,4.
  6507 with inputs `[1,0,0,0]` yielded 3,2,4 and `[1,1,0,0]` gave 2,3,4.
  OFF sorted last both ways. The script sort direction differs from
  [title sorting](#selector-input-replay).
- Check asset readiness (`wg.ao`, guard 1825896263) with the packed set
  and one substitution at a time. Full set passed, missing star array
  and three arrows failed. An empty star array or a null first radio
  element passed. The second length test checks arrows again. No damaged
  sheet was found in 2796. Readiness alone cannot validate every sprite.
- Bind [packed selector assets](#selector-images-and-flags) on a new
  controller before `wf.sv`. Pending gave false and completion true.
  Open via `wf.at`. Category bits available were 0,1 and locations 0,1,7.
  Toggle Main, PvP, Main, PvP via `wm.al` and reapply `wo.ab` after
  each. Rows were 3,4 then 2,3,4 then 2 then 2,3,4. With PvP selected,
  polling a ready controller skipped a second completed request. Forcing
  `wo.ac` on that same object with the private list left no matches until
  the filter cleared. This forced refresh isolates state retention.
- For the normal path set `cg.dy` with assets ready, supply the three
  rows and click 382,276 on index 34 through `ex.ab`. Select PvP and
  compact, then Escape. The controller reference cleared and credentials
  reopened at 2. A fresh controller with the private response and title
  click 9,455 showed row 1, no selected category, compact false. Escape
  again cleared the reference. Calling `wf.iw` alone misses the disposal.
- Resolve category with `ke.al`. The seasonal Deadman composite 603979776
  wins first, even for all bits set. Otherwise first matching nonzero
  mask in order wins, with Main as fallback. Masks in order are 4 PvP,
  2048 Hardcore, 536870912 permanent Deadman, the composite, 33554432
  Special, 1073741824 Leagues, 256 Speedrunning, 134217728 Fresh Start
  and 65536 Public Beta. Both 65540 and 536870916 resolved to PvP.
  `wo.ac` clears Fresh Start from the available category choices.
- Enumerate the 1,024 masks formed by membership and the nine individual
  category bits (split 603979776 into 536870912 and 67108864). Check
  category priority and the independent beta bit. For each mask test
  locations 0 and 1, all four membership toggle pairs, all four subsets
  of those locations and all four subsets of the resolved category
  and its successor modulo ten. `wm.ab` agreed with the intersection
  rule in 131,072 cases, accepting 36,864. Empty category and location
  sets mean unrestricted. Disabling both membership types excludes all.
- Call `pp.aa` with private row 1, matching membership and properties.
  Host was 127.0.0.1, id 1, beta false. Modes 0 and 2 gave game/JS5
  43594/443 and 40001/50001 respectively, each posting WorldChanged.
  On a beta-bit change the bytecode calls `xm.ap(I)V` at 579 before
  `client.ap()V` at 582. Reload closes resources, reopens cache with
  the selected suffix (`xm.ap` 294) and reaches state 0 at 409. This
  branch is a trace only. Neither a live host change nor an external
  launcher's persistence policy was exercised.

### Packed list consumers

Extend the [listener replay](#world-switcher-listener) across archive
12. Decode 10,330 scripts, excluding group 0 (two bytes, no valid script
footer). Compare integer opcodes, invoke targets and callback assignments
against the [revision names](../../data/osrs-dumps/symbols/clientscript.sym).
For archive 3, 25,272 of 27,208 files decoded in WidgetLoader. 1,932
lacked the IF3 marker and 19:19, 272:4, 415:70 and 428:4 had trailing
data. The decoded onLoad matches for 747 were 69:0 and 821:1. This
does not exclude dynamic bindings or other formats.

| Script and PC | What consumes the result |
|---|---|
| 747 at 133 | Ready calls 7269 at 156 and clears the timer at 160. Otherwise 162–184 installs 841. Browser execution stops before either path. |
| 841 at 0 | Poll 6500 again. Pending returns at 28. Success clears the timer at 7 and invokes 7269 at 27. |
| 7269 → 7271, 892, 7329 | Set the title, draw via PC 49 and finish setup. 761, 891 and 7272 also call 892. |
| 892 at 145–199 | Ten 6507 sort sites. Specific rows use 7296 (6506 at 11). Country groups use 7273. |
| 7273 at 20 and 196 | Start and advance via 7297 and 7298 (6501 and 6502 at 12). The three list wrappers call 7299. Follow 961 and 7295 through filtering to 960 at 70, 125 and 182. |
| 6916 and 6918 | Separate Fresh Start consumers. 6916 uses 6500/6507/6501/6502 at 0/13/36/97. 6918 uses 6506 at 13. No direct 6511 in the parsed scripts. |

**Current world.** Invoke `pr.bu(ILbm;ZB)I` for 3318 with guard −1
and world 1. The stack received 1. Check the branch at BCI 1498–1506
back to 1407 and `client.cj` at 1428. Calling handler 3318 from
[registerClientOps](../../web/rs/cs2/handlers/ClientOps.js) with a
recording pushInt returned 301. Script 7271 joins the number to the
current-world label at 33–38. Script 960 compares it to local 5 at
4–6 and 157–159 for the row and colour. Ten more scripts read 3318
directly (123, 125, 127, 435, 1658, 2290, 4399, 5257, 5923, 6269).
The discrepancy is observable at the handler. The earlier 6500 failure
blocks a claim about the displayed heading in this browser path.

Script 960 also assigns 970 to controls at 123 and 155. For 970 the
browser leaves logout to the originating widget action instead of issuing
a second request from opcode 5630. Compare [logout tab](../../content/interfaces/logout_tab.py)
and [action dispatch](../../net/browser_widget_actions.py) for group 69
close (5) and logout (25). These actions do not demonstrate a destination
transfer or establish that a list row can be used to hop.

### Independent controls

On `ae704743` and packed 2796, run `python -m tools.verify` with
the following selections. All 78 Python and 61 Node checks passed without skips.

```text
tests.test_game_login tests.test_cycle_login tests.test_protocol_rebuild
tests.test_protocol_session tests.test_web_cache_startup tests.test_web_asset_workers
tests.test_welcome_screen tests.test_construction tests/test_web_sparse_dat2.mjs
tests/test_web_scene_streaming.mjs tests/test_web_scene_frame_hold.mjs
tests/test_web_instance_terrain.mjs tests/test_web_scenery_animation.mjs
tests/test_web_completed_square.mjs
```

- The [Welcome input control](../../tests/test_welcome_screen.py) delivers
  a synthetic MAP_BUILD_COMPLETE while rejecting unrelated gameplay.
  [House palette control](../../tests/test_construction.py) keeps browser
  pending_load true before the build, queues the dynamic rebuild and clears
  pending_load on the following house tick. Stair and garden cases exercise
  the event subscriber. None requires a new browser packet.
- For an isolated missing input, use the delegated square/terrain fixture
  in [completed squares](../../tests/test_web_completed_square.mjs), outside
  the checkout. After a storage miss repeat the same ordinary build with
  only `incomplete: true` on the square reply. At terrain dispatch the
  ordinary key changed from present to undefined, resident stayed compact
  and carried no incomplete flag. Both returned the fixture terrain result.
  This checks the real map dispatch decision with substitute downstream
  builders. It does not prove a missing required model reached a visible frame.

### Isolated wire and lifecycle replay

- Feed [NativeClientR243.initial_position](../../net/native_client_r243.py)
  from asyncio.StreamReader using the project's PacketWriter and matched
  fixture streams. Use [rebuild_login](../../net/rebuild.py) for slot 1
  at 3200,3200,0. The framed message was 4,617 bytes. Whole delivery and
  delivery split after bytes 1, 2, 3 and 4,616 gave the same position.
  Yield to the task at each split and assert it is still pending. EOF
  one byte short raised IncompleteReadError. A complete ordinary rebuild
  in the first packet position raised ConnectionError on shape.
- Call [handle_game_login](../../net/game_login.py) with a memory reader,
  recording writer and no admission backend for the early rejection paths.
  Frame a four-byte revision 242 payload under 18 then separately under 16.
  The former returned 10 before revision handling, the latter 6.
- In Node use the unmodified [sendLogin](../../web/network/serverConnection/login.js)
  with an in-memory socket recording only message types. A protocol 1,
  revision 243 welcome triggered one login. Mismatch in either field or
  cancellation before welcome triggered none. login_error and a transport
  error surfaced a reason at close. A login_ok delivered after setting
  CLOSING did not reach onMessage. A duplicate valid welcome while OPEN
  produced two sends. The [bridge](../../net/browser_server.py) sends one
  welcome. Treat the duplicate as a synthetic robustness case, separate
  from ordinary retry and the one-socket guard. No live external connection
  was used for these checks.


## Startup and authentication controls

Source `ee4255c04f8dc1742561e7fb0242d94e1d844346`, tree
`38d0b6ac3adff9366d7200823fc33ac50e7e772b`, including social 1B.
The [input pins](cache-readers.md#inputs-and-reproduction) matched for D2,
named, both mapping tables, injected and named JARs, packed ZIP and DAT2.
Compared all 2,499 named files by path and bytes. Matched the [GPU ZIP](webgl-controls.md#fixed-inputs)
and 69 manifest entries. The cache transport manifest diff was empty and
the symbol tree matched [provenance](#provenance). Use the injected JAR
with OpenJDK 21, D2 runtime dependencies and the descriptor checks above.

### Archive flags and title gates

Read Client.runLoadingStages (`an.av(I)V`, direct/an.java 27–34 and
306–329). Join each `vm` constant by the **second** integer in
Js5Archive (`vm.<init>(II)V`). Check the four booleans at each
Archive.createArchive (`br.ad(IZZZZB)Lvv;`) call. The factory appends
false, the separate constructor supplies all five. Verified 23 call sites.
The columns give the unpacking policy, invalid group request, special
archive and range exemption flags in constructor order.

| Wave and archive IDs | Release groups | Shallow files | Request on mismatch | Special | Ignore range |
|---|---|---|---|---|---|
| First 4, 8, 10, 14, 15 | No | Yes | Yes | No | No |
| First 6, 17 | Yes | Yes | Yes | No | No |
| First 13 | Yes | No | Yes | No | No |
| Second 0, 1, 3, 7, 9, 11, 12, 18, 19, 20, 21 | No | Yes | Yes | No | No |
| Second 2 | Yes | No | Yes | No | No |
| Second 5 | Yes | Yes | Yes | No | No |
| Second 22 | No | Yes | Yes | Yes | No |
| Second 23 | No | Yes | Yes | Yes | Yes |

- Factory BCIs 31–178 and 1849–2121 in [creation order](../reference/browser-entry.md#loading-gates).
  At 2189 Archive (`vv.<init>(Lvn;Lvn;Lvu;IZZZZZ)V`) passes the first
  two flags to IndexDataBase (`vs.<init>(ZZ)V`) and stores the others
  in `vv.ag/an/ap`. See direct/br.java 255–266 and direct/vv.java 666–674.
- Fonts.create (`yv.ao([Lyl;I)Ljava/util/HashMap;`) at 1252 tries
  494,1447,1442,496,495,1445 in order, retaining prior successes.
  Both 8 and 13 resolved all six [font names](#packed-selector-and-title-inputs).
  Metrics were 257 bytes each. The count must reach six.
- Compare `by.di/dd/dz` at 1430/1491/1566 with Login.getTitleScreenSpriteCount
  (`uk.ao(Lvs;I)I`) at 1673. In [name order](../reference/browser-entry.md#title-input-and-world-choice),
  10/0 plus 8/{498,1228,2269,499,500,1649,2133,2137,501,811,697,699,1211,1213,814,815,816,817,818}
  gives 20 required. All three indexed additions 8/{2243,6786,8928}
  counted, giving **23**. All had nonempty file 0. Wide backgrounds,
  8921 and selector side arrows are outside that count.
- Re-read the [three checksum sequences](#checksum-and-allocation-cross-checks)
  from the injected instructions. Match each archive read to the next
  Buffer.writeInt (`ze.cm(II)V`), writeIntLE (`ze.ef(II)V`), writeIntME
  (`ze.km(Lze;II)V`) or writeIntIME (`ze.fw(IB)V`), including the literal
  zero writes. All 23 ordinary, seven beta initial and 16 beta deferred
  entries matched in order. No live beta exchange.

### Startup fault replay

Use [cache_server](../../tools/profile_terrain_draw.py), browser_slot,
Chromium 149.0.7827.0 with SwiftShader and a fresh 765×503 page per case.
Use route interception on the indices manifest to omit group entries,
retaining the name maps. For worker tests, observe Worker construction,
postMessage and terminate from a page init script. Hold and later forward
the original messages, or return a matching error id or invoke onerror
in a microtask, one fault per case. Observe progress, failure class,
state transitions, visibility and listener registrations. A progress value
is the last assigned phase, including when the bar has been hidden.

| Stimulus | Observed boundary |
|---|---|
| Return null for WebGL2 | No workers. Visible failure path with “No renderers available” and a module error. |
| Throw on first Worker construction | Module error, progress 0, original status, no title handlers or failure class at the 1.5 s sample. The pre-art CSS still hides progress. |
| Schema 0, then restore and reload | Both workers terminated before LOADING. Reload reached LOGIN_SCREEN at 95. No in-page recovery implied. |
| Withhold both initCache posts | At 45 for a further 350 ms, title actions hidden. Release reached 95 and title. |
| initCache error reply or worker error | Both reached ERROR at 45. Two workers created, two terminations per case. |
| Remove 10/3 only | Title art failure at 5 despite the two JPG names. |
| Remove 8/501 or 8/698 | Rune or checkbox failure at 25. The latter removes frame 1 between the required even frames. |
| Remove 8/811 | Reached title with mute hidden. |
| Omit 13/494 and 495 together, then separately omit only 496 | First reached title. Second failed at 35. |
| Return 404 for idx255 | Reached title using groups. With that same fallback, HTTP 500 on 13/494 failed at 35 and on 2/12 failed at 45. |
| Reject the first worker load (default avatar) | ERROR at 75, two terminations. Page lifecycle handlers already registered. |

The successful delayed run registered one each for Play click, login
keydown, form submit, pagehide and beforeunload. At the 45 hold the first
three were present. The initial delay observer used a string expression
blocked by the page policy. Passing a predicate function completed the
replay with the policy intact. Page disposal between fault cases also
produced incomplete HTTP handshake logs. No application change, timing
claim, device sign-off or guarantee about indefinite worker silence.

### Injected login and fragmented bridge headers

For Client.doCycleLogin (`client.ie(I)V`, direct/client.java 1755 onward)
use a headless client shell, inert callbacks and a scheduled-write sink.
Set game state 20, ordinary world, LoginState.readLoginResponseCode
(`lv.ly = ch.ab`) and fresh packet length zero. Attach a loopback
BufferedNetSocket (`vk.<init>(Ljava/net/Socket;II)V`, capacities 40000
and 5000). Use matched fixture streams in PacketWriter and the injected
packet buffer. Send [the local success reply](../../net/game_login.py)
and only the first three bytes of framed [rebuild_login](../../net/rebuild.py)
for slot 1. Wait for the supplied bytes before each cycle. Inspect
AbstractSocket.available (`vo.al(I)I`), state and bytes consumed.

| Total supplied from status 2 inclusive | Cumulative consumed | State after the call |
|---|---|---|
| 0, 1, 2 | 0, 1, 2 respectively | `ch.ab` → `ch.an` → `ch.av` |
| 35, 36, 37, 38 | 2 throughout | `ch.av`, still waiting even when only one header byte is missing |
| 39, then no additional bytes | 39 both times | `ch.ar`, payload length 4,614. The timeout counter stayed at 7 on both calls in this schedule. |

Check success length against `ju.ac` (constructor arguments 21,37).
BCIs 5936/5986 read and dispatch a mismatched length. 6029 checks the
whole advertised count. The account fields finish before 6449. Read
one opcode byte at 6521, test PacketBuffer.isNextOpcodeLarge
(`zd.ie(Lzd;I)Z`) at 6536, conditionally read another at 6552, then
read the two-byte size at 6705. The replay used the local one-byte
opcode only. Do not generalize this result to a fragmented large opcode.

- In state 20 with index 2, enqueue Escape via `fn.ax(II)Z`, advance
  KeyboardState.beginCycle (`fn.al(I)V`) and call Login.loginScreen
  (`ex.ab`, guard 1428992177). State and index stayed 20/2 and the
  key remained available. The [form cancellation](#focus-and-cancellation)
  result cannot be applied here.
- For response 64 followed by length 2 and two bytes, states after
  each byte were `ch.af, au, au, ab`. The first body byte alone stayed
  buffered. A following 23 selected init with retry 1 on the same port.
  With the retry already used, 23 reached 10/9. So did 2 followed by
  length 36, and 15 outside state 40.
- With 21 then zero, the first countdown sample was 179 and another
  179 calls returned to init. The general counter was zero. Starting
  separately at 1,999 in the response wait, 2,000 stayed there, 2,001
  selected init and switched 43594 to 443. EOF with a fresh retry
  allowance switched back. With the allowance exhausted, timeout and
  I/O each reached 10/9. Compare 7413, 7526/7537 and 7640/7651.
- With 61 then one byte equal to 1, both bytes were consumed and the
  flag was true. Adding a second trailing byte left both trailing bytes
  unread and the flag false. Both selected `ch.ac` but ended at 10/7.
  A 29 with length 3 and three empty strings consumed all six bytes
  and returned to 10. These are isolated input states.
- To exercise the injected return to 10, bind the client thread,
  initialized title flag, 6,274 zero varps and a config archive holding
  the actual file ids and bytes for 2/14. Supply an empty overlay index
  (terminating −1) for the stripped runtime. An empty shell lacked these
  dependencies. Client.postGameStateChanged (`client.jj(I)V`) at 167
  called Client.initVarbitCache (`client.yh()V`). The resulting sorted
  array had 19,926 entries and the id-indexed array had 20,411 slots.
  This tests the hook without loading any third-party overlays.

For [NativeClientR243.connect](../../net/native_client_r243.py) use an
asyncio StreamReader, recording writer and synthetic handshake. At each
prefix length 0–35 of the 36-byte success reply yield with the reader
pending, then separately finish, feed EOF or cancel. All 36 completions
returned slot 1 and staff level 2 before the rebuild. Each initial_position
then waited for its own frame and recovered 3200,3200,0. All 36 EOF and
36 cancellation cases closed the writer and propagated IncompleteReadError
or CancelledError. A stalled exchange with a 30 ms fixture deadline closed
on TimeoutError. **Length 36 in place of 37 was accepted** with unchanged
body. Slots 0 and 2048 failed. Codes 3,5,6,7,23 each raised LoginRejected
and closed. No automatic repeat. The [first packet controls](#isolated-wire-and-lifecycle-replay)
cover the next read separately.

### Setup, cancellation and admission

Use the [Welcome fixture](../../tests/test_web_welcome_login.py) with
temporary saves, prices and key, real loopback listeners, packed cache,
four CPUs and browser_slot. Generate disposable inputs in memory. Observe
only message types, flags, ordering, registration and save outcomes.
Bracket the real `_prepare` return with an asyncio event, optionally defer
process until released, and record attempts separately from successful
returns of [send](../../net/browser_server.py). For the last race only,
hold the bridge just before the actual login_ok write. Keep the engine
loop running. Remove all holds on retry.

| Boundary exercised | Observed result |
|---|---|
| Native socket closed after initial_position, before queue admission | No login_ready. Writer closing with at_eof false. Skipped admission, login_closed, no save. Waiting on EOF alone had timed out in the first fixture. |
| Native retained | fully_ready, duplicate refused with 5, normal disconnect saved. |
| Raise CancelledError after `_prepare` work | login_setup_failed, login_ready set, logged_in false, browser login_error, no admission or save. |
| Hold setup through the real 10 s event wait | Browser login_error for timeout while login_ready still clear. Release after upstream close led to login_closed and no save. |
| Pause engine admission only | Browser received login_ok with login_ready set, bound and fully_ready false. Close before release gave EOF, login_closed and no save. Retain through release gave engine admission and a save on disconnect. |
| Drop WebSocket while setup held | After release, attempted login_ok without a completed send. No admission or save with upstream closure observed before process. |
| Chromium Escape while setup held, twice on the same page | Title returned before login_ready. Both releases attempted login_ok, both reached login_closed without admission or save. Second attempt still classified as new. |
| Chromium Escape while login_ok write held after binding | Title returned. With the upstream still open the engine admitted the player before the attempted send could complete. Releasing the write closed upstream, unbound the session and saved it. Same-page retry used a second socket and found a returning player. |

After each completed cleanup the player table and registry no longer
held the slot. The delayed send establishes a possible ordering under a
controlled pause. It does not measure its frequency in ordinary play.
The [I2 cancellation](#browser-title-and-cancellation-replay) and rejection
controls cover the earlier UI boundaries. All login connections used loopback.

### Packed login scripts and preferences

Split 2/19 and decode using [VarcIntType](../../web/rs/config/vartype/VarcIntType.js).
Of 1,595 definitions, 654 were persistent and 60 of those carried array
types. Use [parseScriptFromBytes](../../web/rs/cs2/Script.js) on the same
10,330 scripts as the [list scan](#packed-list-consumers). Traverse
opcode 40 with a visited set per root. Count distinct operands of
1/25/42/49 (varp, varbit, Varc int and string reads) separately. Do not
infer execution from that graph.

- 626 passes 128,896,128,896 to 605 at PC 4. It writes 1338–1341.
  876 writes −1 to 171 at PCs 6–7 and reads varbits 12372,12983,12384
  at 24,28,36. The 180 scripts reachable including 876 had 146,259,21,3
  distinct read ids respectively. 901 reads 171 at 98 and 284, writes
  it at 111 and reads 1225 at 286. See [revision symbols](../../data/osrs-dumps/symbols/varc.sym).
- On the returning retry above, observe runClientScript entry and return
  and handleWidgetPayload return. Wrap the current VarManager getters
  for each call and restore them afterwards. Record ids only. Observed
  the selected roots 2498,828,5141,626,876,385,4717,4722,4716,4721,5224,
  4517,4518,5937,5929,3932,876 in order. All returned true. This list
  excludes other callbacks. The first wait expression was blocked by
  CSP. The repeated run used a function predicate without changing CSP.
- Both 876 intervals touched 40 varp, 47 varbit and 17 integer Varc ids.
  Persistent integer reads included 1292,41,383,199,175,439,440,946,202,68.
  Persistent string reads were 564 on the first and 564 plus 944 on
  the second. Both ended with panel −1 inside the wrapper and 3 after
  dispatch on root 161. Counts include nested getter calls. This does
  not prove that every branch, listener or native script ran.
- In Node bind [VarcPersistence](../../web/game/vars/VarcPersistence.js)
  twice to a recording event target and use [VarManager](../../web/rs/config/vartype/VarManager.js)
  with the packed flags. One pagehide and one beforeunload handler.
  Both events in succession wrote once. A fresh manager restored integer
  41 and synthetic string 564, excluding 171. Denying writes and reads
  cleared dirty state and left a replacement manager at defaults.
  Re-enabling storage restored the earlier saved value. An unversioned
  object was ignored. Compare [native preference serialization](#mode-and-response-replay).

Focused controls on this source used `python -m tools.verify` with
`tests.test_game_login tests.test_cycle_login tests.test_protocol_rebuild tests.test_protocol_session tests.test_web_cache_startup tests.test_web_asset_workers tests.test_web_cs2_welcome tests.test_welcome_screen tests.test_protocol_social tests/test_web_sparse_dat2.mjs`.
All 49 Python and two Node checks passed with no skips. The live controls
here concern startup and admission. The earlier [full four-login result](#runner-diagnosis-and-entry-control)
remains tied to its recorded source.

## World preparation and presentation controls

Replayed `80eb6355a200796d93ce57adb3cbc58e238dae63`, tree
`6d0a3271dfdb630fed129465c88d89a8dcb8e1c0`. Rechecked the [input hashes](cache-readers.md#inputs-and-reproduction),
all 2,499 named paths and contents, the D2 bundle verifier, GPU archive
and manifest, transport reference hashes and [symbol tree](#provenance).
Temporary probes ran outside Git against isolated loopback saves.
Only the diagnostic HTTP responses were instrumented. Project client,
tests, cache and configuration stayed unchanged.

### Required files and the GPU path

Use [E7–E8](#control-flow-checks) with the D2 direct and injected views.

- RuneLiteMapLoader.load (`rl4.rg()Z`, direct/rl4.java 196,204) calls
  getFileIds at BCIs 54/109 and loadData at 76/131. Null files in a
  listed group can return false at 163. The model check at 248 can
  return false at 264. For expanded-only regions the corresponding
  reads at 982/994 and test at 1052 set a per-region decision.
  areRegionObjectModelsLoaded (`rl4.zt([BII)Z`) tests flag 16 at 160
  and calls ObjectComposition.needsModelFiles (`oa.os()Z`) at 176/214
  or 234. The supplied GPU plugin sets ZBUF (0x10) in setupGpuFlags.
  Check strict interior limits and the instance exception before
  treating a definition as required. No player or NPC pose test here.
- For centre chunk 402,402, the normal footprint spans regions 49–51
  on both axes. With expansion zero it still prioritizes the exterior
  ring at 2489 after building. The optional decode above and the
  priority request have different purposes. Use the actual packet centre
  for other entries. A browser job's border is relative to its 64² core.
- For the root, distinguish callback dispatch at 2611/2628 from GPU work.
  DrawCallbacks.loadScene(Scene) has an empty default. GpuPlugin.java
  1668–1969 implements the world-view overload. Compare zone translation,
  dirty state, 3×3 neighbourhood, instance templates, sizing, allocation
  and upload. Client.applyCompletedMapLoader (`client.dh(Lrl4;)V`)
  refreshes piles at 359, conditionally swaps at 433 and calls build
  completion at 438. GpuPlugin.swapScene at 2070 transfers reusable
  zones, retires displaced storage and updates roof associations.
- Scene.beginDraw (`eu.ob(ZZ)V`) calls preSceneDraw at 476.
  Scene.drawGpuScene (`eu.hu(Lfx;Lfx;)V`) calls drawZoneOpaque at 243,
  processes dynamic objects, tiles, temporary objects and renderables,
  then pass 0 at 376. Scene.drawAlphaPasses (`eu.bk(Lfx;)V`) calls
  pass 2 at 32, drawZoneAlpha at 90, pass 1 at 198 and postSceneDraw
  at 207. See direct/eu.java 5339,5362,7280–7300,11303. Check GPU
  preSceneDraw/top-level projection, depth clear 0 and GREATER, dynamic
  and temporary submission, pass handling and postSceneDraw at
  840–1348. draw(int) at 1475–1517 blits a valid scene framebuffer,
  draws UI and swaps buffers. These are source and bytecode checks.
  An installed scene, even after the client queues opcode 61, does not
  establish a displayed frame.

### Square fault and first frame replay

Use the [Welcome fixture](../../tests/test_web_welcome_login.py) with the
[I1 isolation](#runner-diagnosis-and-entry-control), four available CPUs,
Chromium 149.0.7827.0, SwiftShader and a 1000×640 viewport. Use a fresh
page and new save per fault. Extend instrument_http in a temporary harness,
passing WebSocket upgrades through unchanged. Observe only the requested
JS responses. Leave the actual worker, geometry, streaming queue, renderer
and network running. Repeat without a fault on a returning save.

1. Split archive 5 with CacheStore, ArchiveIndex and read_group_files.
   All 2,964 indexed groups contain nonzero-length files 0 and 1.
   Group 25287 has 38 three-byte files and is excluded by
   [map_loader](../../engine/map/map_loader.py). Of 2,963 maps, 427 have
   just a single zero terminator in file 1. These have valid empty scenery.
   Group 12850 contained 60,239 terrain and 11,135 location bytes.
   Group 13106 had 3,009 location bytes. Test a real hole separately
   by giving CacheIndex the complete packed fileIds and calling
   [SceneBuilder.readSceneFile](../../web/rs/scene/SceneBuilder.js) via
   MapFileLoader at 47,66, beside indexed 46,66. Both calls returned
   undefined without marking missingFile. No fetch was needed.
2. For an indexed miss, discard just file 1 **after** the awaited read
   and **before** the length check, for every request of the named pair.
   For a thrown read, raise instead. For a model miss, return undefined
   from LocModelLoader.getModel for location type 1124 only. Record
   input.square, initial key presence, scene.incomplete, attempt.key
   presence and resident availability after residentSquare. Observe
   sceneProbe.publish in MapManager immediately after grid commit.
3. At [drawGroundedPose](../../web/scene.js) count local and other
   submissions. In the first non-held state 30 draw without a mask,
   bracket each with WebGL2 ANY_SAMPLES_PASSED. Read available results
   later. Capture the scene canvas synchronously after finishSceneFrame,
   mask decision and presentMinimap. Also inspect a later page capture,
   testLocAnchors and testLocAnimation. A submission can fail the depth
   test. A passing sample can still be covered later. The canvas capture
   identifies game output before browser composition or physical scanout.

| Run at 3222,3218,0 | Worker and publication | Observed output |
|---|---|---|
| Control | Both ordinary jobs retained keys, published 50,50 and 50,49 | First unmasked canvas showed local player, fountain, buildings, bushes and paths. Anchor 24970 at 3205,3221, shape 10, sequence 478. |
| Indexed 50,50 location miss | Both jobs incomplete, keys cleared, residents retained, same targets published | Player and paths, no surrounding buildings, bushes or fountain. Empty anchor, no sequence. Minimap walk still sent. |
| Model miss | 1124 branch reached, both keys cleared, both residents published | Entered 30 with draw and minimap walk. No claim that a particular missing mesh was visible. |
| Indexed 51,50 location miss | Border-only for these browser targets, both keys cleared, residents published | Centre fountain and sequence retained, local player and minimap walk present. This square can be required by the native footprint. |
| Simulated unindexed location | Repeat the 50,50 drop with absent forced true only for that file. Both keys survived | Same absent fountain. This is a classification control, separate from the real unindexed pair. Key retention alone does not prove a completed record was written. |
| Thrown 50,50 read | Both jobs failed. No grid publication | Returned to state 10, root −1, no current scene, session hidden. |

The [cache path](../../web/rs/cache/CacheIndex.js) retries a sparse miss
and can fall back to group HTTP. Fetch rejection and invalid archive
splits can throw. A missing return value from a previously indexed read
was deliberately injected here. The run establishes the consequence
of that value, not its prevalence or a normal network failure mode.

### Draw, input and replacement controls

- The direct control reached the world-ready callback in 25 with 161,
  session hidden and no minimap hit geometry. Focus followed at 30.
  The first unmasked frame had a positive local sample and **zero**
  NPC submissions. A later frame had nine nonlocal submissions. The
  same absence on the first frame occurred in the location and border
  runs. This does not identify every NPC that should have been visible.
- On the returning control the first ready masked draw at 378 also had
  a local submission and zero NPCs. The first unmasked draw after Escape
  had a positive local query and nine NPC queries, seven positive. The
  minimap click geometry was still absent at that draw. The later
  [minimap check](../../tests/test_web_welcome_login.py) matched the
  actual transmitted tile. In a separate fresh entry click 12 CSS pixels
  east of the minimap centre. Screen 904,84 resolved to 3224,3216,
  the walk named that tile, the server moved there and the scene was
  interpolating from the previous tile. Do not assume these coordinates
  for another camera yaw.
- Use telejump on the isolated session. Change plane 0→1→0 at 3222,3218,
  then visit 2965,3380 and 3208,3220. Observed publication sets were
  50,50 + 50,49, then 46,52 + 46,53, then 50,50 + 49,50. At the last
  position testLocPoint projected a triangle and ray-tested 24970 at
  3205,3221 at screen 229,367. At spawn the same helper returned no
  point. Do not equate an anchor with a currently selectable triangle.
- Hold waitForInitialWorld with the fixture, close the socket, wait
  for 10 then release. No late reveal, scene or interaction view.
  [Window replacement](../../tests/map-loading-regression.test.mjs),
  [GPU upload cancellation](../../tests/map-geometry-upload.test.mjs)
  and [instance replacement](../../tests/test_web_instance_terrain.mjs)
  separately exercise obsolete work, late older results, a normal
  rebuild during instance preparation and cancellation on exit.
  [Floor invalidation](../../tests/test_web_scene_streaming.mjs),
  [spawn reuse](../../tests/test_web_square_npc_instances.mjs) and
  [menu checks](../../tests/test_web_world_menu.mjs) cover stale picks,
  a replaced NPC slot and an obsolete Examine action. These controls
  do not time every transition or certify instance pixels.
- For a separate pile check, call GroundItemStore.update with five
  distinct UIDs at the same root tile, synthetic nonstackable item IDs
  1,2,3,4,2 and prices equal to IDs. Supply ready mesh entries keyed by
  item ID and quantity 1. Pass getAllStacks to updateGroundItemMeshes
  then rebuildGroundItemsForMap at 3200,3200, level 0. The callback saw
  1,2,3,4,2, while getPileAt reversed for the menu gave 2,3,2,1,4.
  The injected client selects at most three distinct IDs for display.
  This measures callback selection, without assuming five visible models.


### Welcome mounting and release

Use the [same-page controls](#same-page-and-account-changes) for account
changes. For the frame comparisons use the isolated fixture above. Hold
one await at a time in [WidgetManager](../../web/widgets/WidgetManager.js).
Record state, requested root, active mounts, session and overlay visibility,
mask, focus, scene interaction view and minimap click geometry separately.

- Before setRootInterface starts for 378, let the world settle. State
  stayed 25 with 161, worldReady true, session hidden and mask set.
  After release the session showed 378 in 30. Four page captures at
  least 520 ms apart kept the same membership panel. Scene draw counts
  increased 169→209→247→285 and fountain frames went 3→2→3→2.
  The scene had an interaction view, but no minimap click geometry.
  Clicking 50,100 produced no walk or widget action. Escape restored
  161. No optional sparse prefetch call was observed while masked.
- Double click Play at 500,330. Hold before opening 161, then before
  installing 162 and 163 in succession. One action 72. The initial
  hold kept Welcome visible. The mount holds left the session visible,
  overlay hidden, mask set and canvas unfocused. With 162 alone at
  161:96 there was still no reveal. Releasing 163 at 161:93 cleared
  the mask and focused the canvas before minimap click geometry.
  Repeated with the root hold inside prepareGroupForOpen. The
  root ID had already changed to 161 while the previous presentation
  was still visible. IDs alone cannot date a frame.
- Close during the real prepareGroupForOpen await for the returning
  161. After closure and release, state 10, root −1, no scene, no
  interaction or reveal. An earlier diagnostic suspended **before**
  setRootInterface assigned its request token and then explicitly ran
  the deferred call on the cleared manager. It produced hidden root
  161 in state 10. There is no demonstrated suspension there in the
  production caller. Keep this artificial ordering separate from the
  real await. Neither check proves all listeners are retired.

### Matched Welcome images

Click the banner at 500,151 in the ordinary returning browser fixture.
Observed one action 76 and roots 161→378→161. On another returning
login in the same isolated server, compare the captured replacement
root with a **browser-rendered modal control**. Temporarily suspend
updateWidgetsOverlay during the comparison to prevent the normal
restoration gate hiding a non-161 root. Call setRootInterface(165,true),
openSubInterface((165<<16)+40,378,0,true), restore the server text
at child 6 and run 1207 with 781,1104,"Play",0,0. Show the widget
overlay and request a redraw. Confirm group 378 and modal type 0 at
the target. Capture once with the scene mask and again after clearing
it and requesting scene and overlay draws.

All three 1000×640 RGB images compared equal, including membership,
Play and banner. Omitting 1207 left the spinner, so compare like
script state. This isolates the host choice in one renderer. The
control did not transfer every native pane or reproduce the RuneLite
GPU compositor. Keep the [owner’s RuneLite result](../plans/webgl-interfaces.md#shared-welcome-checkpoint)
separate from this image comparison.

### Membership panel geometry

1. Compare `3/378:66` (type 4 under child 62) and `3/165:40` in packed
   2796. At 1000×640, game canvas 974×640, log widget 66 at
   [renderWidgetTree](../../web/widgets/gl/widgetsGl/renderWidgetTree.js).
   The text box started at 704,296, size 132×82. Parent clip
   [620,840)×[292,382). Font 495, advance 14 vertically, both alignments
   1, shadow on. Use the full runtime string, including the blank line,
   both orange renewal segments and explicit breaks. The four RGB panel
   crops had identical SHA-256 prefix `a3977c12f274`.
2. Decode sprites 8/495 with SpriteBufferState.decodeSpriteBuffer
   (`iz.as([BI)V`, guard −602439270). Construct Font (`abd`) using
   13/495 and zh.ax, za.aj, za.ac, aaz.ab, za.aq, mo.ag. Use
   Rasterizer2D.setRasterBuffer (`zk.de([III[F)V`) and setClip
   (`zk.db(IIII)V`) over a fresh 974×640 solid grey raster per case.
   Call FontTypeFace.drawLines (`abq.bh(Ljava/lang/String;IIIIIIIIIIZ)I`)
   with the captured string, 704,296,132,82, 0xffff00,0,256,1,1,14,false.
   The final boolean is the default. Across 10,330 parsed scripts
   (exclude the two-byte group 0), none contained 1153 or 2153 to
   set the type-4 trimming flag.
3. In WidgetRenderer.drawInterface (`gh.at([Llw;IIIIIIIIIILwx;II)V`)
   check inherited clip at BCI 35, restoration at 5080 and the type-4
   font call at 5914. See direct/gh.java 107–111 and 745. It tests
   intersection but does not set a new text-box scissor there.
   [Browser text](../../web/widgets/components/TextRenderer.js) uses
   similar baseline arithmetic but the tree clips each child to its box.

| Clip applied to injected font | Ink rows including shadow | Foreground pixels |
|---|---|---:|
| Full canvas | 275–401 | 1,526 |
| Parent panel | 292–381 | 1,097 |
| Browser child rectangle | 296–377 | 895 |

Font baseline, max ascent and max descent were 12,12,4. Nine lines need
128 pixels by the centring formula. Count only exact yellow and orange
(0xffff00 and 0xff9040) pixels at X 704–835, Y 272–401. The browser
and child-clip masks had zero differing positions. The parent allowed
202 more foreground pixels and still clipped the paragraph. This
isolates the extra clipping from the text overflow. The native check
executes the injected font at matched geometry. It does not capture a
live RuneLite window or establish a service-specific message.

### I4 verification selections

Run these two selections separately from the checkout with packed
2796 and the shared browser lock. Use Bash for the brace lists. The second
command used Linux CPUs 0–3, which were available on this runner.

```sh
python -m tools.verify tests.test_protocol_rebuild \
  tests.test_welcome_screen \
  tests.test_web_cs2_welcome \
  tests.test_construction \
  tests.test_instance_swap \
  tests.test_instance_region \
  tests/test_web_{scene_streaming,completed_square,shared_scene,scene_frame_hold,instance_terrain,scenery_animation,actor_tile_selection,npc_scene_pass,scene_raycaster,camera_viewport}.mjs \
  tests/{map-geometry-upload,minimap-input,minimap-projection,scene-chunk-cache}.test.mjs
taskset -c 0-3 python -m tools.verify tests/{map-loading-regression,map-stream-policy,map-far,immersive-roofs,minimap-walls,minimap-worlds,minimap-floors,scene-buffer}.test.mjs \
  tests/test_web_{actor_lighting,npc_ecs,square_npc_instances,world_menu,camera_follow,scene_normals,height_map,world_entities}.mjs \
  tests.test_web_scene_depth \
  tests.test_web_world_menu \
  tests.test_ground_obj_interaction \
  tests.test_web_welcome_login
```

Both passed without skips, including fresh, Play, Escape and mobile
in the unchanged four-login sequence. The system Chromium wrapper
pointed to a missing executable. The project fallback installed by
`python -m tools.browser_test_config` launched successfully. In the
first temporary observation harness the HTTP wrapper tried to inspect
a WebSocket upgrade as an HTTP response. That blocked the diagnostic
login. Passing the upgrade through fixed the harness. Neither runner
issue establishes a client failure.

## Ownership and coverage review

I5 used `54cbdb4827c912605285a505890be11c80cdfac0`, tree
`a2e00ef92ffaffce2aeb3fb814dbf915937e10de`. Only guides and audit
documents changed from the I4 test base through this revision. Repeated
the [input checks](#provenance), D2 bundle verification, 2,499-file
comparison, all 69 GPU manifest entries and cache validation. Generating
the transport manifest with `python -m web.cache_transport --cache "$OSRS_CACHE_2796" --cache-id 2796 --revision 243`
matched web/game-cache.json. The complete symbol tree matched the pin.
Independent client, browser, server/technique and review traces were
checked against specific branches, packed inputs and isolated replays.
Use the [ownership matrix](../reference/browser-entry.md#lifetime-and-ownership-matrix)
for the resulting allocation of work.

### Native entry and exit dispatch

Reconciled the 104 prior declaration rows against named/mapping/methods.tsv,
null-only exclusions, named/direct declarations and the last instruction in
each injected Code attribute. Used classfile parsing for I5. The javap
procedure above gives equivalent offsets. Resolve branch targets and
constant-pool references for the exact descriptor. Two prior citations
changed after following dispatch. The index now also includes initialize
and its virtual target.

1. **E1.** GameEngine.initialize (`uu.initialize()V`) loads GAME_FIXED_SIZE,
   calls setSize at 4, the virtual override at 8 and start at 12.
   Client initialization (`client.acz()V`, descriptive lead in the index)
   calls cache setup at 628 and passes **765, 503, 243, 1, 43** at
   723/726/729/732/733/735. The same offsets in `client.init()V` pass
   **765, 1380216496, 243, 1, 92**, as in the named source.
   The **503, 114** height/guard pair belongs to `client.acm()V`
   (direct/client.java 31744–31863). The cache counts differ too.
   Follow the maximum archive ID excluding 255 through ox.al, client
   class initialization 218–225 and the factor at 621. For 26, multiplying
   by 23949557 then −1578124451 gives 26 modulo 2³². Substituting
   −1384609379 gives signed −323742566. Do not substitute either copy
   for the override. GameEngine.startThread (uu.ahb) stores height at 102
   with factor 446236819, inverse 786781595. GameEngine.run at 35 calls
   initCanvas (uu.tk), then addCanvas (uu.ahs at 4 in tk). Container
   dimensions, minima and applicable insets determine the canvas before
   setup. This identifies the supplied initialize route. It neither
   launches an external applet nor fixes the final viewport size.
2. **E8.** Client.doCycleLoggedIn (`client.in(I)V`) at 207/210 passes
   −2099873416. In doNetworkCycle (`client.jh(I)V`), 1 calls
   processPendingMapLoads (`client.pv()V`). For a completed root, 29/39
   test done and assign client.uz, 44/48 clear tg and dc, 92 calls
   applyTopLevelMapLoader (`client.rh(Lrl4;)V`) with state 25 expected.
   A child has its own branch from 121. The packet reader at 98 can now
   run with the block flag clear. A false result passes 131/133/136 to
   219. The 100-packet limit without an active group also goes to 219.
   Both call processCompletedMapLoadInternal (`client.ws()V`) at **220**.
   BCI 160 belongs to the other guard outcome (compare −1406843849).
   The separate initial state-25 path still uses er.du.
3. **E8/E9 overlap.** Check `client.jz(Ldo;B)Z` against direct/jo.java
   89, 100 and 50. Ordinary logout 85/0 calls iy.ay at 11151.
   Reason 96/1 reads at 2498 and calls cp.ah at 2507, logging out
   before reason handling. Hop 0/−1 enters 45 at 7731, closes the
   socket at 7738 and calls pp.aa at 7749. These exits can return false.
   Searching all 769 injected classes for putstatic client.uz of type
   Lrl4 finds only pv 39, ws 29 and nv.dr 233 (non-30 replacement).
   If a promoted value survives, ws clears it at 29. The state-25
   check at 32–54 is assertion-dependent. It can apply at 56 and set
   LOGGED_IN at 63. Test a replacement completing on the logout, reason
   or same-beta hop cycle with callbacks and assertions tracked. This is
   static reachability under the stated conditions. No such packet race,
   GPU swap or stale image was observed live.
4. **Loss.** Content type 205 at ej.gm 19, script 5630 at bj.bz 25
   and the dual-idle path at client.in 6803–6828 can set 250. Account
   for decrement before loss processing, the >750 idle path and flush
   failure. Client.handleConnectionLost (xf.bg) takes logout at 71 for
   a positive timer. Otherwise it stops timing, enters 40, retains the
   current socket and detaches the writer. Check jw.au lines 79–97 for
   closure outside 20/40. Response 15 in 40 reaches Client.resetForReconnect
   (hi.aa) at client.ie 7344 and slot initialization at 7353. Writer,
   menu, minimap, destination, players, NPC targets and containers are
   reset and 30 entered before the slot import. No ordinary success
   rebuild or Welcome replay here. Response 21 in 20 is a separate wait.
5. **Logout.** In iy.ay follow execution order, including 5/10/18,
   projectile references 51/116, slots at 42, input 88, GC request 24,
   audio 72/77/31/100 and title transition 107. Count reset and injected
   tick hook 58/62, optional CRM close 127 and item bits 131 do not
   establish a remote acknowledgement. Check cr.on 76 → cr.ax → cr.xc
   before removal (event conditional on map regions, draw callback
   separate), df.pf at 154 and primary reinsertion at 30. See direct/df.java
   952–994 and eu.java 11581–11604. Count 23 conditional clearFiles
   calls (vs.cd) in lv.bf. Compare lm.aj 177–186 with uu.ai 2814–2860.
   For a fresh title gu.al 785 passes false to vu.aj, which writes 3
   when connected. Requeue is separate at direct/vu.java 1580–1673.
6. **Shutdown.** In direct/uu.java compare stop 1365–1373 (now + 4000)
   with the injected run loop 1551–1583 (tests zero) and destroy
   2666–2675 (wait 5000). Kill marks killed at 21. Listener removal
   and shutdown are best effort. Frame exit 69 can precede task closure
   and the final hook. In client.iv check Varcs 83/49, recorder 59/63,
   packet 72, mouse/wheel 151/98, PCM 120, JS5 37, disk 142, URL
   requester 162/166, handles 172 and executor 133. ArchiveDiskActionHandler
   waitForIdleCycles (ir.aq, direct 102–125) can wait once then clear both
   queues. Compare vt.run 24–73. This is insufficient evidence for a
   guaranteed drain or cancellation of all pending RuneLite map loads.

GPU 1.13.10 GpuPlugin.java 1078–1085 and 1475–1517 mark and test frame
validity. At 1647–1665 a state below LOADING invalidates the scene FBO,
while STARTING releases the texture array. Compare deferred zone dirtiness
1348–1433, discarded staging 1676–1711, overlap conditions 1736–1828 and
1942–1970, child release 2052–2066 and root replacement 2070–2117.
Plugin shutdown 444–486 changes callbacks and pacing and conditionally
releases renderer resources on the client thread. No blanket child/staging
sweep or hardware reclamation follows from the logout callback alone.

### Same-worker replay

Use Linux CPython 3.12.16, Node 24.24.0, Chromium 149.0.7827.0 with
SwiftShader, CPUs 0–3, a fresh 1000×640 page, the project browser lock,
temporary key, prices and saves and the real loopback servers as in
[test_web_welcome_login](../../tests/test_web_welcome_login.py).
Keep the same page, context, pool and server for this entire sequence.
No secret or account text is needed in the observations.

1. In a temporary harness extend instrument_http only for the application
   module. Expose read-only observations of the client, renderer, pool,
   worldReady, connection and sceneryVars by closure. Preserve upgrades
   and update response length. In a page init script wrap Worker to count
   initCache payload fields, chunk posts and termination. Forward every
   argument. At title wrap fetch inside the existing worker. Record only
   group paths containing `/scene/cache/2796/`. Reset counts before each
   login action. Count successful WebGL2 creates and matching deletes by
   object identity in WeakSets for canvas **map only**.
2. Enter fresh A, logout via 161:46 then 182:8, wait for state 10 and
   server removal. Return as A, dismiss 378 with Escape, logout again,
   then enter fresh B. Sample after 30, root 161, unmasked and minimap
   clickGeometry. Inspect the same worker object throughout. Keep the
   [earlier rejection control](#same-page-and-account-changes) separate.

| Sample | Latest worker init payload (files / sparse / channel) | Worker group fetch calls so far for this visit | Other state |
|---|---|---:|---|
| A first | yes / yes / yes | 0 | 25 loaded groups, 1 scene resize listener |
| A logout | unchanged | 0 | Root −1, 0 groups, 0 scene resize listeners, 25 NPC actors and 17 types still referenced |
| A return | absent / absent / absent | 74 | 26 loaded groups, 1 scene resize listener |
| A second logout | unchanged | 77 | Root −1, 0 groups, 0 scene resize listeners, 24 actors and 16 types still referenced |
| B first | absent / absent / absent | 17 | 25 loaded groups, 1 scene resize listener |

Both later samples began with 2/3, 7/28515 and 7/26632. No archive 5
fetch appeared in those windows. These are **calls**, including possible
HTTP cache hits. They are not settled totals, transferred bytes, avoided
misses or latency. Counts can vary with scheduling. The main sparse
object, channel and chunk subscription survived. Cumulative chunk posts
were 40 at first logout and 41 at second play. This does not date a
specific post relative to reinitialization. At each logout the CS2
token changed, scene, interaction view and map manager detached, and
worldReady was false. A local name was still set and pool affinity
held 16 then 15 entries. Program, shader, buffer, texture, sampler,
VAO, framebuffer and renderbuffer balances all returned to zero.
This excludes the widget context, unreachable objects, driver memory
and later callbacks. It measures API pairing only.

### Delayed writes and failure controls

Each variation starts fresh. The deliberate faults below are **open
application cases** even when the surrounding functional suite passed.

| Control | Observation and boundary |
|---|---|
| After first logout hold the return of the next pool.initCache **after** awaiting its real replies. Record setVars by state and object identity. Close the connection during the hold, wait for state 10 and server removal, then release. | The reset call in 20, current vars in 25 and a late old object in 10 reached setVars. No old scene appeared. The first harness tried to press a hidden title button after this return to form. Repeating with the already visible form completed B's login. |
| Repeat, restore the original init method for B and keep A's continuation waiting. Capture the identity of A's vars at the hold. Release only after B reaches the play sample. Count fulfilled setVars replies 500 ms later. | Six acknowledgements before release, seven afterwards. The extra call in state 30 used A's object, distinct from B's current one. B retained the scene and root. This demonstrates an acknowledged stale write under controlled scheduling. Values could be equal on these saves. No claim of visible corruption, account disclosure or natural frequency. |
| Dispatch an ErrorEvent named error on worker zero after A logs out. Attempt the same login. | One termination, no second init post, form at 10 with no scene and server removal. This triggers the error handler directly. Compare the [Windows loss and restart](webgl-measurements.md#windows-reconnect-and-linked-paving-results) and [healthy walks](webgl-measurements.md#windows-healthy-walk-result). A silent loss has different settlement semantics. |
| After title make the map context's first vertexAttribI4ui throw once at scene.js 186, after takeSceneResources. | The connection closed and state returned to 10. Two programs, one buffer, 27 textures and two samplers still lacked matching deletes, equal to the title balances. Forced JS exception only. No proof of permanent allocation or the behaviour of a real GPU failure. |
| At B play use WEBGL_lose_context on map. Wait for webglcontextlost, request restoreContext and sample after 900 ms. Close the page and await removal. | defaultPrevented false, isContextLost true, connection OPEN, session shown, worldReady true, 30/161. Server players reached zero on close. No guaranteed restore, hardware verdict, proof of final heap release or back-forward cache test. |

For the late write compare scene.js 89–99 with OsrsClientApp.js 209–233,
298–318 and 367–397, RenderDataWorkerPool.js 122–136, RenderDataWorker.js
475 and 863–875, WorldMapTileJob.js 33–47 and WorldMapArchiveRenderer.js
381–382. The worker consults its current selector when resolving transformed icons.
net/browser_server.py 914–916 sends tick vars on change. A later tick is
not guaranteed to repair the write. The page abort check still rejects
the old scene.

**Isolated Node controls.** Use the checkout modules with Node
`--input-type=module`. Use Promise.withResolvers to hold only the
specified operation. These controls separate the mechanisms from the
particular saves, browser permissions and rendered output.

- Instantiate OsrsClient, WorldMapController(undefined, noop, pool)
  and a one-member RenderDataWorkerPool with a mock member. Hold only
  its initCache request. Forward setVars to WorldMapTileJob.prototype.setVars
  on an object with empty rendererOptions. Use manifest source cache,
  empty rendererAssets, hasLoadedScene true. Set scenery vars to
  `{varps:{1:11}}`, start loadScene at 3222,3218,0 with those vars,
  abort the scene, set varp 1 to 22 via setSceneryVars, release init.
  Observed 11 → 22 → 11 on the tile owner and AbortError. The client
  VarManager stayed at 22. This uses distinct artificial values.
- Keep the real pool and spawnWorker wrapper. Substitute a Worker that
  records posts and sends no replies. With one member, loadNpcPose
  resolved undefined after its 3 s timer. The reservation count was
  still one and a second request returned busy. Deliver the first
  onmessage reply and drain microtasks. Count zero. Dispatch a map on
  square 50,50, abort its signal and withhold the reply. The caller got
  AbortError, load and cancelLoad shared ID 2, pending stayed one and
  the next map queued. terminate rejected the queued caller, stopped the
  stub and reduced queue and pending to zero after settlement. This
  isolates a silent member from the explicit error event above.
- Give CacheIndex.read(7,1,store,coordinator) a store throwing
  GroupMissingError and reporting missing. Close WorkerJs5Coordinator
  immediately. Pending size went 1 → 0. The replacement rejection still
  reached the fetch stub for /scene/cache/2796/7/1.dat2 and surfaced its
  499. No external request. Compare CacheIndex.js 50–77 with
  Js5Coordinator.js 35–81 and RenderDataWorker.js 200–230.
- Use a WidgetManager loader returning one type-4 child 6 with text
  fresh per group. Delay group 378. Call handleInboundUi on a new
  client with widget action set_text for 378:6 and text old. After loader
  entry call resetWidgetSession then resetSession. Resolve the loader,
  await work and mount 378. The token changed but lookupGroups contained
  378 and the mounted text was old. Mount 161 **before** the delayed
  action and repeat. No stale lookup and mounted text fresh.
  See WidgetManager.js 65 and 434–442 and OsrsClient.js 1008–1025 and
  1132–1142. The normal login sends a root before this work and Welcome
  opens 378 before setting text (player_login_process.py 350–371,
  welcome_screen.py 55–62, browser_server.py 809–828). No live rootless
  precondition was established.
- Start GroundMarkerSharingManager.promptForImport with getClient
  returning the same OsrsClient. Hold the clipboard read stub, perform
  both resets, reject the stub and await completion. Message type 0
  lengths were zero in the old history and one in its replacement
  (read failure). See game/plugins/groundmarkers/GroundMarkerSharingManager.js
  19–39. Export has a similar direct callback. No real clipboard was read,
  no import confirmed and no live desktop or visible message inferred.

### Server and alternate callers

Paths below are repository-relative unless a client prefix is specified.

- Compare net/browser_server.py 970, 1065 and 1374, content/interfaces/logout_tab.py
  15 and engine/process/player_logout_process.py 24–89. Requested logout
  can be vetoed by area or the ten-second combat check. Reader EOF or
  cancellation can independently queue logout. Normal LOGOUT can yield
  logout_response if the relay wins. Reason, disconnect and a successful
  save are different observations. The binary PREVIEW branch in
  net/browser_gateway.py 107–152 has its own acknowledgement. Compare
  engine/process/player_login_process.py 281–307 for a ready offline
  predecessor and the _logout_saved guard. See web/__main__.py 24–43
  and game_server.py 550–580 for shutdown and GC restoration.
- web/index.html 12 loads /game/OsrsClientApp.js directly. web/app.js
  imports the same module as an alternate route (net/browser_server.py
  249 and 279).
  net/browser_server.py 1396–1486 shields shared CacheScenes work from
  individual cancellation. CacheScenes.close cancels and gathers remaining
  tasks and shuts down the executor at 1488–1492 on server exit.
  Inspect handle_http and process_request at
  1571–1595 and 1636–1645 for scene_dir and cache priority.
  web/export_scene.mjs 51–55 uses the direct loader. Compare
  tools/profile_immersive_roofs.py 24–33, tools/profile_terrain_draw.py
  483–488, tools/scene_hooks.py 106 and tests/test_web_shared_scene.mjs
  around 489. Search initCache, initWorker, loadScene, queueLoad,
  setVars, setNpcInstances, addCacheChunk, pagehide, terminate and
  webglcontextlost across web, net, tools and tests before inferring
  dead code. Include handlers discovered by EventBus and source probes.
- [TSPS client](https://github.com/RSPSApp/tsps/tree/c22adec5b1a17f5e0ac3516d520414fef0c1928a/client)
  was checked at `c22adec5b1a17f5e0ac3516d520414fef0c1928a`.
  Browser techniques only. game/OsrsClient.ts 7656–7735 binds cache and
  coordinator before worker init. Compare game/worker/RenderDataWorkerPool.ts
  88–112 and WorkerStarter.ts startup retry. At 6623–6637 a transition
  can perform partial and full reset. Compare 9861–10104 with
  render/render/session.ts 194–275 for cancellation versus resource
  destruction. game/OsrsClientApp.tsx 129–137 and 243–259 distinguish
  context loss reporting from unmount cleanup. The reload banner does
  not restore GL. The chunk unsubscribe on rebind is no proof that every
  subscription is removed at exit. GameRenderers can prefer WebGPU.
  WorldSwitcher.ts 231–279 calls switchToServer. OsrsClient.ts 4772–4785
  and 7175–7331 distinguish logout and server selection from changing
  an ID. The connection close handler has its own identity and retry
  rules. These require a supported destination and transport.

### Coverage review

These are dispositions of the earlier findings, including counterexamples.
Historical captures and Java method replays retain their recorded builds.
The review did not rerun every historical image, network or Java fixture.

| Inventory | Independent check and disposition | Evidence still needed for an implementation decision |
|---|---|---|
| T1 | Fresh page as above. Initial BODY focus plus Enter left title visible. Focus play then new-user separately and press Enter. Both opened the correct form with username focus and current-password then new-password autocomplete. Escape left both forms open. Back restored play then new-user focus. No socket. Confirms the [input controls](#browser-title-and-cancellation-replay). | S1 needs single activation with native focused buttons, no interference with submit, IME or connecting Escape, plus visible focus and real retry. |
| A1, A2, A8 | E1 dispatch corrected. Client cycles, renderer scheduling and browser progress are distinct. Rechecked phased and direct startup, constructor, inner catch and outer termination against [failure replay](#startup-fault-replay). Guarded double termination does not cover all throws. | S2 needs real progress visibility and separate failure and suspension checks. Worker recovery stays with scene 3E. |
| A3–A7, A9, A10 | E2–3 and [archive gates](#archive-flags-and-title-gates) distinguish bytes, validation, warm-up and first use. Reread 2/19 via VarcIntType. Confirmed 1,595 definitions, 654 persistent, 60 persistent arrays. Repeated the [876 graph](#packed-login-scripts-and-preferences), 180 scripts with 146/259/21/3 distinct read IDs. Preserve both observed calls. The CPU palette match covers only its sampled settings. | S3 needs cold and restored policy, storage denial, version changes, first glyph, heading, camera, map, brightness and preference consumption. No assumption that an empty view permits spawn work. |
| T2–T6 | E4 and [mode replay](#mode-and-response-replay) still separate supported local creation, stored name and cancellation from external routes. The title key test cannot cover hidden names, mute, long text or all response indices. | S4–S5 need configuration, visible geometry, privacy, audio and supported local responses. Index 5 remains untraced internally. External identity, clipboard and beta paths lack live acceptance. |
| W1, W3, W2, L2 | Repeated [packed scan](#packed-list-consumers) with parseScriptFromBytes on 10,330 scripts. 6500 occurred in 747, 841, 6916, 6511 in none. All twelve 3318 reader IDs matched the previous scan. [World 301](browser-social.md#browser-boundary) is observable outside blocked 69. Check 821:1 separately. E5/E9 and [wire controls](#isolated-wire-and-lifecycle-replay) distinguish list, hop, refusal and reconnect. | S6 checks configuration and social 2A integration. S7 requires actual transport support for a positive case. A healthy fresh login does not establish resume. |
| L1, L4 | E6 and the [fragmented header](#injected-login-and-fragmented-bridge-headers) distinguish a fixed local read from validating the announced size. [Admission](#setup-cancellation-and-admission) can outlive Escape. Rechecked save, relogin and shutdown owners above. | S5 needs both readers, each cancellation boundary, persistence failure and retry under the supported contract. |
| L3, B1–B5 | E6–8 retain the ordinary rebuild control. Repeated archive 5 split, including 12850 and 13106. Corrected the group count and empty-file distinction. [Fault](#square-fault-and-first-frame-replay) and [draw](#draw-input-and-replacement-controls) observations separate required inputs, borders, poses and picks. Pile callbacks alone do not prove overlap pixels. | S8 needs scene owner decisions, actor and click criteria, stale replacement, template and plane coverage. Keep Construction root_scene separate from native 61 and ordinary login. |
| U1, U2 | E8–9, [mounting](#welcome-mounting-and-release) and [text](#membership-panel-geometry) separate server eligibility, restoration, hidden draws, child clip loss and paragraph overflow. Focus alone did not establish minimap readiness. | S9 needs matched native composition, both chat mounts, modal and root, input, damage and first click. Preserve the accepted shared server decision. |
| R1–R5 | [Same-worker replay](#same-worker-replay) confirms lost binding. [Faults](#delayed-writes-and-failure-controls) distinguish retained references, repeated work, late writes and actual retry failure. R2 redundancy remains unproved. R4 launch preparation is independent. | Scene 3A–3E and 4D–4E own their respective controls. S10 requires equivalent invalidation, settled work, context policy, multiple workers, both clients and hardware evidence before any lifetime or cost claim. |

### I5 verification selection

Using the Linux setup above and Bash, the following focused selection
passed with no skips (139 Node and 87 Python, including the unchanged
fresh, Play, Escape and mobile sequence). This was a documentation
review. Full implementation suites, physical graphics checks and live
service acceptance are separate.

```sh
taskset -c 0-3 python -m tools.verify \
  tests.test_game_login tests.test_protocol_session tests.test_cycle_login \
  tests.test_protocol_rebuild tests.test_web_cache_startup tests.test_web_asset_workers \
  tests.test_welcome_screen tests.test_web_cs2_welcome tests.test_construction \
  tests.test_logout_failures \
  tests/test_web_{sparse_dat2,scene_streaming,scene_frame_hold,renderer_capabilities,shared_scene,completed_square,instance_terrain,frame_pacing,widget_root,widget_presentation,game_message,world_map_icons}.mjs \
  tests/{widget-lifecycle,minimap-floors,map-geometry-upload}.test.mjs \
  tests.test_web_welcome_login
```

## Declaration index

### Engine

| Readable lead | Injected member | Named line | Direct line | Last BCI |
|---|---|---:|---:|---:|
| `GameEngine.initialize` | `uu.initialize()V` | 1100 | 1175 | 15 |
| `Client.dispatchVoid13790` † | `client.acz()V` | 1515 | 592 | 764 |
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
