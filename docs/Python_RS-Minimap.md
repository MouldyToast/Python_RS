# WebGL minimap terrain, scenery, walls, icons, live markers and sailing

**Revision 243, cache 2796.** Widget 1338 paints terrain, walls and map-scene
sprites into one north-up surface at the selected zoom. It rotates and masks
the result, then draws landmark icons, dots and markers.

Start with `Client.drawMinimap` and `Client.drawMinimapOverlays` in
`named/src/` inside `r243.zip`. Use the [client reference guide](../AGENTS.md#client-and-rendering-references)
to check the original calls. For example, `drawMinimap` maps to
`client.rh(Llw;II)V`, one of three `rh` overloads in `direct/client.java`.
Verify `client.rh → hg/si → ud` for the dynamic surface and
`nz → lo, jc, pp, qt, zx` for landmark, item, NPC, child-view and player
order before hints and the destination. The projection still uses fixed-point rotation.
Player motion and camera retain fractional coordinates. The minimap rounds
sprite, pointer and plugin coordinates at their respective projection steps.

**Reference scope.** Unqualified client decisions follow the supplied
rev243 `direct/` source. The rev239 HTML replay, old method names and
software measurements below are historical regression controls. In
rev243 follow `client.mq` for masks, `ki` and eight-argument `ov` for
tile sampling, `fl.pp → zk.eb` for diagonals and `zw.sy` for rotation.
The supplied bundle's `tools/check_minimap.py` previously matched 2,816
shape, rotation and size combinations (57,024 pixels) with shared masks.
That isolates sampling from mask generation, compositing and clipping.

## From scene to widget

[The map worker](../web/render/loader/SdMapDataLoader.js) retains raw map
planes for compact squares, padded scenes and rotated instance destinations.
[MinimapImageRenderer](../web/rs/map/MinimapImageRenderer.js) uses the same
column and visibility rules for terrain and scenery. The six-tile padding is
removed once at export. Each signed 16-bit sprite record holds sprite ID,
local X, local Z, definition width and depth, and slot. Linked slots are
−3 through −1, current slots 0 through 2 and promoted slots 3 through 5.
A 104-tile instance uses destination coordinates after chunk rotation.
Sprite dimensions retain the definition's original orientation.

The renderer resolves the revision 243 blended underlay and overlay colours.
Secondary colour takes priority over average texture HSL, then primary
colour. A solid paint of zero leaves the previous pixel alone. Shaped tiles
retain transparent underlays and clamp overlay RGB to at least 1.

Each floor has two unsigned 32-bit words per tile in rows from the south-west,
X first. The high byte of the first word holds shape × 4 + rotation and the
low 24 bits hold the base colour, red in the low byte. Solid paints use shape
zero. The second word holds the shaped overlay colour with alpha. Ordered
triples after the grid hold tile index and both words for overlapping surfaces.
The worker transfers the arrays directly. [Terrain format 67](../web/game/worker/MapSquareCache.js)
invalidates old terrain and completed-square results that lack linked
scenery. Decoded source format 14 is unchanged. The client retains up to 128 floors (64 on touch
devices). A late reply must still match its source and palette.

[OsrsClient](../web/game/OsrsClient.js) loads the indexed frames from the
graphics defaults in archive 8 (fallback group 317) before presenting floors.
The separate world map loads the same group on its own worker when needed.

[The wheel](../web/game/widgets/input/widgetMinimapWheelInput.js) moves in
quarter steps from 2 to 8 pixels per tile.
[MinimapScenery](../web/widgets/gl/MinimapScenery.js) uses the
full value, including 4 at default zoom. Its north-up square has 16 pixels of
total padding beyond the larger mask dimension. For a 152-pixel mask the side
is 168 pixels, spanning 84 tiles at maximum zoom-out.

1. Convert the already centred view to 128 fine units per tile. Subtract the
   truncated half-span in fine units and split each axis into tile and remainder.
2. [MinimapTerrain](../web/widgets/gl/MinimapTerrain.js) clears to RGB 1
   and paints the intersecting tiles. Truncate each projected edge towards
   zero, using the same origin across squares. As in `vd`, clip the near
   edges and require complete far edges. For shaped tiles, `mf` → `du`
   samples the rotated 8 × 8 triangle mask. For each axis use
   `((8 * pixel + 4) * trunc(128 / dimension)) >> 7` before rotation.
   Cache masks by shape, rotation, width and height. Copy the ground into
   the colour buffer. Wall and sprite edits reuse ground.
3. Index placements by destination row. Prefer the owning square over neighbour
   copies, including when the owner has removed a tree. Visit Z, X, plane and
   slot in that order. Cull outside the padded raster. Draw each wall or
   sprite immediately at its place in that sequence.
4. Centre the trimmed frame in quarter tiles, project both endpoints with
   signed integer interpolation, then restore original dimensions. Scale with
   16.16 steps, subtract trim offsets and skip transparent or clipped samples.
5. Upload one nearest-sampled RGBA texture. The 168-pixel square uses
   110.25 KiB each for CPU colour, CPU ground and GPU colour. Use 14-bit yaw
   and signed 16.16 inverse sampling at logical mask pixels. Rotation changes uniforms alone. The surface rebuilds
   when the projected grid, zoom, dimensions, floor, instance or records change.

The historical rev239 comparison uses the right-hand zoom-enabled renderer in
`RuneLite-Minimap-Comparison.html`. The injected client's `ek`, `vd`, `ne`,
`ez`, `st`, `ra`, `yf.ed` and `yl.my` determine placement, scaling and sampling.
Integer tile edges can move relative to the continuous camera projection.
Over 145 positions at each zoom, using X = 3222.5 + 13i/128 and Z = 3196.5 − i/18,
the player's tile corner differed by at most 1.89 logical pixels in Euclidean
distance before rotation. Clicks use the fine focus described below.

## Bridge cutouts and linked scenery

Start with `Scene.setLinkBelow` and `Client.buildMapRenderTileData`.
The original revision 243 callbacks in `direct/` establish this order.

1. `eu.ar` and `eu.wh` preserve the original ground tile with its scenery,
   then shift planes 1–3 down at columns with bit 2 on plane 1. The browser
   computes the offset at read time. It keeps heights, locations and 3D
   collision independent of minimap selection.
2. `client.ob` checks the low 24 bits of the shifted ground paint or
   model underlay. On plane 0 a bridge with zero base RGB admits the
   linked ground. The palette maps black to 1. A missing base stays
   zero. A shaped overlay uses its underlay for this test. A solid
   overlay replaces it, including a transparent paint.
3. `client.hg` calls `client.si` twice, first for terrain and then for
   `client.ud` scenery. Both passes visit linked ground first, then the
   current tile if its flags exclude `0x18`, then the promoted tile if
   the next plane has bit 8. Test flags at the display levels. The
   linked decision is independent of those two flags.
4. `client.ud` visits the boundary, the first game object anchored at the
   tile, and the floor decoration in each layer. The widget sorts all
   nine slots within the tile. Border copies cannot resurrect a removed
   placement once the owning square is loaded. Landmark icons continue
   to use the shifted floor decoration only.

[TSPS Scene.setLinkBelow](https://github.com/RSPSApp/tsps/blob/ef8926d2b354b8eb6c5764ff982534fb67fa74d5/client/rs/scene/Scene.ts#L481-L540)
preserves the original tile. Its
[MinimapImageRenderer](https://github.com/RSPSApp/tsps/blob/ef8926d2b354b8eb6c5764ff982534fb67fa74d5/client/rs/map/MinimapImageRenderer.ts#L83-L174)
uses linked terrain but collects only current and promoted scenery. Follow
the direct client for the additional scenery pass and independent gating.
For door and instance edits that omit terrain, read only the bridge deck
materials through [SceneBuilder](../web/rs/scene/SceneBuilder.js).
Existing terrain stays resident. Instance edits replace the raw location
lists so later palette or floor requests see removals too.

At **(2885, 3556, 0)**, cache 2796 places object 1911 at (5, 36) in
square (45, 55). Its non-interactive shape-9 wall has rotation 1. Expect the linked record
`[5, 36, 9, 17]` on floor 0 only. Opaque decks hide linked slots. The
plane-1 shaped overlay has no underlay. Expect a light diagonal from
north-west to south-east, including after a partial edit and a floor reload.
[Widget 1338](../tests/test_web_minimap_scenery.py) checks its contribution
against the same floor with only that wall removed. Compare its appearance
with a live hardware client at matching zoom and yaw.

## Zoom-aware walls

A map-scene ID selects the sprite path (`ez`). Otherwise the worker keeps
shapes 0, 2 and 3 from the boundary slot and shape 9 from the game-object
slot. Each four-byte record holds local X, local Z, shape and flags. Bits
0–1 hold rotation, bit 2 marks an interactive object and bit 3 selects the
promoted plane. Bit 4 marks the linked ground. The two layer bits are
mutually exclusive. The replay fixes wall tints at `#eeeeee` and `#ee0000`.
Python_RS uses those values. The injected client randomises boundary tints
slightly at startup.

[MinimapScenery](../web/widgets/gl/MinimapScenery.js) indexes the records
alongside sprites. A later opaque pixel overwrites an earlier one. Transparent
pixels leave the old colour intact. A promoted wall at X can be covered by a
sprite at X + 1. The original tile edges determine the stroke before clipping.

| Shape | Raster rule |
| --- | --- |
| 0 | One logical pixel on the west, north, east or south edge for rotation 0–3. |
| 2 | Draw the same edge and the next clockwise edge. |
| 3 | Fill the corresponding corner, starting north-west. Each dimension is a quarter of the projected tile dimension rounded down, minimum one pixel. |
| 9 | Join opposite pixel centres. Even rotations start south-west, odd rotations north-west. Use `fv.yp` major-axis stepping with a rounded 16.16 slope and half-pixel bias. |

[MinimapRenderer](../web/widgets/gl/MinimapRenderer.js) draws the composite
once. This replaces the View B wall shaders, merged runs, per-floor vertex
buffers and sprite ownership texture. A logical pixel spans two framebuffer
pixels at 2×. [Floor registration](../web/render/render/minimap.js) retains
unchanged arrays across door and scenery changes. Palette swaps keep the
previous floor until a valid replacement arrives. Eviction, instance changes
and logout invalidate stale requests.

### Wall verification

[Worker checks](../tests/minimap-walls.test.mjs) cover border cropping,
promoted planes, wall and sprite edits, slot order and ground items.
[Instance checks](../tests/minimap-scenery.test.mjs) include four template
turns and a shifted bridge in a 104-tile scene. In the earlier rev239 replay on the nine Lumbridge squares,
all 2,691 current and promoted wall records from cache 2796 matched the replay by tile, plane,
slot, shape, direction and tint. Removing, changing and restoring both gate
halves (12986/12987) and door 1535 matched full builds without changing ground.

[Widget CRCs](../tests/test_web_minimap_scenery.py) use a 104-tile grid of
all four wall shapes and rotations at four yaws. Top-down RGBA CRC32 is
`f022ea1d` at 2 px/tile and `de51ea07` over all 100 frames. The occlusion
fixture also checks transparent sprite edges at 1×, 1.25× and 2×. Comparing
the entire padded buffer during movement matched 28,929,600 pixels, including
the clipped edges. On the Lumbridge route described below, all 1,025 frames
with terrain and walls and all 1,025 with scenery added matched the right-hand
renderer with identical inputs. Landmarks and dots were hidden.

[The moving wall test](../tests/test_web_minimap_icons.py) uses a row of
north edges at Z = 31, X = 32.5 and view Z = 31.5 + (i % 16) / 16. Turn
from 0° to 45° in quarter degrees and measure columns 24–103 of the 128-pixel
mask. Both View B and RuneLite had **zero missing columns** in 362,000 samples
over 25 zooms. The RuneLite per-column coverage CRC32 was `2b02e053`.
At 2 px/tile the coefficient of variation of angle-corrected column
brightness rose from 3.36% to 25.87% (25.89% worst across zooms). A rotated
one-pixel line can occupy one or two samples in adjacent columns. Expect
more variation in apparent thickness while turning, even with no gaps.

## Scenery verification

[The WebGL test](../tests/test_web_minimap_scenery.py) reads the actual widget
with cache mask 1178. Each frame contributes 152 × 152 binary coverage bytes,
top row first, including zeros outside the mask. The supplied Java checks are
independent of terrain, walls and overlays.

| Fixture | CRC32 | Opaque pixels | Mask changes |
| --- | --- | --- | --- |
| Tree 6, 2 px/tile, yaw 0 | `4e59bf19` | 7 | 16/144 |
| Same tree, yaw 683 | `b2ba88c0` | 6–8 | 16/144 |
| Same tree, yaw 2048 | `d27cb6e4` | 4–7 | 16/144 |
| Four sprites, 25 zooms, 675 frames | `c2475c3b` | varies | varies |

The separate Lumbridge replay matched all 435 scenery masks on the southward,
turning and combined routes in Chromium 149 with SwiftShader. These are controlled
captures. Check the swamp run in game, particularly from (3222.5, 3196.5) eight
tiles south at 2 px/tile. The swamp tree at (3211, 3194) and its stump
(1365 → 1352) both use sprite 6 and a 1 × 1 footprint. Expect the same
silhouette. For a visible live change, chop the tree at (3217, 3241) and
wait for regrowth while turning. Its stump changes sprite 0 to 6. Test the
gate pair at (3213, 3261–3262) and the door at (3225, 3240) as well.
Cache-backed removal, replacement and restoration on these two squares gave
the same placements as full builds and left packed terrain unchanged.

[Placement tests](../tests/minimap-scenery.test.mjs) cover negative origins,
trim, seams, replacements, selectors and rotated instance chunks.

## Terrain verification

[Tile tests](../tests/minimap-terrain.test.mjs) cover border cropping, zero
colours, bridges, promoted floors, square crossings, late arrivals and reuse.
[The widget sweep](../tests/test_web_minimap_scenery.py) hashes top-down RGBA
for all 52 shape and rotation combinations. The right-hand zoom-enabled
reference gives CRC32 `fce61bb2` at 2 px/tile and `5733d818` for all 100 frames
at 2–8 in quarter steps with yaw 0, 683, 2048 and 12117.

In a separate Chromium 149 comparison, use the nine Lumbridge squares and
mask 1178 at 1×. At each zoom, for i from 0 to 40, use X = 3222.5 + 57i/40,
Z = 3218.5 − 39i/40 and yaw = 360i/40 degrees. With identical replay inputs,
the visible pixels matched in 1,025 terrain frames and 1,025 terrain plus
scenery frames (18,659,100 pixels each pass). These earlier terrain checks excluded
walls, landmarks and other overlays.

The unmodified HTML replay stores one surface per tile. With actual worker
data from cache 2796, 248 of 147,456 north-up pixels differed at 2 px/tile.
Of 36,864 tiles, 58 showed linked ground through a bridge, including
(3231, 3261), and eight combined shaped planes, including (3258, 3158).
Across zooms the total varied from 66 to 69 tiles. Keep the injected client's
layer order. Repeating the reference ground routine in that order with the
same worker layers matched all 26,018,010 sampled pixels across 25 zooms.
This second check tests rasterisation independently of floor selection.

### Earlier terrain benchmark on software WebGL

Compare [5f7888a](https://github.com/MouldyToast/Python_RS/commit/5f7888a3f6a0ecf3ad6a8c73efab19cf79fbf76f)
and the terrain change in Chromium 149.0.7827.0 on Linux with Vulkan SwiftShader.
Use the same nine replay squares, cache sprites, View B walls, 152 × 152 mask
at 1× and hidden overlays. Alternate builds for three runs each, with 45 warm-up
draws, one initial positioning draw and 241 timed draws per run. The timer includes clear, widget submission
and a one-pixel synchronising readback. Production has no readback.

| Route | Before median / p95 (ms) | After median / p95 (ms) | Rebuilds and uploads each, both builds | Draw calls before → after |
| --- | --- | --- | --- | --- |
| South 39 tiles at 15°, 2 px/tile | 0.7 / 0.9 | 0.6 / 1.0 | 78 | 3,133 → 1,687 |
| Turn 360° in place, 2 px/tile | 0.7 / 1.0 | 0.5 / 0.7 | 0 | 3,133 → 1,687 |
| South, turn and cycle all zooms | 0.6 / 0.9 | 0.5 / 0.8 | 240 | 1,501 → 871 |

Start at (3222.5, 3218.5) for movement and (3222.5, 3196.5) for rotation.
Counts are per 241 draws. The walking p95 increased by 0.1 ms, one timer
increment. Rotation alone needed no rebuilds or uploads.

Removing nine 256 × 256 RGBA terrain textures saves 2.25 MiB of GPU payload.
At that checkpoint the composite used 225,792 bytes each on CPU and GPU. The extra CPU
ground buffer uses 112,896 bytes. A 64-tile floor takes 32 KiB plus 12 bytes
per additional surface (297,252 bytes across the nine live floors). These
figures exclude encoded PNGs, runtime objects and driver overhead.

[TSPS main](https://github.com/RSPSApp/tsps/tree/656f598cb085d37ca63be49b697f849ab988b8f7/client/widgets/gl)
uses fixed-resolution terrain. The wall experiments below describe the earlier
fixed-texture implementation.

## Wall benchmark on software WebGL

Compare [b8f248a](https://github.com/MouldyToast/Python_RS/commit/b8f248acdf8334042b466b015acbd47444ea1cf8)
with RuneLite wall rasterisation using the same browser, timer, inputs,
warm-up and routes as the terrain comparison. The table reports medians and
p95 across 723 measured frames per route per build. Counts are per 241 draws.

| Route | View B median / p95 (ms) | RuneLite median / p95 (ms) | Rebuilds and uploads each, both builds | Draw calls before → after |
| --- | --- | --- | --- | --- |
| South at 2 px/tile | 0.6 / 0.9 | 0.4 / 0.7 | 78 | 1,687 → 241 |
| Turn in place at 2 px/tile | 0.5 / 0.7 | 0.3 / 0.5 | 0 | 1,687 → 241 |
| South, turn and cycle all zooms | 0.6 / 1.0 | 0.5 / 1.1 | 240 | 871 → 241 |

A second run of the same benchmark on the final build gave the following
median / p95 times in milliseconds.

| Route | View B | RuneLite |
| --- | --- | --- |
| South at 2 px/tile | 0.7 / 2.4 | 0.5 / 1.5 |
| Turn in place at 2 px/tile | 0.5 / 0.7 | 0.4 / 0.6 |
| South, turn and cycle all zooms | 0.6 / 0.9 | 0.5 / 1.4 |

Median times fell in both runs. Mixed-route p95 increased by 0.1 and 0.5 ms.
Changing zoom every frame requires repainting the visible walls on the CPU.
The slower tail on this route warrants checking on hardware. Each upload fell
from 225,792 to 112,896 bytes. Across nine squares the wall arrays grew from
4,424 to 10,764 bytes. Sprite arrays remained at 26,196 bytes. The southward
run eliminated 16,392 bytes of resident GPU vertex buffers. These are payload
sizes, excluding JS objects, the row index and driver allocations.

## Landmark icon positioning

[The loader](../web/render/loader/SdMapDataLoader.js) resolves type-22 decorations,
including transforms and map element visibility. It removes the scene border
and emits local tile coordinates and sprite IDs for each floor.
[Registration](../web/render/render/minimap.js) replaces supplied floors,
retains omitted floors and clears empty ones. Eviction releases all four.
[Widget 1338](../web/widgets/gl/widgetsGl/renderWidgetTree.js) adds the ordinary
square or combined instance origin to the local coordinates. It checks
[TextureCache](../web/widgets/gl/texture-cache.js) without blocking.
[WidgetsOverlay](../web/ui/devoverlay/WidgetsOverlay.js) budgets 2 ms per frame
for ready sprites. The texture keeps its full canvas and trim offsets.

### Landmark order across map squares

The supplied rev243 client builds a single sequence in `kc.af`
(`kc.java:141–175`). For each X in the 104×104 scene, it scans increasing Y,
reads the floor decoration tag via `eu.bm`, and appends the sprite and tile
for a visible map element. Both paths in `client.rh` call `client.nz` after
the map surface. Its first overlay pass, `client.lo`, draws that sequence
in insertion order. Thus a larger X draws later even when it lies south of
an earlier tile. Equal X puts the northern symbol on top.

[TSPS extraction](https://github.com/RSPSApp/tsps/blob/ae28502037458c57735e4adcdc53dec7ea2e1816/client/render/loader/SdMapDataLoader.ts#L471-L516)
uses that order inside each square. The
[TSPS widget](https://github.com/RSPSApp/tsps/blob/ae28502037458c57735e4adcdc53dec7ea2e1816/client/widgets/gl/widgetsGl/renderWidgetTree.ts#L2624-L2665)
consumes one square at a time. Python_RS retains the worker lists and
merges them by world tile at the widget. `drawLandmarks` reads one cursor
per nonempty list from the [current view](../web/render/render/minimap.js),
at most nine ordinary squares or one combined instance. It compares
`map.x + localX`, then `map.z + localY`, before projection. It never sorts
the resident map collection or retains a merged copy between paints.

A missing sprite advances its cursor and queues the usual asynchronous
load. The next repaint reads the current floor lists and texture readiness
again. A delayed floor, replacement, removal or instance change therefore
needs no extra invalidation state. Terrain visibility only gates the scenery
pass. Landmarks retain their own distance check and mask, and live dots,
ships, hints and destinations still draw above them.

At Pandemonium, cache 2796 has the following two pairs straddling Y=2368.
The worker follows location opcode 82 to config group 35, then uses the
element's minimap flag and sprite ID to request index 8.

| Earlier tile and symbol | Later tile and symbol | Sprite IDs in draw order |
|---|---|---|
| (3173, 2370) ledger | (3175, 2367) docking | 7283, 7285 |
| (3184, 2368) task board | (3187, 2367) transport | 7281, 1504 |

### Landmark projection

The direct rev243 path is `client.lo` → `client.on` → `dp.ab`. The older
rev239 comparison below remains useful for the integer projection in
[MinimapRenderer](../web/widgets/gl/MinimapRenderer.js).

1. For each axis subtract `floor(view × 128)` from `tile × 128 + 64`. The view
   already includes the player's half tile. Multiply by pixels per tile, divide
   by 128 and truncate towards zero. Cull when `dx² + dz² > 6400`.
2. Use the same 14-bit yaw as scenery, even on an empty floor. Add
   `(dz × sin16 + dx × cos16) >> 16` to the mask centre X and subtract
   `(dz × cos16 − dx × sin16) >> 16` from centre Y. Signed shifts round down.
3. Use integer halves for mask and sprite dimensions. Round the resulting
   top-left corner to the nearest framebuffer pixel per axis, with exact
   half-pixel ties rounding up. Keep the sprite upright at its native logical
   dimensions. The widget mask remains active, including near the rim.

Landmarks share this projection with the live markers below. They can step
relative to the terrain during movement. Click conversion uses its own integer
rotation and zoom calculation. Widget multisampling stays disabled.

### Landmark verification

[The cache-backed overlap test](../tests/test_web_minimap_icons.py) compares
the whole masked widget at the Pandemonium seam with a single 104×104 scan.
It reverses the input squares, crosses the seam and varies yaw, zoom and UI
scale. [The draw sequence test](../tests/minimap-dot-alignment.test.mjs)
also checks a same-square control, equal-X ties, edits and sprite readiness.
The earlier order-only Chromium comparison used mask 1178 at 152 × 152,
sharing sprite projection and clipping with the reference. With yaw zero
and 100% UI scale the differing whole-widget pixels at 2/3/4 px per tile
fell from 136/87/11 at (3186,2368), 53/21/0 at (2171,3326) and 20/0/0
at (1756,3071) to zero. All nine fixed and 600 moving comparisons matched.
On hardware turn across Y=2368 at 2 and 3 px/tile, checking both pairs
against RuneLite at the same focus, scale and yaw. Repeat the other seams.
The following older measurements cover projection separately.

In Chromium 149 with SwiftShader, compare isolated icons against the zoom-enabled
right side of `RuneLite-Minimap-Comparison.html` at 1×. Use all 39 supplied sprite
IDs at each of the 25 zooms. In 975 frames, including 200 clipped at the rim,
coverage and colour matched after accounting for the replay's opaque black
sentinel. A further 290 frames matched with all landmarks on the nine supplied
squares, moving south from Lumbridge while turning at 2 px/tile and cycling zoom.

For the scale sweep, read the widget framebuffer around sprite 1488 after
compensating for its expected integer placement. Compare the entire crop at
each zoom with the first crop at that scale. All 22,575 frames matched across
100–400% in 1% steps, 25 zoom levels and 1×, 2× and 3× density multipliers.
These are renderer inputs. The live viewport can cap the requested scale.

[Projection checks](../tests/minimap-dot-alignment.test.mjs) cover the full UI
percentage range, signed rotation, culling, square crossings, click conversion,
floors and instance refresh. [WebGL checks](../tests/test_web_minimap_icons.py)
exercise the real cache sprite at nine scales and all zooms, including
half-pixel ties. [Loading checks](../tests/minimap-icon-warm.test.mjs) cover
asynchronous warming. On hardware, walk and turn near a landmark at 2 px/tile,
check its interior and mask edge at fractional UI scale and confirm clicks
still follow the ground.

## Live dots, destination and hints

In rev243 follow `client.nz`, `bj` and `on`. The historical revision 239 injected `client.pm` (`method2023`) draws live sprites after
the rotated map and landmarks. [Widget 1338](../web/widgets/gl/widgetsGl/renderWidgetTree.js)
follows that order. [Scene publication](../web/render/render/minimap.js)
passes the fractional view, player interpolation fraction and visible actors.
For each axis, `projectMarker` subtracts the two integer fine coordinates
before multiplying by pixels per tile and truncating the result towards zero
after division by 128. Rotate the integer pair with the landmark formula.
Zoom changes the separation of markers. Their own sizes stay fixed.

### Dots and flag

| Order in pm | Source and rendering rule |
| --- | --- |
| Ground items (`pc`) | [GroundItemStore](../web/game/data/ground/GroundItemStore.js) supplies one occupied pile per tile on the current floor. Draw frame 0 at the tile centre. |
| NPCs (`tr`) | [The server](../net/browser_server.py) resolves the observer's transforms. [The client](../web/game/OsrsClientApp.js) retains the numeric form in `modelType` before choosing an animation key. Use the visible scene list, reject absent, unclickable and map-hidden forms, and add half the NPC size to its interpolated origin. Draw frame 1. |
| Remote players (`mb`) | Skip hidden players and other floors. Take the interpolated centre and select friend (3), same nonzero team (4), friends chat (5), clan (6) or regular (2), in that priority order. |
| Hint (`ti`) | Draw the active target during its visible blink phase, as described below. |
| Destination | Use frame 0 of `mapmarker` at the floor-matched tile centre. Reaching the destination clears it. |
| Local player | Draw the visible rider’s white 3 × 3 square last, one pixel left and above their projected position. On foot the position is the centre. |

The server omits the local player from the remote list. It supplies worn item
IDs. Following `class59.method1346`, the last nonzero team in the twelve
appearance slots wins. Reuse the loaded item definitions and cache the team
for the lifetime of that actor and equipment. Friends and clan membership
come from the existing client lists.

[TextureCache](../web/widgets/gl/texture-cache.js) packs the seven 4 × 5
`mapdots` frames into one texture. A reusable vertex buffer keeps submission
order even for alternating colours. This avoids sorting overlapping players
by texture. No live marker is baked into the north-up surface. In `qr` →
`bu.ap`, squared distances up to 2500 use normal sprite offsets. Beyond that
and through 6400 the masked blit starts at the trimmed frame origin. For
the 15 × 30 flag this shifts its ink one pixel left. Beyond 6400 it is culled.

### Hint markers and arrows

The packet decoder and [hint handler](../web/network/serverConnection/handlers/authTick.js)
update [HintArrow](../web/game/HintArrow.js). Use the NPC packet index even
when its dot is suppressed, the tile's encoded sub-tile offset, a player
index (including local `serverId`) or the existing world-entity position.
Missing targets and clear packets leave no marker. Keep the existing blink
clock. The injected `jl` (`method2102`) branches on the squared integer
distance before rotation.

- Through 4225 draw the upright `mapmarker` frame 1 via `qr`.
- Above 4225 and below 90000 take `atan2(east, north)` after fixed-point
  rotation. Truncate the sine and cosine offsets separately at a radius
  of half the mask width minus 25. Lift the arrow centre by 10 pixels.
- At 90000 or beyond the ordinary sprite cull leaves the target invisible.

[MinimapRenderer](../web/widgets/gl/MinimapRenderer.js) shares the map's
inverse sampler with `yl.im` (`class651.method15179`). The arrow reads a
20 × 20 crop from the normalised 31 × 31 `mapedge` frame, with signed
16.16 increments about (15, 15). For angles below π/2 in the atan2 range,
increment each pivot axis whose logical render dimension is odd. Restore
the widget shader and active texture unit before drawing the flag.

### Marker verification

[Packet and widget tests](../tests/minimap-projection.test.mjs) exercise
target selection, disappearance, blink, odd raster dimensions and arrival.
[Projection tests](../tests/minimap-dot-alignment.test.mjs) cover all 25 zooms,
100–400% in 1% steps and density multipliers 1, 2 and 3. The
[cache-backed WebGL test](../tests/test_web_minimap_markers.py) compares
264 whole frames to independent sprite blits, including all dot colours,
a transformed NPC, the flag trim boundary, distant arrows and overlaps.

In Chromium 149 with SwiftShader, start at 2 pixels per tile. For each zoom
move one tile east and half a tile south while turning once in 41 samples.
With an isolated item, NPC, remote player, tile hint and flag, all 5,125
opaque silhouettes matched the reference calculations at 1×. A separate
22,575-frame display sweep compared moving dot, near hint, flag and edge
arrow crops at each zoom with the first crop at the same scale. All matched.
The latter checks stability after displacement. It uses renderer inputs,
which can exceed the scale available in a live viewport.

Check on a hardware GPU with a second player, overlapping item piles, an
NPC changing form and a hint crossing the rim. Verify social colours with
live membership data.

## Sailing and nested world views

Start with `Client.drawWorldEntityDots`. Check the original rev243
`client.qt`, `mm` and `fo(df,int,int)` for hidden views, rotated
ship sprites and projection. [Player and NPC rendering](Python_RS-WebGL-Actor-Rendering.md)
covers the separate 3D pose, priority and depth decisions.

In the earlier revision 239 injected client, `pm` calls `ly` between root
NPCs and root players. Each visible world entity draws its ship sprite
(`xg`), ground items (`pc`), NPCs (`tr`) and players (`mb`) in order. Flush
queued dots before the next ship so that the next hull can cover them.
Ships stay separate from the cached north-up surface. Motion and rotation
reuse the decoded sprite textures.

### From packets to the minimap

[The native relay](../net/browser_server.py) associates each rider and item
with the owning world ID. Two views can reuse deck coordinates or NPC slots.
[ServerBinaryDecoder](../web/network/packet/ServerBinaryDecoder.js) retains
the root build base from WORLDENTITY_INFO, including while the player is on
a deck. [OsrsClient](../web/game/OsrsClient.js) matches REBUILD_WORLDENTITY
to the position stream and records the active plane from the deck NPC packet.
Use the type's base plane until the first such packet.

On boarding, [the server](../net/worldentity_info.py) sends just the
rider’s boat and reseeds that player’s list. A nearby boat can return on
the next tick. The relay delivers its rebuild **before** WORLDENTITY_INFO.
The client cancels pending removal for every returning ID before checking
whether a replacement mesh is ready or the five-second wait has expired.
Otherwise the second player to board can lose the first boat in both views.

If one update removes and reuses a slot, clear the old interactions,
effects, NPCs and scenery while keeping the new view and its mesh load.
For a genuine nearby replacement with a different ID, retain the old
3D mesh until the new mesh is ready or the wait expires. This keeps the
grace period from [TSPS](https://github.com/RSPSApp/tsps/blob/210563cfd2e47e345155db8ef2c67bcd3c8bb562/client/game/OsrsClient.ts#L9383-L9507)
and moves cancellation ahead of cleanup for the relay’s packet order.

[The widget](../web/widgets/gl/widgetsGl/renderWidgetTree.js) reads interpolated
positions in current packet order. A missing position or definition skips
that view. A missing sprite delays only its hull. The active list retires
old markers immediately, independent of the 3D mesh replacement grace period.
Each scene frame updates moving ships and nested actors even when the
observer stands still on shore.

To [check boarding](../tests/minimap-worlds.test.mjs), board a raft and
a sloop four tiles apart in both orders. Check both viewpoints with the
second mesh ready before the other boat returns and with loading delayed.
Both decks and both minimap hulls should appear after re-entry. At a shared
berth, the minimap omits the overlapping mode-1 hull while the world shows
its flattened silhouette. Both views recover on separation without a rebuild.

[Deck projection](../web/widgets/gl/minimapWorlds.js) follows `client.da`,
`class374.method9531`, `class476.method11430` and `class539.method12821`.
Remove the deck base from absolute player, item and tile coordinates.
NPC_INFO positions are already local. Subtract half the deck dimensions
in fine units and the signed type offsets. Form the yaw quaternion at
single precision. Multiply and add in Java float order relative to the
**root build base**, truncate to integer fine units and restore that base.
Applying float rounding to absolute world coordinates can lose a fine unit.
Only then apply the shared marker zoom and rotation.

The minimap follows the projected rider until they take the helm. The scene’s
fractional camera and the 3D deck matrix stay independent of the minimap
projection. Deck item dots use the south-west corner, while root items use
the tile centre. NPC hints search the root slot and then the scoped slots.
Tile hints resolve the deck before applying the sub-tile offset. The
reference treats a walk flag separately. It stores build-local tiles and
draws them from the root origin, so a deck walk need not show a flag over
the moving deck. Heading mode supplies steering indicators.

### Deck movement and interaction

[WorldEntity](../web/game/worldview/WorldEntity.js) bases deltas on the newest
target and plays the oldest step first. It buffers three cycles at startup
and allows 30 client cycles per step. [Deck loading](../web/render/render/worldEntity.js)
keeps the resident mesh during a loc rebuild. Test an interrupted replacement,
timer cleanup, tracking loss and return. The
[3D transform comparison](Python_RS-WebGL-Actor-Rendering.md#low-pitch-raft-report)
remains open. Keep minimap projection independent of idle rocking.

- [Boarding](../api/sailing/boarding.py) separates guest membership from
  owned slots. Check Board-friend from the gangplank and 934:8 (script
  109, RESUME_P_NAMEDIALOG), owner present at this dock, capacity 2/5/10,
  refusal and guest return on owner departure. Check Board-previous with
  the moored public hull and after reallocation. Let it coast to a stop,
  then compare saved dock and fine pose. Test transfer to The Zenith
  (definition 9, OPWORLDENTITY1) and return to the original deck or shore.
- Pick in the deck's inverse rendered view. Preserve view, tile, plane
  and option mask. At Port Sarim, hidden overlay 161 defines the raft's
  plane-1 strip 32 units above water. A prior Chromium fixture had ten
  pick faces and no visible terrain triangles. Walk (6435,36,1) →
  (6435,35,1), then Take 17 coins (995, OPOBJ3_V2) without leaving the
  deck. Compare sail, tile and attached graphics and projectiles to a
  turning deck from another boat and shore.
- Cross raft and sloop from four tiles apart in both boarding orders.
  Watch both riders and shore. Rotate, move a root player through a hull,
  separate, leave tracking range, return and reboard. Check both picks,
  marker recovery, idle motion, water and silhouette tint on hardware.
  Earlier Chromium crossings used controlled positions with native updates.
  Repeat wall 1911 while moving and compare to a matched live client.

### Boat overlap in rev243

[WORLDENTITY_INFO](../net/worldentity_codecs.py) writes the priority byte
after the entity index. The rider receives 2 and [observers](../net/worldentity_info.py)
receive 1. [The decoder](../web/network/packet/ServerBinaryDecoder.js) reads
it as `drawMode`. [OsrsClient](../web/game/OsrsClient.js) preserves packet
order and interpolates positions. After interpolation, [the scene](../web/scene.js)
calls [placeWorldEntities](../web/render/render/worldEntityPlacement.js).
The renderer, picker and minimap consume one result even if the minimap
widget is closed or a deck mesh is loading. The widget still projects
corners with its own float arithmetic and builds fresh dot lists per paint.

- Direct `gm.cb`, `ky` and `ih.cq` give the occupied scene precedence, then
  process priorities 2 and 0 before 1. Each priority-1 vessel tests earlier
  placements, including flattened boats. A shore observer can therefore
  see a different winner from either rider.
- `er.at` and `ve.ac` use the full heading, signed centre offsets, a maximum
  extended by one fine unit and inclusive comparisons. `cc.cv` tests root
  players and NPCs with actions against the nearest of sixteen orientations
  with the actor rectangle inset by one fine unit. A passenger alone cannot
  trigger overlap.
- Cache 2796 index 2 group 72 gives raft, skiff and sloop bounds of
  128 × 384, 256 × 640 and 384 × 1280 fine units. The sloop bounds centre
  has a −256 longitudinal offset, independent of the deck attachment.
  All 14 definitions use the default HSL 39188 from `oc`. None sets the
  opcode 28 priority-0 option. The project sends priorities 1 and 2 here.
- `gf.cj`, `sd.at` and `eu` (2877–2888) keep the child scenery and apply
  −1200 before scaling by 0.01 on the positive-down axis. In
  [WorldEntityAnimator](../web/render/WorldEntityAnimator.js), height
  above the origin in positive-up fine units becomes `(height + 1200) × 0.01`
  before idle motion. The movement transform, rider, camera and collision
  coordinates stay independent. The retained mesh keeps its last appearance
  during replacement and cannot contribute hits or suppress a new boat.
- GPU 1.13.10 `GpuPlugin`, `VAO` and `vert.glsl` supply the
  [shader](../web/render/render/init/shaders.js) comparison. Mix the
  untextured vertex HSL toward the definition at strength 127/128. Preserve
  textured lighting and face alpha. Restore normal height and clear the tint
  on separation. [TSPS frame rendering](https://github.com/RSPSApp/tsps/blob/078b01b5c8f7762af0519035494850771ac4c5c3/client/render/render/frame/render2.ts#L339-L379)
  guides per-world binding. Its passenger test and extra low-opacity draw
  differ from the direct client's bounds test and vertical scale.
- Hide child actors, attached effects and interaction targets while flattened.
  Invalidate pending deck hits and menus on suppression or replacement.
  `sd` (673, 860–863) and `client` (4174) skip the nested minimap pass.
  The same decision controls [ground markers](#ground-markers).

### Sailing camera target

[Helm.Sailing.js](https://github.com/RSPSApp/tsps/blob/33a434b5467cf6842a92cee36b8eecabd459b8fe/server/plugins/skills/sailing/Helm.Sailing.js)
provides the server comparison. The supplied rev243 direct client defines
the camera calculation. The browser follows TSPS
[frame order](https://github.com/RSPSApp/tsps/blob/c1039df4909809aaee52d21fe51b4565aeee8072/client/render/render/frame/render.ts)
and [horizontal follow](https://github.com/RSPSApp/tsps/blob/c1039df4909809aaee52d21fe51b4565aeee8072/client/render/render/camera2.ts).

| Event | Camera and minimap focus |
| --- | --- |
| Board, ride as a guest or walk on deck | Project the player through the current deck transform. |
| [Take the helm](../content/skills/sailing/sailing_helm.py) | After setting steering and deck walk modes on the grab tick, target the occupied world entity. Ignore repeated grabs and mismatched rides. |
| Sail, stop the sail or turn | Follow the same boat’s interpolated position, including during a root build-base change. Speed and heading mode do not select a target. |
| Release, continue under sail, chart, transfer or [exit while steering](../content/skills/sailing/sailing_gangplank.py) | Restore walk modes including the root override, target the local player and then clear the helm lock. Keep the existing sail stop delay. |
| Camera reset, lost boat, changed deck or disconnect | Drop the target and pending heading. A delayed mesh retirement or reused world ID cannot restore focus. Login creates a fresh player state. |

[The encoder](../net/effect_codecs.py) uses opcode 93, five bytes.
The local catalogue calls it `CAM_TARGET_V4`. Both revision 243 references
call it `CamTargetV3` (RsProt encoder at
`e780c51395c4ef7dc648662b57507f72c87124d7` and RsProx decoder at
`ff7f31d0ab2bb50f6d17955cbf714ef71923eafa`). Send the negated type byte
(`fe` for world entity, `00` for player) followed by the little-endian
32-bit index. [The bridge](../net/browser_server.py) delivers rebuilds
and membership first. [The handler](../web/network/serverConnection/handlers/inboundWorld.js)
binds the positioned entity to its live allocation. Player restoration
selects the controlled actor. These are the two targets sailing emits.

#### Vertical focus in rev243

In the direct source, `client.java:34621` reads `jo.dd` through `ze.ej` and
`ze.ft`. Follow `client.ih` → `nu` → `ca(long)` at line 25195 after entity
interpolation. The tick near line 18242 omits the frame's actor adjustment.
`ll` locates the view and `mf` resolves the target. The actor supplies its
own level through `da.al`. The hull uses the parent view's active plane
through `sd.ea` → `sd.al`, independent of the rider's plane and hull Y.

[Root position](../engine/process/player_build_area_processor.py) supplies
the ride's parent level. [Actor updates](../engine/process/player_post_tick_process.py)
and [tick packets](../net/player_info.py) switch active worlds for each view.
The relay carries each level with NPC info. [OsrsClient](../web/game/OsrsClient.js)
keeps the root level separately from deck levels. After entity interpolation,
[the scene](../web/scene.js) checks the [live target](../web/render/render/worldEntityMotion.js)
and passes both views to [resolveCameraFocusHeight](../web/render/render/camera2.js).

| Target | Vertical focus in positive-up model units |
| --- | --- |
| Player on land | Root footprint on the player's plane + 8 + follow height |
| Rider on deck | Root surface at the hull + deck footprint on the rider's plane + 8 + follow height |
| Hull while steering | Root surface at the interpolated hull + follow height |

- [Point sampling](../web/game/scene/BridgeHeightSampler.js) follows `client.qp`
  at line 22360. Resolve the owning square and plane at each sample. Plane 1
  flag 2 promotes the plane by one up to plane 3. Interpolate the four
  heights bilinearly, including on triangulated floors. Outside the grid
  the sample is zero.
- `client.ix` at line 39485 samples the centre, corners and interior points
  spaced 128 units from the low edge in both axes. The packed heights already
  face up, so use the maximum and add 8 for an actor. The direct client takes
  the minimum and subtracts 8. [Appearance size](../web/game/scene/ActorFootprint.js)
  comes from `cz.ac` and `cz.getFootprintSize` (51 units, half-width 25 for
  a normal player). Forced movement affects the standing footprint separately.
- Apply the vertical result immediately, converting to scene units once at
  128 units per tile. The horizontal 500-unit snap rule and fractional
  easing stay independent. The session supplies the current script
  follow height. See the [camera controls](#camera-regression-controls).

The rider keeps their own deck path, footprint and picking plane.
For [rev243 steering poses](Python_RS-WebGL-Actor-Rendering.md#steering-and-player-regressions),
the renderer sorts the player at their own ground height. Drawing and picking
use the active sequence's lift. Neither the lift nor renderer clearance
affects camera height.

#### Zoom and viewport projection

[OsrsClient](../web/game/OsrsClient.js) owns one [camera viewport](../web/game/CameraViewport.js)
per widget session. The VM and renderer share it across scene loads. Reset
creates a new instance so a delayed listener from an old login cannot
change the current camera. [WidgetManager](../web/widgets/WidgetManager.js)
binds the scene widget (content type 1337) on root activation and clears it
on replacement. The camera uses the widget's logical dimensions and ancestor
offsets. CS2 returns (−1, −1) for effective size without the widget.

1. [Login](../engine/process/player_login_process.py) sends script 626,
   which invokes 605 to set the small and large limits to 128–896.
   [Gangplank](../content/skills/sailing/sailing_gangplank.py) and
   [shipyard](../content/skills/sailing/sailing_shipyard.py) send 603
   (→ 604 → 605 and 42) for −100–896 at sea and restore 128–896 on exit.
   [RUNCLIENTSCRIPT](../net/script_codecs.py) sends types in call order,
   reversed values and the script ID. [The decoder](../web/network/packet/ServerBinaryDecoder.js)
   restores that order before the widget queue runs the script.
2. After menu, minimap and widget handling, [wheel dispatch](../web/game/widgets/input/widgetScrollWheelInput.js)
   delivers signed notches to the mounted script 39. It checks varbits
   6357 and 4606, reads the logarithmic settings, subtracts 25 per notch
   and invokes 42. Resize 904 → 909 and settings 3899 also reach 42.
   Use the scripts in cache 2796 index 12 for limits, interpolation,
   varcs 73/74 and opcode 5530. The initial follow height is 50.
3. [ClientOps](../web/rs/cs2/handlers/ClientOps.js) implements rev243
   `np.bs` (5530/5531) and `er.bb` (6200–6205). `kw.bm` converts script
   FOV to a short via `trunc(2^(7 + value/256))`. Read back through
   `ln.bd` before the next wheel event. Rounding can lose a unit.
   `ng.ci` interpolates the two factors over heights 334–434, then
   adjusts the factor or adds bars to satisfy the aspect limits.
   The pixel scale is `trunc(effectiveHeight × factor / 334)`.
4. `eu` calls `client.sy()`. For eye distance use `client.et` on the
   rendered pitch and the independent 6201 zoom range (default 256–320).
   Interpolate over the effective height, truncating before computing
   `trunc((600 + 3 × angle) × zoom / 256)` model units. The injected
   1.13.10 JAR stores the pitch and yaw offsets in separate locals
   13 and 12. The direct decompilation reuses `var17` for both.
5. [Camera projection](../web/camera.js) uses the X and Y magnitudes
   from the supplied RuneLite GPU 1.13.10 `GpuPlugin` and `Mat4.projection`,
   `2 × scale / width` and `2 × scale / height`. Keep WebGL's depth
   convention and separate view and projection matrices. The combined
   matrix drives frustum and overlay projection. [Frame rendering](../web/render/render/frame/render.js)
   maps the viewport onto both the scene and output buffers.
   [Picking](../web/render/render/interact/menu2.js) maps CSS coordinates
   into that rectangle and excludes the bars. The browser probe reports
   pixel scale as zoom.

Browser integration follows [TSPS camera and frame ownership](https://github.com/RSPSApp/tsps/tree/c1039df4909809aaee52d21fe51b4565aeee8072/client/render/render),
`game/Camera.ts` and `game/widgets/input/widgetScrollWheelInput.ts`.
Use rev243 integer arithmetic for scaling and distance. Regressions cover
[opcodes, clamping, culling and rays](../tests/test_web_camera_viewport.mjs),
[scaled framebuffers](../tests/test_web_scene_frame_hold.mjs) and
[packed scripts with three decks](../tests/test_web_camera_follow.py).

#### Pitch and terrain response

**Input and script readback.** [Orbit controls](../web/camera.js) keep
one requested angle in radians. A full turn is 16384 camera units or
2048 script units. Start at `Interpreter.handleCameraOpcodes` and
`Client.setCameraAngles`. In `direct/`, verify `np.bs` (5504–5506),
the injected `client.ov(yaw, pitch)`, `client.uk(long)`, `client.zu` and
`gz.aq`. On a write convert eight camera units per script unit. On a read
round the float product with 2607.5945, mask to 14 bits and shift right
three. Keep [the separate distance conversion](../web/game/CameraViewport.js)
in `client.et`. At 244.75 script units the readback is 244 and distance uses 245.
Cache 2796 scripts 143, 1050 and 2734 exercise forcing, retaining and
changing pitch. Script 2734 uses `of.java` opcode 4005 (RANDOMINC) to select
225–230, increments a repeat and calls 5048 to apply the heading. See
[the math handler](../web/rs/cs2/handlers/MathOps.js) and TSPS
`rs/cs2/handlers/MathOps.ts`. At default speed `client.cx` doubles vertical mouse motion
and `uk` halves it. Middle drag uses the accumulated pointer displacement
at one script unit per vertical pixel. Horizontal drag and minimap yaw are unchanged.

| Setting | Requested limit in camera units | Script endpoints | Terrain target for a rise of h model units |
|---|---:|---:|---|
| Default | 1024–3064 | 128–383 | clamp(1536 × h, 262144, 784384) |
| Camera → Expand pitch limit | 1–4160 | 0–520 | clamp(1024 × h, 0, 784384) |

The [Camera plugin](../web/game/plugins/camera/CameraPlugin.js) uses
`zoom.relaxCameraPitch`, off by default. Turning it off or stopping the
plugin restores the ordinary clamp. This follows the injected
`setCameraPitchRelaxerEnabled` and `client.px` in 1.13.10. The separate
server flag `di` has only a false reset in the local spyglass path.

**Rendered angle.** [Camera follow](../web/render/render/camera2.js)
advances the [terrain minimum](../web/render/CameraPitchFloor.js) with
the whole 20 ms cycles returned by the existing horizontal follow step.

1. In `client.in(I)V` near lines 18152–18243, take the eased focal tile
   in the root scene, on the followed entity's plane. Scan only for
   local X and Z in 4–99. Resolve bridge bit 2 on plane 1 independently
   at each of the 81 corners, promoting by one plane below plane 3.
   The centre may be in a different square from the highest corner.
2. For the centre use `in.cu → df.an`. Interpolate the painted or shaped
   face with `aan.ae`, falling back to the signed shifts in `df.xl`.
   [TileSurface](../web/game/scene/TileSurface.js) keeps shape and rotation
   in the existing texture across worker and cache boundaries. Add floor
   decoration thickness (shape 22, [loc opcode 96](../web/rs/config/loctype/LocType.js))
   in positive-up coordinates. The rise is the largest positive raw corner
   height minus this centre, or zero. Keep the C1 actor footprint and deck
   adjustment out of this calculation.
3. Starting at zero, add the truncated difference to the target divided
   by 24 when rising or 80 when falling. Shift this accumulator right
   eight for the minimum in camera units. Use the larger of the request
   and this minimum for distance, eye, view, projection of actors and
   overlays, and picking. `se.ce` checks the sightline below rendered
   angle 310. The player's own roof check remains active at every angle.
   Logout clears accumulated terrain pressure. A helm change preserves it.

[TSPS browser reference](https://github.com/RSPSApp/tsps/tree/078b01b5c8f7762af0519035494850771ac4c5c3/client)
supplies the ownership and cadence in `render/CameraPitchFloor.ts`,
`render/render/camera2.ts`, `render/render/camera/roof.ts` and
`game/plugins/camera/CameraConfig.ts`. Use rev243's higher precision and
injected relaxer formula. See [cycle and surface regressions](../tests/test_web_camera_follow.mjs)
and [packed scripts and terrain](../tests/test_web_camera_follow.py).

#### Camera regression controls

C1 corrected the old root plane-1 sample (240 at Port Sarim). C2 uses
script follow height and viewport scale. C3 applies the rendered pitch to
distance and sightline. The following are historical native-server and
Chromium 149 SwiftShader measurements with cache 2796. Use a 1000 × 640
window, 974 × 640 scene, pitch 0.75 radians, yaw −3π/4 and zoom 512.
Board and approach each helm normally. Measure rider → steering → release.

| Control | Expected result |
|---|---|
| Raft, skiff and sloop vertical focus | Before C1 138 → 336 → 138, C1 136 → 96 → 136, C2/C3 115 → 75 → 115. Eye height 1249.9285 → 1209.9285 → 1249.9285. Switch immediately. |
| Rider ground anchor before bobbing | Raft (436,299), skiff (415,251), sloop (418,222). At this zoom the sloop mast can exceed the viewport. |
| Script 42 | 25 + trunc(25 × 512 / 256) = 75. Hull 0 + 75, rider 0 + 32 + 8 + 75. At sea −100 gives scale 185 and follow 16, 896 gives 2774 and 112. Restore 512. |
| Wheel and land | One notch 512 → 487, scale 981 → 915, follow 75 → 72. Distance stays 1665. At 512 walk (3222,3218) → (3220,3218), focus 323 → 373.0625. |
| Viewport scale at zoom 128 / 512 / 896 | 774 × 334 gives 181 / 512 / 1448 at distance 1332. 974 × 640 gives 346 / 981 / 2774 and 1174 × 720 gives 390 / 1103 / 3121 at distance 1665. |
| Pitch and script | 0.75 reads 244. At height 640, trunc(640 × 512 / 334) = 981 and trunc((600 + 3 × 244) × 320 / 256) = 1665. Drag to both limits, disable expansion at 520 and expect 383. Script 143 sets 225, compass yaw 1536 preserves pitch. |
| Roof edge | Roofs visible, Immersive Roofs off. Bridge (3240,3224) admits 3. Castle (3208,3218) stays 0 at 309 and 310. Outside (3222,3218), yaw 512, zoom 512, expect 0 then 3. |
| Hill (3022,3416) | Rise 568 − 48 = 520. Ordinary target 784384, request 128 → rendered 382, distance 2186. Expanded target 532480, request 0 → 259, distance 1725. Integer settling can finish 23 below or 79 above target. |
| Return to flat (3013,3449) | Normal request 128 returns to 128, distance 1230. Turning should preserve the low request on the hill. |

The probe used script 2234 to set zoom and pointer events for wheel and
steering. At zoom 512 retain 75 through trim, 115 after release while
coasting and 323 on shore (3050,3193). Reboard and repeat both steering
paths (observed headings 11 and 0). Confirm the top action over water
after each zoom change. Keep the active root build base while aboard.
Compare steep terrain, roof edges, full boarding UI and moving views
on hardware alongside RuneLite. For contact checks use the actor guide.

#### Minimap focus

In the earlier rev239 trace, type 2 reads the world entity position into
`field1051` and `field871`. [The minimap](../web/widgets/gl/minimapWorlds.js)
uses that immediate focus for the raster, hull, overlays and clicks.
`method1905` projects the player separately, truncates both scaled deltas
and rotates with signed 16.16 shifts. `method2023` draws the white square
at that offset. Player hints track the rider, world-entity hints track
the boat, and both helm arrows retain their centre and radius.

### 3D navigation arrows at the helm

The white arrow previews the **Set heading** action under the pointer.
The yellow arrow shows the last heading sent by a scene or minimap click.
It lasts 30 client cycles (about 600 ms). A matching preview disappears
until the confirmation expires. Moving the pointer to another bearing can
show both arrows. Neither arrow tracks the current direction of travel.

#### Input and control

1. [sailing_helm.py](../content/skills/sailing/sailing_helm.py) sets the
   default and root world to heading mode, the occupied deck to walking,
   and the camera target to the boat. Release restores walking and the
   player camera. The renderer requires the same live entity and controlled
   view, so passengers and replacement boats cannot inherit an indicator.
2. In RuneLite 1.13.10 rev243, `dp.java` projects a pointer ray onto the
   horizontal plane through the boat. [Scene picking](../web/render/render/interact/check.js)
   uses [pickSeaPoint](../web/render/render/worldEntityMotion.js) in root
   coordinates for both hover and click, including picks over other decks.
   Reject nearly parallel or backwards rays. Keep the occupied deck's
   walk and facility actions. [HelmSteering](../web/game/sailing/HelmSteering.js)
   converts the signed float angle `atan2(-dx, -dz)` to 2,048 units,
   truncates, adds 64, wraps and divides by 128. The cardinal headings
   are 0 south, 4 west, 8 north and 12 east.
3. Store the bearing and boat on pinned menu action **60**. Hover only
   reads the top action. [MenuAction](../web/ui/menu/MenuAction.js)
   rechecks mode and entity when dispatching the stored bearing. A stale
   walk action cannot turn into a steering command. Compare `client.java`
   action 60 and `hu.java` for minimap input. [Minimap presses](../web/game/widgets/WidgetInputController.js)
   retain their own pointer calculation. Both paths call `sendHelmHeading`
   once and share the cycle-aligned `clientState.helmHeading` expiry.
4. [The browser bridge](../net/browser_server.py) validates `set_heading`.
   [The native client](../net/native_client_r243.py) writes packet 13
   (`SET_HEADING`, one `p1_alt3` byte). The [decoder](../net/input_codecs.py)
   reads `g1_alt3` through the handler registered by `sailing_gangplank.py`.
   [handle_set_heading](../content/skills/sailing/sailing_boat.py) requires
   the helm, navigating facility state 3 and a heading from 0 to 15.
   It sets the target angle to the heading times 128 and applies the sail
   setting. Confirmation represents the local send, independent of server
   movement or acknowledgement.

#### Models and projection

[HeadingIndicators](../web/render/HeadingIndicators.js) follows `gm.java`
through `uu.cp` (confirmation) and `mp.ck` (preview). Graphics defaults
(index 17, group 3, opcode 5 in `abo.java`) supply models 57378 and 57379
in preview, confirmation order. Cache 2796 contains 42 vertices and 61
faces per model. Use the `an.java` and `eb.bl` lighting parameters
`(128, 43690, 0, -1, 0)`. Preserve the opaque outline, translucent fill
and baked 22-unit lift. Load once per scene on entering steering mode
and release the buffers with the scene.

[The scene](../web/scene.js) uses the interpolated hull position before
camera smoothing and the root height at the hull (`client.nj/nb/nf`).
For angle `heading × 128`, subtract the truncated sine and cosine products
from fine X and Z, and rotate the model by that same angle. The radius is
`max(512, trunc(1400 - 4 × zoom / (height / 334)))` fine units. As in
`ng.ci`, projection zoom and viewport height use the same pixel units.
Both arrows use the effective viewport height and pixel scale from the same camera frame.
Scene depth applies, so a sail or pier can obscure an arrow.

Compared [TSPS browser input and rendering](https://github.com/RSPSApp/tsps/tree/3355bf762ce2cf4b3b2f6052db9d3b8970e8c33c/client)
at `3355bf762ce2cf4b3b2f6052db9d3b8970e8c33c`. The refresh at
`9c353961bc7c93f78a0f915cb9f40035ead5931c` had no changes under `client/`.
The distinct menu action, rounding, models and projection follow rev243.

#### Verification

[Heading tests](../tests/test_web_heading_indicators.mjs) cover all 16
bearings, boundaries, ray picking, action priority, expiry, control loss,
reused IDs and asynchronous teardown. [The browser cache test](../tests/test_web_heading_models.py)
checks the actual models, both render passes, colours and buffer lifetime.

Two local Port Sarim runs used the native server and Chromium with
SwiftShader. The harness boarded each boat, routed to its helm and invoked
Navigate. Real pointer events exercised the scene and minimap. These
are the recorded bearings in the second run.

| Boat | World hover and click | Minimap confirmation | Concurrent world preview |
| --- | ---: | ---: | ---: |
| Raft | 7 | 14 | 8 |
| Skiff | 9 | 1 | 9 |
| Sloop | 12 | 3 | 12 |

On each boat the hover sent no packet, each click sent once, matching
arrows collapsed to the confirmation, and different bearings produced
both model draws. Checked moving hulls, camera rotation, expiry and helm
release. Captured browser frames before, during and after confirmation.
The comparison used the supplied rev243 client code and cache. A paired
live RuneLite capture and physical GPU comparison remain untested.

### Ship and helm pixels

Revision 243 archive 72 selects five ship sprites, 7288–7292, in cache 2796.
Use the same 80-pixel centre cutoff as ordinary dots. With zoom in pixels
per tile, the scale is `zoom × 64`. The destination dimensions are the full
canvas dimensions times scale, shifted right eight bits. The source pivot
uses the trimmed frame halves. The 14-bit sampling angle is
`(yaw + (orientation << 3) + 8193) & 16383`. The extra unit comes from
`ly` subtracting the heading from 16383. For each 16.16 sine and cosine,
multiply by 256 and divide by scale, truncating towards zero. The
[WebGL sampler](../web/widgets/gl/MinimapRenderer.js) reproduces
`class651.method15257` with integer source coordinates and logical mask
pixels. At fractional UI scales, resolve physical pixel centres against
the logical rectangle before sampling. The outer edge is exclusive.

In heading mode, `hc` draws the pointer preview and the most recently sent
heading using mapmarker frames 2 and 3 before the local white square.
Quantise the preview to sixteen headings relative to the camera and place
the frame 30 pixels from the centre. [HelmSteering](../web/game/sailing/HelmSteering.js)
records the direction actually sent for 30 client cycles (600 ms).
Minimap presses use the pointer heading calculation below.

The browser integration was cross-checked against
[TSPS main at 3f316786424b271ef7567a600aad824663abab54](https://github.com/RSPSApp/tsps/tree/3f316786424b271ef7567a600aad824663abab54/client).
Its `worldEntityMotion.ts` and `HelmSteering.ts` supply the existing scene
and input conventions. The injected client supplies the minimap arithmetic.

### Sailing verification

- [Deck tests](../tests/minimap-worlds.test.mjs) compare six positions at
  all 2,048 headings to a Java CRC32 of 3066729704. Each pair is X then Z,
  signed little-endian 32-bit fine coordinates relative to the root base.
  They also cover removal, replacement, overlap priority and nested hints.
- [Relay tests](../tests/test_web_browser_ticks.py) follow real packet formats,
  shared deck coordinates, plane selection, reused NPC indices and disembarking.
  [Helm tests](../tests/test_sailing_helm.py) check target bytes and cleanup
  on release, transfer, charting, forced exit and logout.
- The Java rider fixture uses deck offsets (−96, 144) fine units from a
  rotating hull at (6208, 4931) relative to the root build base. Vary yaw,
  hull orientation, 2–8 pixels per tile in quarter steps, 100–400% UI scale
  and 1×, 2×, 3× density. CRC32 of 22,575 physical top-left X, Y pairs
  (signed little-endian int32) is **1974268974**. The hull stays at (0, 0)
  relative to the mask. A Chromium 149 SwiftShader sweep with cache sprite
  7288 also checked each hull origin and sent-arrow rectangle, sampled
  the first white pixel at the expected rider origin and checked the
  centre click, deck telemetry and plugin projection. All 22,575 passed.
  This sweep samples the rider, while the framebuffer tests below compare
  whole sprites.
- [Framebuffer tests](../tests/test_web_minimap_sailing.py) compare all five
  cache sprites at 25 zooms at distances 0, 69, 80 and 81, both helm frames
  at all sixteen headings, removal and seven representative UI scales.
  Include 102% and 105% to catch exact half-pixel ties.
- The extended Chromium 149 SwiftShader sweep compared raft 7288 at the
  centre and 69 logical pixels east against the same scanline calculation.
  For each physical pixel subtract the rounded sprite origin, add 0.5,
  divide by scale, then take the floor to select the reference pixel.
  All 45,150 frames matched at 25 zooms, 100–400% in 1% steps and 1×, 2×
  and 3× density. These are renderer inputs, independent of viewport caps.
- On a hardware GPU, board with a second player, rotate while walking on
  deck, pass another ship and drop an item. Check the helm preview, the sent
  heading, disembarking and the first frames after a scene replacement.
  At 2 pixels per tile take the helm off-centre. The hull should stay
  centred as it turns, with the white square over the rider. Release under
  sail and confirm the square returns to the centre while the boat moves.

## Reproduce the original wall problem

Use [the previous renderer](https://github.com/MouldyToast/Python_RS/commit/3f188942025ea5ecff98a64193abc0befcfd2699).
Stand at Lumbridge (3222, 3218, plane 0) at 1× UI scale. Zoom out from 4 to 2 pixels per tile.
Watch the west wall of the castle at 0°, then alternate between 15° and 16°. Move while turning
and check the trees at the lower left. Repeat at 3 pixels per tile.

A normal 64-tile square starts as a 256 × 256 image. A one-pixel wall occupies half a display
pixel at maximum zoom-out. Nearest sampling can pick ground on both sides of the wall. As the
camera turns or the player moves, the samples shift. Replaying the same loaded texture reproduces
the gaps without loading another square. A wall that stays visible can still shimmer as its
brightness or thickness changes.

The original static sweep found gaps in 44.4% of sampled columns in Python_RS and 44.1% in TSPS
at 2 pixels per tile. Bilinear sampling alone left 3.5%. Check the sampler at draw time.
[TSPS drawTile](https://github.com/RSPSApp/tsps/blob/35dd3780e6e3ad86d1db6144cd8040c06cdfd83c/client/widgets/gl/MinimapRenderer.ts)
selects nearest sampling even though the initial upload can use linear filtering. The TSPS
comparison used `7686cb7c93dfee1fda56b4cde3ef976ea9a139cc`. The historical revision 239 client
informed the raster experiment. The current zoom-enabled sampling path is documented above.

## What the four experiments established

| Experiment | Result | Limitation |
| --- | --- | --- |
| [Per-zoom raster](https://github.com/MouldyToast/Python_RS/commit/6f5e22f471aa79c88dc8041d416fd57531405754) · reverted | Snapping walls to the displayed grid closed gaps once the new images arrived. | The 80 ms delay, worker raster, PNG encode/decode and upload left a flickering fallback. Squares switched at different times. Wall brightness still varied by 25.46% at 2 px/tile. |
| [One reduced level per texture](https://github.com/MouldyToast/Python_RS/commit/e1fab2f33215048d61f8db2d58de4dae2d61fc92) · reverted | Filtering the resident terrain from the first draw removed zoom jobs and reduced variation to 3.27%. A 128 × 128 RGBA level costs 64 KiB per normal square. | Filtering the whole image softened scenery. At 2 px/tile the wall averaged half the brightness of a full pixel. |
| Stronger walls · local only | In each 2 × 2 block, double the weight of wall pixels, capped at full coverage. Mean wall brightness rose from 0.50 to 1.00 at 2 px/tile. | The whole map still passed through the filter. The trees stayed soft. |
| Filter near walls · local only | Use the weighted result only where the filter footprint touches a wall. Sample the original image with nearest elsewhere. This kept the tested trees sharp and the test wall continuous. | The prototype guessed wall identity from red and white. Unrelated objects can match, nearby scenery can soften and fine details can still flicker. |

On the same live route, the per-zoom build issued 12 extra worker requests and the single-level
build issued zero. Loading the base floor can still take time. No hardware performance claim
follows from these Chromium 149 / SwiftShader runs. The selective trial has no live travel or
hardware GPU result.

## Evidence to reproduce

| At 2 pixels per tile | Original | Stronger walls, entire map filtered | Filter near walls |
| --- | ---: | ---: | ---: |
| Missing wall columns out of 14,480 | 6,438 | 0 | 0 |
| Wall brightness variation | 90.49% | 3.27% | 3.27% |
| Tree crop matching original pixels | 100% | 32.1% | 100% |
| Tree crop local contrast | 9.59 | 4.88 | 9.59 |

- **Moving wall.** Draw a white shape-0 wall, rotation 1, along row 31 of a 64-tile square
  on black. Centre at (32.5, 32.5). For 181 frames rotate from 0° to 45° in 0.25° steps,
  adding `(frame % 16) / 16` tiles to the starting Z. Read columns 24–103 of a 128 × 128 target.
  Count a gap when peak red is below 16/255. Sum red per column, multiply by the cosine of
  the angle and divide by 238. Report standard deviation divided by mean. The earlier static
  sweep used whole degrees and a threshold of 24. Keep the two datasets separate.
- **Scenery.** Use the same Lumbridge textures, a square 128 × 128 mask and no actors or icons.
  Over 33 frames turn from 12° to 20° while moving half a tile east and one tile north.
  Compare the lower-left 39 × 28 pixels (x 0–38, y 100–127). Average absolute RGB differences
  between adjacent pixels horizontally and vertically. The exact match applies only to that crop.

The companion reports are `Minimap-WebGL-comparison.html`, `Minimap-rasterisation.html`,
`Minimap-motion.html`, `Minimap-walls.html` and `Minimap-detail.html`. They are separate
captures. The measurements above can be repeated without committing those files.

## Minimap clicks, plugin outlines and redraws

### Input differences in rev243

`hu.ak` (603–662) accepts button 1 or button 4 when mouse camera is off.
`cc.java` opcode 3110 writes `il.hb`. In the browser
[ClientOps](../web/rs/cs2/handlers/ClientOps.js) stores `mouseCam` on the
script context, [widget input](../web/game/widgets/WidgetInputController.js)
accepts left-click for movement and heading, and [orbit](../web/camera.js)
takes middle drag independently. Middle-click parity remains open. Verify
both settings on land and at the helm, inside and outside the mask,
with a menu open and control disabled. A permitted press must send once
without rotating. With mouse camera enabled, drag must orbit without
walking or steering. Preserve right-click reset.

`client.rh` chooses the fixed sprite only for `!ll && es == hr`. Otherwise
it draws the dynamic surface. [OsrsClient](../web/game/OsrsClient.js)
`setMinimapZoomable` resets zoom to 4. The wheel and script zoom setters
are gated and the widget continues to use the dynamic renderer. This is
a deliberate browser difference. Keep a fixed-path port conditional on
a reproducible discrepancy. Compare rotation, edges, linked scenery,
marker positions and click targets at 4 before and after toggling zoom.

### From a press to a route

[Widget input](../web/game/widgets/WidgetInputController.js) uses the canvas
offset and CSS scale from [UiScale](../web/ui/UiScale.js). Widget actions and
open menus take precedence. In states 0 and 3, count whole wheel notches over
the widget rectangle when zoom is enabled. Subtract 0.25 px/tile per notch
and clamp to 2–8. Right-click inside the alternate sprite mask resets to 4.
This follows the supplied client's mouse button 2. Browser middle-click no
longer resets zoom. The mask includes both endpoints of the row span.
A pending alternate sprite prevents input until it loads, while the draw
sprite can already display the map.

Revision 239 `class414` calls `class204.method6693` (injected `hq`).
[The displayed geometry](../web/game/scene/minimapProjection.js) captures
focus and 14-bit yaw, independent of any later camera update. Floor the
logical press relative to the widget origin and subtract half the **click
mask** dimensions using integer division. For offsets dx, dy and signed
16.16 sine and cosine, compute

```text
east  = (cos * dx + sin * dy) >> 16
south = (cos * dy - sin * dx) >> 16
scale = pixelsPerTile / 128
tileX = (focusX + trunc(float32(east / scale))) >> 7
tileZ = (focusZ - trunc(float32(south / scale))) >> 7
```

Here focus is in absolute fine units. Adding the integer root build base
after the shift gives the same result. At the helm use the hull centre.
Elsewhere on deck use the rider transformed into root coordinates.
Never feed these rounded values back to the scene.

- Walking follows `client.method2112` → `class366.method9387` (injected
  `nw`). [MenuAction](../web/ui/menu/MenuAction.js) updates the destination.
  The [gateway](../net/browser_server.py) validates signed offsets, yaw and
  local fine coordinates. [The native writer](../net/native_client_r243.py)
  sends [revision 243 opcode 100](../net/protocol.py) with its five-byte
  movement prefix and 13-byte minimap report. Keys are 0, 1 for Ctrl and
  2 for Ctrl+Shift. The report carries dx, dy, 11-bit yaw, 57, 0, 0, 89,
  player-local fine X and Z and 63. The player stays deck-local in this
  report. Ordinary scene walks still use opcode 47. Both enter the existing
  [route handler](../engine/process/player_input_process.py).
- At the helm use `client.method2049` on the pointer angle. Round the
  float32 product of float32 atan2(dy, dx) and 325.9493f. Subtract 512
  and the 11-bit yaw, add 64, wrap to 2048 and divide by 128. This sends
  one of sixteen headings directly, even near the centre. Scene steering
  uses the ray at the hull height as described above. Disabled interaction sends neither.

### Ground markers

Shift-right-click a Walk here entry to mark its logical plane. The plugin keeps
`groundMarker.region_*` records and adds sharing actions on the
[world-map orb](Python_RS-WebGL-Interfaces.md#floating-world-map). Check labels,
colour, confirmation and import/export separately from opening the map.
[Scene geometry](../web/game/scene/SceneGeometry.js) samples bridge height on one
plane for all four corners. Preserve transparent pick faces within player and
roof limits and the visible-only exception for forced-ground overlays. In the
cache-2796 Falador fixture, the angled ray picked (3042,3378) on transparent
overlay 64. Rendered ground alone picked (3041,3378).

The [RuneLite API at 68265e8](https://github.com/runelite/runelite/blob/68265e85b7606b917da51f5faed352f7a6274045/runelite-api/src/main/java/net/runelite/api/Perspective.java)
and [GroundMarkerMinimapOverlay](https://github.com/runelite/runelite/blob/68265e85b7606b917da51f5faed352f7a6274045/runelite-client/src/main/java/net/runelite/client/plugins/groundmarkers/GroundMarkerMinimapOverlay.java)
define the plugin projection. [Ground Markers](../web/game/plugins/groundmarkers/GroundMarkerPlugin.js)
translates saved template coordinates into each loaded copy. Deck points
are cached by world-view object so replacing an ID cannot reuse its old
templates. During overlap, [the minimap overlay](../web/game/plugins/groundmarkers/GroundMarkerOverlay.js)
skips hidden decks before translating markers. The saved template point
survives and its outline returns on separation. This plugin policy keeps
outlines consistent with the visible decks. Filter by that view's bounds and plane. For each tile project
SW, NW, NE and SE, transforming deck corners into the root independently.

For each corner, reject squared fine distance greater than or equal to
`trunc(2560 * 4 / pixelsPerTile)²`. Truncate each scaled fine delta to a
pixel before rotation. Add `(cos * east + sin * north) >> 16` and
`(sin * east - cos * north) >> 16` to the **widget** centre. Negating an
already shifted north component can move a point by one pixel. All four
corners must pass. Draw above the widgets without clipping to the sprite.

[The stroke rasteriser](../web/game/plugins/groundmarkers/MinimapStroke.js)
matches the one-pixel antialiased Java2D polygon on a 256 × 8 subpixel grid.
It integrates both contours before blending, including coincident corners
at minimum zoom. Cache up to 256 projected outline shapes per renderer.
Batch same-colour spans using one reusable alpha texture. Include physical
pixel centres at the near edge and exclude the far edge.

### Timing and verification

In revision 239, `class162` dispatches content type 1338 to
`client.method2174` on the widget pass. [The scene](../web/scene.js)
publishes the minimap when it finishes the world pass, including the
loading path. [WidgetsOverlay](../web/ui/devoverlay/WidgetsOverlay.js)
presents it in the same browser frame and folds in queued widget work.
The active map bypasses the idle HUD cap. Input and asynchronous assets
can still request a paint between scene frames. Redraws reuse the existing
north-up surface. Marker damage includes the 80-pixel radius and the
outer stroke joins. Hidden or blank maps retire their input geometry.
There is no 100/200 ms polling timer, actor hash or 500 ms plugin timeout.
The existing hint blink uses ten visible cycles out of twenty.

Browser ownership was checked against [TSPS f007f9c8a19e5810b10f2676014a232eaccd8f19](https://github.com/RSPSApp/tsps/tree/f007f9c8a19e5810b10f2676014a232eaccd8f19/client).
The supplied client and matching RuneLite plugin determine the arithmetic.

[Java comparison vectors](../tests/minimap-input.test.mjs) start at 2 px/tile
and cover all 25 zooms, every integer 100–400% scale and densities 1, 2 and 3.
The 22,575 cases vary fractional focus, yaw and signed press offsets. CRC32
values use the loop order in the test.

| Output | Java 21 reference CRC32 |
| --- | ---: |
| Tile X, Z and helm heading as little-endian int32 | 415824452 |
| Four corners and a range probe, int32 pairs with −999 for rejection | 2957247176 |
| Complete 32 × 32 alpha planes from antialiased BasicStroke(1f) | 3608673087 |

An additional 100,000 moving deck projections compared full 48 × 48
alpha planes against Java 21, CRC32 3757692977. Sharp corners can extend
five pixels beyond the projected bounds. Intersect the offset lines in
canvas coordinates before testing the miter threshold.

[WebGL pixel tests](../tests/test_web_minimap_markers.py) compare the scaled
stroke against the logical mask. An extended Chromium 149 SwiftShader
sweep with revision 243 mask 1178 used all 22,575 scale and zoom combinations
above. Within each outline's padded rectangle, compare every physical pixel
centre to the corresponding logical alpha. All 200,660,388 samples matched.
The client created the alpha ramp once and uploaded no further stroke textures.
These are synthetic marker inputs in the live renderer.

[Input frames](../tests/test_protocol_movement.py),
[ground markers](../tests/ground-markers.test.mjs) and
[redraw tests](../tests/minimap-redraw.test.mjs) check dispatch, culling,
view replacement, damage and timing. On hardware, mark a tile near the rim,
walk and turn at 2 px/tile, zoom through fractional steps and check right-click
reset. At the helm compare the pointer preview and sent heading while moving
between the deck and shore. Check frame pacing on a high-refresh display.

## Regression checks

With [cache and browser setup](../AGENTS.md#verification-and-delivery)
run the focused checks from the repository root. Confirm browser cases ran.

```sh
node --test tests/minimap-*.test.mjs tests/ground-markers.test.mjs tests/teleport-boarding.test.mjs tests/test_web_camera_follow.mjs tests/test_web_camera_viewport.mjs tests/test_web_heading_indicators.mjs tests/test_web_world_entities.mjs tests/test_web_scene_streaming.mjs tests/test_web_shared_scene.mjs tests/test_web_completed_square.mjs tests/test_web_loc_updates.mjs tests/test_web_world_menu.mjs tests/test_web_scene_raycaster.mjs
python -m tools.verify tests.test_web_camera_follow tests.test_web_browser_ticks tests.test_protocol_movement tests.test_web_minimap_scenery tests.test_web_minimap_icons tests.test_web_minimap_sailing tests.test_web_minimap_markers tests.test_web_heading_models
```

Run [the worker and widget checks](../tests/minimap-walls.test.mjs) and
[the WebGL sweep](../tests/test_web_minimap_icons.py) with cache 2796. The landmark and
wall sweeps cover all 25 zooms. Check the offset mask, fractional and doubled
scales, program restoration, buffer reuse and texture deletion.

For a manual check on a hardware GPU, start at Lumbridge (3222, 3218), rotate
at minimum zoom and reverse the zoom several times. Walk east past (3256, 3222),
(3270, 3222), (3302, 3222) and (3350, 3222), then return. Check the seam at
3264, use door 1535 at (3225, 3240), drop and collect an item, then switch
floors. Repeat after entering and leaving a rotated instance. Check hardware
frame times separately from software WebGL measurements.
