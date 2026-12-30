# WebGL reference controls

**Stage 0A · 30 December 2026 · revision 243 · cache 2796**

These are reproducible source, configuration and packed-data controls for the
[scene plan](../plans/webgl-scene.md#stage-0). No browser, GPU or server
performance sample was taken. The [earlier measurements](webgl-measurements.md)
retain their original populations and limitations. **Instance Stage 3 remains
accepted and closed** at the owner's direction. Its implementation control
is separate from the current checkout. No additional sign-off or playtested
SHA is required.

## Fixed inputs

| Input | Identity at inspection |
|---|---|
| [Python_RS rev243_pure_python](https://github.com/MouldyToast/Python_RS/tree/6b8bca7e28efd729df045d7c4552d8cee1153404) | `6b8bca7e28efd729df045d7c4552d8cee1153404` before this documentation change. Tree `21c089d7faf1460ee479b0bc05337aa1110dde78`, `web/` tree `75f9cc150197320cc7c51dc8eed04fa4c38ae27e` |
| [TSPS main](https://github.com/RSPSApp/tsps/tree/bfae92146d73a2ba92b31cd4fc500665437cb2aa/client) | `bfae92146d73a2ba92b31cd4fc500665437cb2aa`, `client/` tree `6b03a297ccc87436ddddbb9e2a92cb12edda9356` |
| Owner `r243.zip` | SHA-256 `b26c14efbceeac0edca68ef03e3b9558e842578f29e9207c9784859d279e6e4d` |
| `input/injected-client-1.13.10.jar` | SHA-256 `61a4e006b3f830073fd4a5830faa7f430cc1d8bba4ea4b40e9822cb105c22a94` |
| `runelite-gpu-1.13.10.zip` | SHA-256 `e70ac1fbfd7225a0bf7acb09d564530c156ec9aad62e2be5ee9216003b147a80`, [release source](https://github.com/runelite/runelite/tree/06b65dc29131b8e3eb831b4443fb9ab1bb90ee8f) |
| `b243-2026-12-09-12-15-05-openrs2#2796.zip` | SHA-256 `3d8b8dac51720cb1d1fa6252e9aa8106acbf42823e932e22f2959d33a9187680` |
| `main_file_cache.dat2` | 253,878,840 bytes, SHA-256 `0518d2aa867f5b30e229737b3a19f185d9d07e5ca13bbf0b2d50108c1ae08582` |

Use `sha256sum` on the supplied files. Extract separately outside Git. In the
client root `python tools/verify_bundle.py` passed (4,469 digests, 28 JARs).
In the GPU root `sha256sum -c SHA256SUMS` passed all 69 entries. The supplied
`regions/regions.txt` processed by `parseMapAreas` in the
[importer](../../web/scripts/runelite/import-map-areas.mjs) matched
[mapAreas.json](../../web/render/mapAreas.json) structurally (99 areas,
112 rectangles). Its independent importer pin remains
`d19e76bc74cc296e33730395661c8d5125a6a971`. No upstream upgrade or regeneration.

### Reconcile branch history

In each clone use the appropriate branch and fixed SHA above. Check
`git fetch origin "$branch"`, `git rev-parse HEAD FETCH_HEAD HEAD^{tree}`,
`git ls-remote origin "refs/heads/$branch"` and `git status --short`.
Keep the fixed SHA for comparison if the live tip moves. For each base below
both ancestry and endpoint deltas matter. A revert can leave no tree change.

```sh
git merge-base --is-ancestor "$base" "$fixed"
git rev-list --count "$base..$fixed"
git log --reverse --oneline "$base..$fixed"
git diff --name-status -M "$base" "$fixed"
git diff --name-only -M "$base" "$fixed" -- "$area" | wc -l
git diff -M "$base" "$fixed" -- "$area"
```

All listed bases are ancestors. Counts give commits to the fixed tip and
changed paths under `web` or `client` including tests and documentation in
that directory. The last column describes changes from the preceding
row to that row within each repository. Full intervals include unrelated changes.

| Python_RS base | Commits / web paths to tip | Change affecting interpretation |
|---|---:|---|
| `96c1f87e6e741b81c99a4242ece7b4fb9e5ab221` | 82 / 126 | Original pre-instance and historical WebGL 13. Source 11, terrain 54. |
| `0aad93e21efc0035114b23048f81a3512a59b213` | 59 / 107 | Accepted 2E. Private Vorkath, KBD, Fight Caves, Zulrah and ToA on ordinary terrain. Check relocation and player rebuilds, including KBD corrections and restored damage tracking. Portraits, unrelated-map filtering, forced banks, gaps, VIS_BELOW, pacing and depth also changed. Acceptance record `a9c562c0` is separate. |
| `ce788c9bc37750b530324391a093087939929ae5` | 50 / 106 | Pre-house. Visible variants, weighted contours, conditional underlying floors, minimap experiments and reversals, icon warming and View B walls. `f3f7f619` restores this web tree. |
| `52d0d37505c7375ee4c28b74e5419c98b70beec6` | 47 / 99 | [Instance Stage 3](houses-and-instances.md#inputs-and-references). Single house root, edit and swap lifetime. Preserve private, diagnostic and deck distinctions. |
| `6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211` | 34 / 71 | Investigation pin. Zoomed minimap layers, dots, hints, clicks, sailing, coasting, boarding, follow, split camera matrices and keyboard restoration. |
| `4aef0648cddac7ee41ec20434e12e4ec4c0994e8` | 31 / 66 | Archived plans. Helm order, steering heading and arrows. |
| `0f44b73206ebe6e8aa8260dc4afe3f7861823244` | 20 / 52 | GPU handover. Hull and rider placement, signed scenery bias, C2 viewport and zoom. |
| `17286dda2e527757dcb79666322f512be83c1678` | 16 / 28 | Review base. Fitted floors, C3 pitch, shared scenery order and boat overlap. |
| `5378d0b385d460a9a6eabe4acd28b270f3ca525d` | 11 / 18 | Scenery acceptance, linked minimap, float steering and assembly, active projection and priorities. Historical crowd comparator. |
| `4ce64228eaaa077c42f2f2c819a38d5f1ea03788` | 10 / 2 | Sorted local and observed players everywhere. Removed batch, label and pose texture paths. Updated profiler and registrations. |
| `e97b342e9728aa77dd2a93e5d019381580108a7c` | 9 / 1 | Cross-square landmark ordering and two tests. |
| `6b8bca7e` | 0 / 0 | Documentation consolidation including `0006e4c0`. Only `web/README.md` changed in `web/`. `git diff --exit-code e97b342e 6b8bca7e -- ':!*.md'` passed. |

The original [investigation](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md)
also predates the house work in its measurements. Follow stages 8–13 at
`0c859aa7`, `c73d1436`, `73f2773e`, `97a067d6`, `85ca57c7` and `96c1f87e`
including the Stage 9B experiment `9e28a397` reverted by `80e86dd6`. Reuse the route and trace identities.
Do not combine populations across instrumentation, record or viewport changes.

| TSPS main base | Commits / client paths to tip | Browser comparison |
|---|---:|---|
| `7188f32436c94ee2ea534e70b695fd0f3bc1c78a` | 3,185 / 234 | Format 35. Same client as `425ea088` and `704ad10b`. Relative to `0ca9057d` the client difference is a bestiary test. |
| `e316e45d24423487d07d0d6ae952303e2d88ebc5` | 2,454 / 193 | Format 36, unrelated maps and visibility below. |
| `c79feb9c43ba5798c8d83878ffd965eb219f4ab9` | 2,158 / 182 | Format 38. Visible contours and ground coverings affect comparison. |
| `974b0710b06d2f1afd76b15a9f2025fc6f7ddf55` | 2,073 / 180 | House recheck. Palette and `render/render/instance.ts` retained through current main. Server construction exit and dummy work does not establish client parity. |
| `a8bc382223092ff86594b4915491de254daaeb75` | 942 / 124 | Investigation. Format 39, minimap zoom, hull and nested interaction, seated poses and cutoff. |
| `fb0ff0e5fcc1aa3b6a0f2c6892927eebd7a90fd9` | 900 / 121 | GPU handover, texture release. |
| `a4700d47ac1898eebe9e85305ffcafea58601a3e` | 880 / 118 | Includes skeletal refresh. |
| `2b38d394fb1153e7136b1dbf1ed165578e591e13` | 771 / 117 | Crowd benchmark. Spell targeting checks the ground item's tile in `check.ts` and `menu.ts`. |
| `36630db3e652a740f19b5ae34bc75e47b5d93b24` | 742 / 117 | Crowd handover, identical client. |
| `f5332eeacfcd48290db03c80527a28994f505de9` | 722 / 117 | Roadmap review, identical client. |
| `2330a4a789d26d3327d142a141d1a5fc4830eb65` | 668 / 117 | Documentation audit, identical client. |
| `2d1f03994014d58de86859c83b9e9fa00a8862d8` | 19 / 0 | Updated overlap, actors, ground items and interaction described below. |
| `60d6690fc9f15a2151437c67697309488bae95cf` | 16 / 0 | Initial fetch. Weapon requirements, test and merge. Same client as `2d1f0399`. |
| `93cdb8d25bb1b3df533d8aab95c07eef04837776` | 4 / 0 | Intervening refresh. Ferry holds and interruption, manhole message and Vardorvis level affect server scenarios. No client delta. |
| `bfae9214` | 0 / 0 | Refreshed main. Pest Control refusal and throne room fall messages, server tests and notes. Same client. |

Of the 117 [changed client paths since review](https://github.com/RSPSApp/tsps/compare/f5332eeacfcd48290db03c80527a28994f505de9...bfae92146d73a2ba92b31cd4fc500665437cb2aa),
34 are under `client/tests`. Follow `tick.ts` → `updateWorldEntityOverlap`,
`WorldEntityOverlap.ts` and `worldEntityMotion.ts` → `setFlattened` in
`WorldEntityAnimator.ts`. Compare tint in `frame/render2.ts`, hidden crew,
permissions, markers and menus with the same child at all overlap states.
`PlayerRenderer.ts`, `ActorFlatten.ts`, `ActorHeight.ts`, `SceneRaycaster.ts`
and attached graphics change which actors are raised, suppressed or picked.
Include NPCs, overhead stacking, slope and ground pile geometry, item targeting,
widget hotkeys, menu tags, redraw, minimap window and shift clicks. WebGPU
multisampling, packing and overlays have no direct WebGL2 equivalence.
The worker pool and square storage comparison still uses format 39. No
TSPS change supersedes the injected client or enabled GPU path.

## Native configuration

Follow the [archive lookup order](../../AGENTS.md#client-and-rendering-references)
and [A–G source anchors](../reference/webgl-scene.md#source-traces). Use the
raw descriptor in `named/mapping/methods.tsv`, direct callers, `audit/null-only.tsv`
and injected class instructions. For example, from the client root with a JDK
use `javap -classpath input/injected-client-1.13.10.jar -p -s -c client uu fq eu sd vr vp`.
The following bytecode offsets are method-relative.

- `Client.init` (`client.init()V`) pushes 243 at 729 and invokes
  `GameEngine.startThread` (`uu.ahb(IIIIB)V`) at 735 with 765, 503, 243,
  1 and 114. `SpriteFileLoader.revision` (`acb.at`) stores the third argument
  multiplied by 644387507. `Client.getRevision` (`client.getRevision()I`)
  reads it with 1906994299. Their product modulo 2³² is 1.
- In the supplied `GpuPlugin.java`, `startUp` installs callbacks and
  `setupGpuFlags` calls `Client.setGpuFlags` (`client.setGpuFlags(I)V`)
  writing `Client.gpuFlags` (`client.wd`). The default word for four or more
  JVM processors is `0x199`. Sum GPU 1, remove vertex snapping 8, ZBUF 16 and
  `(min(processors - 1, numThreads) & 15) << 7`. Default request 3.
  Distinguish the extra render storage slot for temporary uploads from
  dynamic thread ID + 1. HILLSKEW, NORMALS, UNLIT_FACE_COLORS and optional zone callback
  `0x20` are absent.
- `Model.applyTransform` (`fq.dc(Lrl21;I[IIII)V`) selects `Model.applyTransformFloat` (`fq.on`)
  versus `Model.applyTransformInt` (`fq.ud`) processing on bit 8. `Scene.drawInternal`
  (`eu.kg(ILvg;Lvg;IIIIIIJIIZ)V`) selects `Scene.drawGpuScene`
  (`eu.hu(Lfx;Lfx;)V`) at 468 on bit 16. `Scene.isZoneInFrustum`
  (`eu.nt(Lrl17;II)Z`) checks bit 32. The optional plugin test cannot be
  assumed from the presence of its callback.
- `GpuPluginConfig` defaults are distance 50, hide unrelated maps on,
  expanded loading 3 zones, smooth banding on, MSAA 2, hybrid UI, fog 0,
  anisotropy 1, colour filter none, bright textures off, unlock on, sync off,
  target 60 with zero swap interval. Check actual profile, GL version,
  framebuffer, swap interval, flags and callback ownership in a live pair.
  Startup failure disables the plugin and invokes shutdown. Shutdown clears
  callbacks, flags, expanded loading and unlocked pacing and frees GL resources.
- Compare reversed 32F depth, GREATER, clear 0, GL 4.5 zero-to-one clip
  control where available and clip Z 100 before unsigned bias / 128.
  Keep the 50-unit sorting gate, clipping and picking separate. WebGL uses
  0.25–160 tiles, depth24, LEQUAL normally, signed scenery displacement and
  strict LESS for mode 2 players. Preserve the [accepted scenery views](../plans/webgl-scene.md#graphics-and-gameplay).
  These defaults cannot certify device state or identical visibility.

## Packed cache audit

From the Python_RS root point `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE`
at the directory containing `main_file_cache.dat2`. Running
`python -m web.cache_transport --cache "$OSRS_CACHE_2796" --cache-id 2796`
and comparing stdout with [game-cache.json](../../web/game-cache.json)
gave byte equality. Those five SHA-256 values cover **only** the raw
255/2, 5, 7, 8 and 9 reference tables. The following untimed control
uses the repository's reference parser and independently assembles data
sectors, including extended group IDs and a short last sector. Use Python
3.12+ with assertions enabled.

```python
import os
import zlib
from hashlib import sha256
from pathlib import Path
from api.cache.cache_store import ArchiveIndex, CacheStore, container_size, decompress

root = Path(os.environ["OSRS_CACHE_2796"])
store = CacheStore(root)
store.group_cache_budget = 0
dat = store.dat_path.read_bytes()
files, refs = sha256(), sha256()
for path in sorted(root.glob("main_file_cache.*")):
    files.update(path.name.encode() + b"\0" + sha256(path.read_bytes()).digest())
count, different = 0, []
for a in range(25):
    ref = store.read_group(255, a)
    if not ref:
        assert a in (16, 23)
        continue
    assert decompress(ref)[0] == 7
    refs.update(bytes([a]) + sha256(ref).digest())
    index = (root / f"main_file_cache.idx{a}").read_bytes()
    for g, crc in ArchiveIndex.parse(store, a, include_crcs=True).group_crcs.items():
        entry = index[6*g:6*g+6]
        size, sector = int.from_bytes(entry[:3]), int.from_bytes(entry[3:])
        buf, part = bytearray(), 0
        while len(buf) < size:
            data = dat[520*sector:520*(sector+1)]
            k = 4 if g > 65535 else 2
            assert (int.from_bytes(data[:k]), int.from_bytes(data[k:k+2]), data[k+5]) == (g, part, a)
            buf.extend(data[k+6:])
            sector = int.from_bytes(data[k+2:k+5])
            part += 1
        assert size == container_size(buf) + 2
        assert zlib.crc32(buf[:size-2]) == crc
        if store.read_group(a, g) != buf[:size]:
            different.append((a, g))
        count += 1
print(files.hexdigest(), refs.hexdigest(), count, different)
```

- File aggregate `273b60bb71f5e357980ad4d79c3170bced1f8692547c678dafc51dc32756e328`.
  Reference aggregate `ff810b181baf4198a683e4a4c327ba4451c661926c34d63089554d81e47126d3`.
  23 protocol-7 tables, 121,759 indexed groups. The CRC covers the stored
  container excluding the two version bytes. This does not validate every
  file's decompression or semantics.
- Reader difference `[(24, 19)]`. Final sector 488228 has 280 bytes
  (8 header + 272 remaining). CRC `ffa04e2a` agrees. The
  [Python reader](../../api/cache/cache_store.py) requires 520 bytes and
  returns no group. No scene dependency on 24/19 was identified. Keep this
  separate from missing HTTP groups and timing results.

### Fixture identities

Use `read_group_files(store, a, ArchiveIndex.parse(store, a), g)[f]` from
`api.cache.cache_store` for `a/g:f` below. For placements use
`decode_map(loader.read_map_buffer(x, y))` with `GameMapLoader(store)`
in [map_loader.py](../../engine/map/map_loader.py). Load the surrounding
3×3 squares for collision. Resolve selectors and transient changes again
at the point of observation. These are static checks.

| Control | Independently inspected input and limit |
|---|---|
| Ordinary edits | `5/12850` square (50,50), terrain and scenery 60,239 and 11,135 decoded bytes, 4,721 locs. No anchor at local (22,18) on any plane. Flags 8/0/1/1, static collision 0, water false at (3222,3218,0). Live paving, logs, blockers, zone base and replay order remain unobserved. |
| Static and animated | `2/6:2732` model opcode 7 → `7/24736:0`, contour opcode 21, no sequence. `2/6:5249` → `7/2260:0` and `2/12:475`, five frames × six cycles, loop back five. Both models end FF FE. Big-endian counts at length − 23 give 127 vertices / 100 faces and 112 / 121. Fire's priority stream at offset 233 contains 70 zeros and 51 ones. |
| Isolated codecs | `build_loc_add_change` and `loc_del` in [zone_codecs.py](../../net/zone_codecs.py) at shape 10, rotation 0 for 2732 and 1 for 5249 reproduce [both add and delete bodies](../plans/webgl-scene.md#ordinary-edit-controls). Coordinate byte 62 hex, negated 9E on delete. No live mutation, attachment replay or observer capture. |
| Selection and seams | Square (45,55) local (5,36,0) has 1911 shape 9 rotation 1. In (50,50) plane 0, 355 and 359 at (9,43) and (45,45) have shape 10 rotations 0 and 2, models 2142 and 2138. Texture records `9/0:22` and `9/0:16` select sprites 468 and 462. Pandemonium type 22 anchors include 58046 (3173,2370,1), 58134 (3175,2367,0), 58044 (3184,2368,1) and 7389 (3187,2367,1). Retain neighbouring planes and footprints. |
| Rider and child | `2/12:13341` opcode 16 value 8 and 12 frames × five. `2/12:13424` skeletal ID `0x02a00000` → `22/672:0` (1,866 bytes) → `1/2502:0` (160 bytes), duration 240. `2/72:1` contains signed offsets −64, −64. `2/6:59555` → `7/58197:0` (200/388). `2/10:26384` hides slot 6, male/female models 49450/49454. Verify actual equipped parts and live pose separately. |
| UI and minimap | `17/3:0` opcode 5 includes 57378/57379. `3/378:72` contains Play. `12/42:0` is 413 bytes. Presence does not prove dispatch, widget state, draw or input readiness. |

### Static regression cross-checks

Coordinates follow the [graphics matrix](../plans/webgl-scene.md#graphics-and-gameplay).
For each world tile use square (X >> 6, Y >> 6) and local (X & 63, Y & 63).
Keep the raw plane before bridge handling. For opcode 97 read big-endian
varbit and varp, then count + 1 signed 24-bit choices. Compare selected
models with archive 7 directly. The following model counts use
[ModelData.decode](../../web/rs/model/ModelData.js) on signed bytes of
file 0, before merging or animation. They are decoder controls, pending
independent live geometry and pixel comparisons.

| Case | Packed input or distinct test setup |
|---|---|
| Placement | The plane-0 anchor at (3208,3219) is 925 shape 22 rotation 2. [Welcome integration](../../tests/test_web_welcome_login.py) places Flower 1187 shape 10 rotation 2, removes it and separately places rope 23131. The rotated template has another placement. At (3231,3261) both 814 and 799 are on raw plane 1, shapes 0/22 rotation 3. |
| Door and tree | Cache 2796 includes 1535 at (3225,3240,0) shape 0 rotation 2 and 1276 at (3217,3241,0) shape 10 rotation 1. Definitions 1536 and 1342 exist. Verify the actual movement and replacement destinations before comparing with 2777. |
| Ordinary | 12696 and 12691 share raw plane 1, shapes 9/22 rotations 1/2. No anchor at (3267,3229). 5555/5556 shapes 4/5 rotations 0/1, 24970/24009/684 shape 10 rotations 0/1/1, 5604–5606 shape 10 rotations 2/0/1. 10321 and 14108 coexist, 44603 at (3221,3279) is shape 9 rotation 3, 24279 shape 10 rotation 0. |
| Materials | All 20 faces of 2142 use texture 22, all 50 of 2138 use 16. 604/837 are rotation 3. Model 1199 has eight raw alpha 144 faces, 1160 has four raw alpha 208 and nine +2 bias faces. Rotated 36339/36341 both use rotation 3. Models 37638/37626 have 58/14 faces at alpha 75. Gem 28870 shape 9 rotation 1 selects 31584 with 99 zero and ten +2 biases and priority counts 10 at 3, 99 at 4. |
| Animated | 1778 on plane 1 rotation 3 uses sequence 1731. Model 5572 has 58 of 386 faces at texture 11. At (3211,2953,0) the anchor is 6424 shape 11 rotation 3. Varbit 392 value 0 selects 1396. Bloodwood anchors 33393/33396 use varbits 15413/15424. Draynor 11355 uses varbit 1766, value 1 selects 11354, sequence 3174. |
| [Pyramid](../../tests/test_web_pyramid_doors.py) | Four different shape-10 parents 26622–26625, rotations 2/3/0/1, varbits 2371–2374. Only the south anchor (3288,2789) is 26624. Its choices are 20987/20979/21251 with absent fallback. Record live values and forced overrides separately. |

## Browser configuration and storage lineage

The historical Windows target and pairing rules are in
[matched measurements](../plans/webgl-scene.md#matched-windows-measurements).
A fresh pair needs observed state. These are code paths and isolated resolver
results on Node 24.24.0. No live Windows version, driver, AA, plugin profile,
storage contents, GIL state or running pool was inferred.

### Selected versus effective settings

- [GameRenderers](../../web/game/GameRenderers.js) selects WebGL2. The browser
  GPU plugin starts disabled. Preserve the separate hide-unrelated-maps
  setting (default true). Check the URL (`smoothTerrain=1`), texture size
  128, plane mode (all through 3 for ordinary full geometry), roof geometry,
  brightness, materials, browser and canvas dimensions, scale and DPR.
  High requests resolution 1, cap 240, MSAA 4. Verify the common supported
  RGBA8/depth24 count, including no MSAA. Record the optional
  `WEBGL_multi_draw` backend (Safari exception) and `minimizeDrawCalls`
  inverse. Check a lower FPS target, unlimited sentinel 999 and background
  cap 30 independently.
- [PerformancePolicy](../../web/game/performance/PerformancePolicy.js)
  reads `Number.isFiniterawCores`. This property is undefined on standard
  Number. With a reported 12 cores the direct check gave `coresKnown`
  undefined, fallback 4 and signature `?`. High computes
  `max(2, min(4, cores - 1))` → **3**, whereas passing known 12 directly
  gives 4. Injected policy facts in tests bypass detection. Compare TSPS's
  finite check. Record Auto tier, stored signature and probe state separately.
  No correction was made. Medium yields 2 on these facts, Low and handheld
  1. [Pool creation](../../web/game/worker/RenderDataWorkerPool.js) forces 1
  on Safari/iOS or without SharedArrayBuffer and cross-origin isolation.
  Record actual `pool.size` and live workers through failures. Keep the
  two asset workers and server static world pool separate. The latter
  defaults to a cap of four on the free-threaded Windows target, sequential
  with GIL enabled. See [server controls](server-startup.md).
- From the repo root use the following isolated check. High with raw
  distance/LOD 25/23 produced **25/23, 25/23, 90/88, 90/90** in order.
  A finite scenery detail setting takes precedence for LOD. Otherwise a
  positive override uses the requested value minus two bounded by the
  effective distance. The override distance clamps to 25–90. Without an
  override the preset can cap below 25 (Medium 20/20). No ordinary registered
  `scenerySettings` provider was identified for the conditional far path.
  Verify the caller before classifying a far-only population.

```js
// node --input-type=module from the repository root, Node 24
import {ConfigManager} from "./web/runelite/client/config/ConfigManager.js";
import {PerformanceConfig} from "./web/game/performance/PerformanceConfig.js";
import {getPerformanceFacts, initPerformancePolicy} from "./web/game/performance/PerformancePolicy.js";
import {resolveEffectiveRenderDistanceTiles as distance} from "./web/render/render/draw2.js";
import {resolveEffectiveLodThresholdTiles as lod} from "./web/render/render/misc.js";
Object.defineProperty(navigator, "hardwareConcurrency", {value: 12});
console.log(getPerformanceFacts());
for (const selected of [0, 25, 90, 160]) {
    const config = new ConfigManager();
    config.setConfigValue(PerformanceConfig, "mode", "high");
    config.setConfigValue(PerformanceConfig, "drawDistance", selected);
    const host = {osrsClient: {renderDistance: 25, lodDistance: 23}};
    const policy = initPerformancePolicy(config);
    const d = distance(host);
    console.log(selected, policy.workerCount, d, lod(host, d));
}
```

### Distinguish five kinds of reuse

1. **Raw bytes.** [Caches.js](../../web/game/Caches.js) checks manifest
   schema 5, revision and cache. Record origin, profile, index set, range
   0–0 response, total, exact ETag and presence bits. The
   [transport](../../web/cache_transport.py) quotes hex inode, size, mtime_ns
   and ctime_ns. A fresh extraction can change `r243-2796-<total>-<ETag>`
   even for identical bytes. [CacheFiles](../../web/rs/cache/CacheFiles.js)
   uses `osrs-typescript::cache::`, fallback IndexedDB
   `osrs-typescript::cache-fallback` v1 `entries` then memory.
   Separate full dat2 hit, sparse restored ranges, eager reads, live range
   fills, delayed persistence (1,500 ms) and group HTTP fallback.
2. **Decoded source.** [MapSquareCache](../../web/game/worker/MapSquareCache.js)
   uses IndexedDB `python-rs-terrain` v1, stores `meshes` and `sizes`.
   `square:243:2796:v14:x,y` identifies ordinary unembedded source.
   Variants are selected later. The compact resident representation
   retains planes, heights, flags and borders. A later edit can require
   the full source.
3. **Terrain.** `terrain:243:2796:v67:` keys include source squares,
   plane mode, variants, smoothing, texture size, sorted layers and scrolls,
   minimisation, HD and roof mode. Without source the serialized inputs
   including scene, heights and minimap variables are hashed. Preserve
   this path and separate exports and minimap-only work.
4. **Completed square.** `completed:243:2796:v1:` plus JSON of square,
   five reference hashes, terrain format, max level, texture size, sorted
   texture map, smoothing, minimisation, HD and roof flag. No dat2 ETag or
   source format in this key. Check shape, selector and icon reads,
   weighted contours, aliases, animation completeness and NPC refresh.
   `completedExclusion` rejects partial, special, pending, live and nearby
   override inputs including moves, six-tile padding and replaced regions.
   `fragmentCacheKey` permits selected edited reads as seeds only. Door and
   unqualified pending cases bypass this. Reading a seed can clone the
   whole record. Eligible writes are awaited. Inspect commit, aborted
   transaction, blocked open, quota failure and version change. Old
   namespaces purge on write. Old v1 completed records with different
   terrain keys can still compete within the prefix (256 High, 64 handheld).
5. **In memory.** [SceneChunkCache](../../web/render/loader/SceneChunkCache.js)
   validates typed Float64 signatures (5 + 25 words per model), spans,
   aliases, bias, commands and indices. The outer check can accept a string
   that restoration rejects. Current writers produce typed signatures.
   Establish actual provenance before inferring legacy incompatibility.
   High limits are four squares / 128 MiB per worker, handheld one / 24 MiB.
   [MapManager](../../web/game/MapManager.js) has separate 16-square /
   128 MiB pruning controls. Record pinned or active exceptions, model and
   pose caches, retained transfers and GPU releases independently.

Reproduce format history with `git log -p -- web/game/worker/MapSquareCache.js`.
Numbers are source / terrain. Browser DB version, cache ID, completed prefix
and the TSPS record version are separate.

| Producers | Formats and reason to split histories |
|---|---|
| WebGL 10 → 11–13 | 11/53 → 11/54. Fragment layout changed within 54. Preserve actual writer, clone type and first restore across resets. |
| Original → 2E | 11/55, 56, 57 at `5294b974`, `011a5fb9`, `e4aabe55`. Forced ground, gaps, visibility. |
| Pre-house and house | Contour changes within 57, 11/58 `37396953`, 11/59 `ce788c9b` and `52d0d375`. |
| Minimap | 12/60 `9549e5cc`, 61 `b8f248ac`, 62 `87cedd02` for scenery, terrain and walls. |
| Bias through linked scenery | 13/63 `cef435cf`, 64 `965269a1`, 14/65 `5ea69edd`, 66 `0593f71b`, 67 `332c6f5b` through both crowd builds and the inspected tip. |

Keep an untouched historical profile. Label copies by origin, writer SHA,
formats, observed keys, raw backing and actual hit path. Separate empty,
repopulating, resident, restored whole, seed-only, edited, legacy,
post-eviction and unavailable storage. A completed hit, installed restore,
restored fragments and matching fragments are four distinct observations.

## Responsibilities and affected retests

The [source traces](../reference/webgl-scene.md#source-traces) supply the
file and method map for these findings. Retest assignments refer to the
[regression matrix](../plans/webgl-scene.md#regression-matrix). They identify
the evidence affected by each path, without claiming a live failure.

### A · Placement and admission

The firemaking task validates the tile and logs, consumes the ground item
on success and calls `place_fire` → `place_loc`. Follow local area, live
shape 10/11 occupancy, BLOCK_WALK, paving and capped campfire conversion.
Zone add/delete, full replay and expiry depend on observer eligibility.
Identity-matched expiry at 200 ticks leaves ashes for another 200. Test a
replacement before expiry. Native pending spawn identity is plane, tile and
layer. Shape 9 maps to 2 there and 0 on the server. Browser suppression
retains displaced cache IDs, with shape, rotation, late discovery and
explicit removals influencing reconciliation. Retain 1911 for 1A.

**0B** — Follow `ServerBinaryDecoder` → `OsrsClient` → `onLocAddChange` /
`onLocDel` → `placementChanged`. Separate the placement revision from the
per-key reload version. Mixed groups widen to full. Border scheduling needs
a manager, ordinary cache scene and nearby grid or resident squares.
`scheduleLocReload` captures the manager at scheduling. Without one it can
queue the 25 ms flush. With one, a nonresident ordinary load rechecks its
version or refreshes discarded prepared work. Attaching replaces ray and
interaction state. It cannot change the earlier closure. Compare TSPS
resident admission. Record duplicate versus newer replacements through
flush, reply and installation. The historical two-versus-one held reply
observation has no current browser reproduction.

### B · Build, lighting and animation

**0B/0C/0E** — Initial native placement uses cached model data and
`RuneLiteMapLoader.buildScene` (`rl4.hn`), lights before linking bridges
and converts walls, individual objects then ground decorations. The removed
`dr.cb(Ldf;)V` has no resolved direct caller. A live replacement can use a
lit contoured model. Browser and TSPS merge across a tile before conversion.
Check suppression before lighting and a possible second `Scene.light` on
addition. Keep clean rebuild, live mutation, reversal, adjacent and upper
planes separate. Count actual merges, hidden faces and conversions.
Follow inactive GPU upload versus active dynamic draw, animation preparation,
missing-model fallback, resident tracks, selector changes, forced animation
and identity-checked expiry. Preserve weighted and rotated contours,
wall halves, fitted floors, door pairs and border lighting.

### C · Matching and publication

**0B/0C** — `beginLocReloadBatch` sorts map IDs. `queueLoadMap` supersedes
the active controller. Before handoff an updated version can retry inside
the pending batch. Later work belongs to the successor. Check window,
reload version, placement revision, group and variable reads again.
Failure clears the current group conditionally. Finalisation resolves the
member, releases prepared data, trims and resumes loads. Cancellation,
teardown and a late reply must leave the successor intact.

Whole restores can skip construction. On edited misses, placement, model
selection, projection, lighting, floor fitting and extraction can precede
`chunkSignatures`. `SceneBuffer.appendFragment` still copies, rebases and
rebuilds commands. Compare 64-tile acquisition plus padding with native
8-tile dirty zones, anchor versus rendered centre, spanning alpha, shared
lighting and dependencies. Track clone/transfer, retained arrays,
`refreshLocGeometry`, model-info texture and replaced buffers.
Batch members wait for the last resolution, including a failed sibling.
Tagged uploads bypass ordinary prepared slicing (256 KiB steps with
nominal 2 MiB / 2 ms checks). The frame draws **before** applying the
batch. Check the following draw and click. No hitch size follows from
the bypass.

### D · Visibility and interaction

**0E** — Recheck zoom, pitch, viewport, camera transforms and the same
ray against roof cutaway, hidden maps, gaps, bridges and low angles.
Compare distance-ordered opaque zones, temporary work, per-plane reversed
alpha, close face sorting, nested passes, cutout mip and actual write
masks with WebGL range culling and deferred alpha. Include shared versus
merged scenery, NPC writes, player colour/depth separation, direct
submissions, projectiles, single-draw fallback and AA. Preserve the
owner's `8d584d4b` scenery decision. The software basement and house
pixel counts have different inputs and thresholds. Neither identifies
actor, projectile or hardware accuracy.

### E · Players, NPCs and crowds

**0E** — Follow [actor selection and pose lifetime](../reference/webgl-actors.md#pose-data-and-lifetime)
through slot assembly, item overrides, body colours, float pivots, shared
vertices, posed cylinder, active model-view projection, original face gaps,
priority 10/11 ties and unsigned bias. Check deferred index lifetime, end
of frame, replacement and disposal. Native mode 2 separates opaque colour
and depth, then zone alpha. Keep per-actor ordering on land and decks.
Native NPC mode depends on composition and state. The specialised root
6011 pass is insufficient evidence for other NPCs. Include local and
observer shoulder, Bandos, first weapon after skilling, effects, action
fallback, hidden actors and click selection.

Use the [crowd populations](webgl-measurements.md#crowded-player-controls)
and [overlap comparisons](webgl-measurements.md#inter-player-overlap)
separately from the helm. Keep isolated submission, readback, logged-in
scene, actual selected actors and presented frames separate. At 183,844
charged bytes per historical Bandos pose, 91 fit and 92 exceed 16 MiB
before other entries. Check 60/91/92/100 distinct, 200/201 cutoff,
shared idle, walking, staggered, close, translucent and moving cameras.
Separate stable churn from synchronised misses. The historical 0, 12 and
48 of 48 pixel ownership differences at one tile, 48 and 8 fine units
justify testing cross-actor order even when individual lists agree.
A VAO capacity calculation cannot establish actual dispatch counts.

### F · Worker scheduling and session lifetime

**0B/0C/0D** — For integer ordinary map/terrain coordinates with multiple
workers, excluding decks, override positions, far-only, instances and doors,
`((31*x+y) >>> 0) % N` pins full and eligible edit loads. With three,
(50,50), (51,49), (49,51) all select 1. Hold content and priority fixed
and include spread coordinates (50,49), (50,50), (50,51) → 0,1,2.
Distinguish queue cancellation, pending reply abort, failure and pool
teardown. A failed wrapper terminates and rejects outstanding and subsequent
requests. No automatic replacement was found there. Verify recovery,
ownership and world-map rebinding. TSPS serialises per square, pins
eligible updates and prefers a prior idle owner for full loads. Its
bounded owner table and deferred `SquareSaves` (500 ms idle, 20 ms spacing,
byte bound, reconciliation with reads) give different cost boundaries.

First `OsrsClient.initWorkerCache` can pass local files and sparse state.
Returning `scene.js` calls `initCache` without files on `hasLoadedScene`.
Inspect queue rejection, map aborts, early chunks, subscriptions, NPC poses,
world-map disposal and the replacement generation. Losing local fetch
state permits `CacheIndex.fetchGroup` HTTP fallback. Distinguish this from
cold models, missing groups, failed persistence and actual decode. The 601
historical completions on a different page establish no causal latency.

### G · Travel, houses, minimap and child views

**0D/0E** — Client model reuse and GPU zone reuse have different criteria.
Check motion, templates, clean neighbours, roof remapping and login state.
The native 3×3 reuse check concerns transitions. Keep grid retention,
eviction, active swap and `SceneFrameHold` (up to ten seconds) distinct
from drawing and input. Verify Welcome dismissal, pose readiness, two
resets, cancellation during travel and release of the prior view. Preserve
server preparation and the zero-static-read requirement. Compared with
`ea213ae3` the map loader accepts an optional collision source for reach
checks. No new server timing follows.

Retain the [house decision](houses-and-instances.md#decision-and-coverage-limits).
Compare one 104×104 zero-border root, preview, narrow edits, wider 100 ms
fallback, confirmation, exit and reclamation. Since `52d0d375`,
`instance.js` changed minimap reuse, variable reads and floor clearing.
Check those consequences on future scene changes. Private encounters,
diagnostic templates and compact child views have different lifetimes.
Preserve fixed Medium and unresolved Auto populations separately.

For the [minimap](../reference/minimap-camera.md), follow linked, current
and promoted slots through raster and picks. Verify global X then Y
landmarks between scenery and dots, stairs, bridge cutouts and ship
markers. The [raster experiments](minimap-raster.md) at `3f188942`,
`6f5e22f4`, `e1fab2f3`, `5f7888a3` and `b8f248ac` span different sampling
and projection paths. Keep their 239 replay conventions separate. TSPS
`7686cb7c` → `35dd3780` changes fitting and records. The `656f598c`,
`3f316786` and `f007f9c8` client trees match each other. Later `33a434b5`
and `210563cf` precede the investigation's zoom, equipment and interface
state. The client trees for `3355bf76`/`d65615dd`, `078b01b5`/`c1039df4`,
`ef8926d2` and `ae285020`/`5e4483b8`/`a56b40d7` respectively match
`a8bc3822`, `fb0ff0e5`, `a4700d47` and `f5332eea` above.

For the [raft control](raft-helm.md#portable-reference-checksums),
`WorldEntity.applyDrawState` (`sd.at(ZB)V`) supplies the skeletal root and
negates `Matrix4f.m13` (`vp.sz`) once. `Scene.drawInternal`
(`eu.kg(ILvg;Lvg;IIIIIIJIIZ)V`) uses `Matrix4f.multiplyAlias`
(`vr.ls(Lvp;Lvp;)V`) at 152, 161, 175 and 415. Check centring, scale,
root, heading, parent, then camera against `WorldEntityAnimator.compose`
which compensates in camera space. Preserve axes, scale and 128 fine
units per tile. Compare visible, flattened and hidden states, tint, hull,
rider, effects, menus and picks through replacement and ID reuse.
The historical 3,819/3,840 versus 3,840/3,840 order matches isolate a
root-sensitive replay. Recheck Torva yaw 180°, normal pitch, cycle 206
frame 5, chest 203–205 versus hand 889/891. Keep 56 GL and 54 CPU pixels
separate. Root streams, matrices, face hashes and live unequipped and
Torva views were not regenerated here. The live cause remains open.

## Probe coverage and blind spots

[BrowserProbe](../../browser_probe.py) records environment, commit,
world/asset workers and asset queue/work samples. It prepends the
[probe module](../../tools/browser_probe.mjs) to successful
`/game/OsrsClientApp.js` and `/game/worker/RenderDataWorker.js` responses.
Check exact paths, successful injection, origin and per-page connection,
including workers after reset. [Report collection](../../tools/browser_report.py)
and [compact reduction](../../tools/browser_summary.py) have different
retention limits. Inspect the local schema-1 full report alongside the
compact report. Neither is a complete action trace.

| Existing observations | Missing join or affected retest |
|---|---|
| `browser`, `policy`, `pool`, `settings`, `storage`, `grid`, `evict` | Raw `settings.distance` reads the client field. `grid.distance` reads `viewRangeTiles`. Check actual LOD, override, AA, bindings, profile and store lineage per visit. All five historical reports said 25 in settings while 87 ordinary grids said 90. Keep that population separate. |
| `request`, `queue`, `queueEnd`, `send`, `reply`, `abort`, `workerEnd`, `terminal` | Job ID, parent, queue/dispatch priority, worker, epoch, mixed groups, late response and outcome help separate attempts. Missing end-to-end action, observer packet, suppression, timer ownership, per-placement revision lineage, replacement binding and successful click. A failed or cancelled attempt can lack reply statistics. |
| `sourcePrepare`, `mesh.validation`, `seed.*`, `model.firstMiss`, `sparseWait`, `httpGroup`, `decompress`, `archiveSplit`, `chunkSignatures`, `chunk.*`, `locFaces`, `locBuffers`, `locFinalize` | Correlate first model and mirror, actual merges/conversions, selectors, signature work, aliases, rebases, retained bytes and clone costs. Separate shared work and nested spans. A matched fragment can still require material and buffer uploads. |
| `materialsStart`, `materialsReady`, `uploadQueue`, `uploadBlocked`, `prepare`, `install`, `discard`, `publish` | Separate sibling wait, prepared bypass, textures, allocation, partial replacement, release and the first frame that actually uses the result. Installation does not prove visibility. |
| `view`, `viewEnd`, `instancePublished`, `instanceDraw`, `playerDraw`, `viewDraw`, `unfinished` | Draw gates require a ready, visible, unheld, unmasked frame. Player square and position must agree. View additionally needs the required grid. These fire once per qualifying transition, without proof of a specific edit, required actor pixels, Welcome dismissal, menu or successful input. |
| `frame`, `longTask`, `sample` | Active spacing, callback gap, CPU, pacing, held/masked states and optional heap. Need independent presentation, GPU time with disjoint handling, coverage, GL state, memory high-water, release and instrumentation overhead. |

Since `96c1f87e` the Python launcher is unchanged. JS lost the frame
`idle` field, installed floors moved from minimap blobs to terrain, and
view zoom moved from orbit distance to viewport scale. Verify marker
meaning before pooling older records.

- Page batches flush at 500 ms with 2,048 queued events, 3,800-byte
  batching and drops under socket pressure above 262,144 bytes. Collector
  queue 512, one-second drain timeout. Check final delivery, errors,
  sequence gaps, overflow, background, open jobs/requests and open holds.
- Full-page rings retain 12,000 trace entries, 1,200 frames, 512 transitions,
  512 completed request paths and 64 settings. Sample series default to
  120,000. Stage 11 recorded 36 drops and 1,367 lost trace entries.
  Historical frame windows rolled over. Missing events cannot prove absence.
- `match` requires exactly one matching earlier complete single-page
  report. It compares schema, environment **including commit**, non-storage
  settings, route (tile, plane, required, resident, status, camera and
  resolution scale) and selected path counts. Grid distance is absent from
  the tuple. Lost trace, lost frames and open jobs are not vetoes. It
  cannot validate a cross-commit pair or identical cache state.
- Keep historical A (local counts 4/3/0, one first miss, jobs
  1595/3726/2080/2081) apart from B (5/3/0, none, 1603/3736/2091/2089).
  Counts cannot reconstruct exact edits. Distinguish 4080/4112/4120
  admissions, warm 2047, post-eviction 2700/2408, edited 2325, and return
  2467 revision 42 versus 2510 revision 49. Preserve the qualified Stage 6
  and outstanding Windows Stage 7 comparisons. These IDs are archival
  leads. Raw historical reports were not available in the checkout.

### Static profiler checks

For each registered module supply its unmodified `web/` text as the route
fetch result. Capture `fulfill` bodies and pipe to
`node --input-type=module --check`. Inspect replacement multiplicity separately. No profiler session
or timed loop was started.

- [Player](../../tools/profile_player_poses.py) and
  [NPC](../../tools/profile_npc_poses.py) `observe` hooks transformed three
  and five modules respectively. [Terrain](../../tools/profile_terrain_draw.py)
  `renderer_probe` and `hold_client_config` (resume) transformed two.
  All ten parsed. The unguarded `square.locTracks` loop occurred once.
  Browser interception, worker routing, runtime scopes and actual GL
  samples remain unverified.
- [NPC square entry](../../tools/profile_npc_square_entry.py) fails static
  instrumentation on all three registered routes. `app.js` misses the
  `game/OsrsClientApp.js` branch and falls through to the scene hook.
  Neither `app.js` nor `scene.js` contains `mapManager.setMesh(key, square);`.
  `game/MapManager.js` resolves the initial window with explicit booleans. The old terrain loop also changed.
  Do not count this tool as current first-visible-NPC coverage.
- For [historical crowd scripts](webgl-crowd-replay.md#checks-for-a-new-measurement)
  use `git show <pin>:web/<path>` at `5378d0b3` (old), `4ce64228` and
  `6b8bca7e` (new). Apply only `modify` from `run.py` and `whole.py` to
  `scene.js` and `render/player/PlayerRenderer.js` with the archived
  `inject.txt`. Twelve transformed modules parsed. Whole-scene start,
  preparation, draw and sample hooks occur once each. Isolated sorting
  and pose insertion hooks occur once. The old group guard matches only
  the old build and the base ternary only the sorted builds.
  `bCount.drawn` occurs once before and twice after the migration,
  ahead of grounding. It cannot count actual submissions. The obsolete
  `poseRow` and first-player gate cannot prove readiness of every pose.
  Verify the roster, cutoff override, animations, culls, actual draw calls
  and readbacks independently before using any replay numbers.

### Automated scope

The [verification matrix](../plans/webgl-scene.md#verification-and-acceptance)
resolves to 42 existing test files. For example,
[test_web_loc_updates.mjs](../../tests/test_web_loc_updates.mjs) covers
slot replay, stale versions, failed siblings, timers and teardown.
Those isolated fixtures leave attachment order through actual transport,
hardware output and input open. The following functional subset passed
on Python 3.12.16 and Node 24.24.0 (29 Python, 100 Node, no skips).
The malformed collector fixture deliberately reports one error. No full
suite, browser integration, native launch, timing or hardware acceptance
is implied.

```sh
python -m unittest tests.test_browser_probe tests.test_browser_summary tests.test_parallel_world
node --test tests/test_browser_probe.mjs tests/test_web_performance_policy.mjs \
  tests/test_web_completed_square.mjs tests/scene-chunk-cache.test.mjs \
  tests/test_web_sparse_dat2.mjs tests/test_web_world_entities.mjs \
  tests/test_web_scene_frame_hold.mjs tests/test_web_camera_viewport.mjs \
  tests/test_web_worn_player.mjs tests/test_web_player_actions.mjs
```
