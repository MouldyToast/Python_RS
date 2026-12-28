# WebGL minimap scenery and View B walls

**Revision 243, cache 2796.** Widget 1338 draws terrain, zoom-aware map-scene
sprites, View B walls and live overlays. Only scenery uses the integer raster
from the supplied revision 239 zoom-enabled client. The camera, player, terrain,
click projection and overlay anchors keep their original fractional coordinates.

## From scene to widget

[The map worker](../web/render/loader/SdMapDataLoader.js) resolves bridge links
and floor flags before selecting boundary, game-object and floor-decoration slots.
Shared and late builds use the same projection. The six-tile padding is removed
once at export. Each signed 16-bit placement record holds sprite ID, local X,
local Z, definition width and depth, and slot (0–2 current, 3–5 upper). The
104-tile instance uses destination coordinates after rotating template chunks.
The sprite dimensions still come from the definition in its original orientation.

[MinimapImageRenderer](../web/rs/map/MinimapImageRenderer.js) leaves the PNG
free of scenery and walls. The source cache uses format 12 and terrain uses
format 60. Both the ordinary terrain key and the completed-square key change.
[OsrsClient](../web/game/OsrsClient.js) loads the indexed frames from the
graphics defaults in archive 8 (fallback group 317) before presenting floors.
The separate world map loads the same group on its own worker when needed.

[The wheel](../web/game/widgets/input/widgetMinimapWheelInput.js) moves in
quarter steps from 2 to 8 pixels per tile. The terrain quad uses this value
divided by four. [MinimapScenery](../web/widgets/gl/MinimapScenery.js) uses the
full value, including 4 at default zoom. Its north-up square has 16 pixels of
total padding beyond the larger mask dimension. For a 152-pixel mask the side
is 168 pixels, spanning 84 tiles at maximum zoom-out.

1. Convert the already centred view to 128 fine units per tile. Subtract the
   truncated half-span in fine units and split each axis into tile and remainder.
2. Index placements by destination row. Prefer the owning square over neighbour
   copies, including when the owner has removed a tree. Visit Z, X, plane and
   slot in that order. Cull outside the padded raster.
3. Centre the trimmed frame in quarter tiles, project both endpoints with
   signed integer interpolation, then restore original dimensions. Scale with
   16.16 steps, subtract trim offsets and skip transparent or clipped samples.
4. Upload the colour and last opaque owner together in one nearest texture.
   The two halves use 220.5 KiB combined for a 168-pixel side, plus an equal
   reusable CPU buffer. Use 14-bit yaw and signed 16.16 inverse sampling at
   logical mask pixels. Rotation changes uniforms alone. The surface rebuilds
   when the projected grid, zoom, dimensions, floor, instance or records change.

The reference is the right-hand zoom-enabled renderer in
`RuneLite-Minimap-Comparison.html`. The injected client's `ek`, `vd`, `ne`,
`ez`, `st`, `ra`, `yf.ed` and `yl.my` determine placement, scaling and sampling.
The View B stroke widths and the original terrain filter remain intentional
differences. Integer edges can move relative to the continuous projection.
Over 145 positions at each zoom, using X = 3222.5 + 13i/128 and Z = 3196.5 − i/18,
the player's tile corner differed by at most 1.89 logical pixels in Euclidean
distance before rotation. The click transformation stays continuous.

## Wall layer

The worker tracks the last stroke at each 4 × 4 wall sample. It crops the
result and merges adjacent full strokes of the same direction, plane and
colour. A fixed sprite cut would leave gaps where different texels are
transparent at the displayed zoom. Instead, each wall fragment checks the
same rotated owner sample as the scenery pass. A later opaque sprite covers
it. A transparent hole or earlier sprite lets the wall through.

Each stroke occupies four bytes. The first two are tile column and row from
the upper left. The third byte contains the direction (0–3), diagonal (4–5) or
corner (6–9), with bit 4 set for red and bit 5 for the upper plane. The final
byte holds the first and last visible quarters in successive two-bit fields.
Values of 16 or more encode a full run of `value - 14` tiles.

[MinimapRenderer](../web/widgets/gl/MinimapRenderer.js) uploads six vertices per
record once per wall version, draws one batch per square with walls and restores
the widget program. View B stays one render pixel wide. Live edits replace
placements and strokes together while retaining valid terrain. Identical strokes
retain their GPU buffers. Late floors use the latest source. Palette changes
keep the previous floor until its replacement is ready. Replacement, eviction,
instance transitions and logout invalidate stale requests and release resources.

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
the same placements as full builds and left terrain PNG bytes unchanged.

[Placement tests](../tests/minimap-scenery.test.mjs) cover negative origins,
trim, seams, replacements, selectors and rotated instance chunks.

### Widget cost on software WebGL

Chromium 149.0.7827.0 used ANGLE Vulkan SwiftShader on Linux. Both builds ran
widget 1338 in the same browser with the same nine Lumbridge squares, cache
sprites, 152 × 152 mask at 1× and hidden overlays. Each route used three
alternating runs of 241 measured draws per build, after warm-up. The baseline
was [f3f7f619](https://github.com/MouldyToast/Python_RS/commit/f3f7f619135ed7fad313cc2d805768df76322d01).
The Stage 3 house update left the compared widget and minimap raster unchanged.

| Route | Baseline median / p95 (ms) | Scenery median / p95 (ms) | Rebuilds and uploads per 241 draws |
| --- | --- | --- | --- |
| South 39 tiles at 15°, 2 px/tile | 0.5 / 0.7 | 0.7 / 2.0 | 78 |
| Turn 360° in place, 2 px/tile | 0.5 / 0.7 | 0.6 / 1.4 | 0 |
| South, turn and cycle 2–8 in quarter steps | 0.4 / 0.7 | 0.6 / 0.9 | 240 |

The timer spans frame clear, widget submission and a one-pixel synchronising
readback. Production uses no readback. Each rebuild made one texture update.
The baseline made zero scenery rebuilds or uploads after warm-up. Both reused
terrain throughout. Scenery costs more on this software GPU, especially at p95.

For these nine squares, packed wall and placement arrays grew from 15,462 to
30,620 bytes. Decoded sprite pixels used 41,616 bytes in the client. The
north-up buffer used 225,792 bytes each on CPU and GPU. Resident wall vertex
buffers after the southward run used 27,360 bytes before and 16,392 after.
Nine 256 × 256 RGBA terrain textures use 2.25 MiB in either build. These are
array and texture payload sizes. They exclude JavaScript object overhead,
driver allocation, encoded blobs and the rest of the game.

The widget projection and overlay order were checked against TSPS main
[`ce52c36f`](https://github.com/RSPSApp/tsps/tree/ce52c36f28718442665552dd9c412c076d4c4cfc/client/widgets/gl).
The earlier zoom experiments below describe the fixed-texture baseline.

## Icon alignment during movement

[TSPS widget 1338](https://github.com/RSPSApp/tsps/blob/2f202c00d9d6652fadad8e823d667e8b1f6c66c3/client/widgets/gl/widgetsGl/renderWidgetTree.ts)
projects each static icon from the square base plus its local tile coordinate plus 0.5.
The terrain and icons share the same interpolated player position, zoom and rotation.
Keep icons upright and anchored to the terrain. Only the local player stays at screen centre.

The baseline already put all 13,091 observed icon draws on tile centres during a Lumbridge
walk. The visible mismatch was at sprite edges. [createGL](../web/widgets/gl/gl-utils.js)
now disables widget multisampling as in TSPS. Python_RS retains the drawing buffer for
partial HUD redraws. The 3D scene uses a separate context.

[WebGLOsrsRenderer](../web/render/WebGLOsrsRenderer.js) owns the icon lists by square
and floor. Registration replaces supplied floors and eviction clears all four.
[TextureCache](../web/widgets/gl/texture-cache.js) fetches missing sprites asynchronously.
[WidgetsOverlay](../web/ui/devoverlay/WidgetsOverlay.js) budgets 2 ms per frame for
decoding and uploading ready sprites. The widget draws terrain, scenery, walls, icons, dots and markers
in that order, then captures click geometry.

At 1× scale and 4 pixels per tile, all 665 isolated icon crops from the recorded walk and
1,461 from controlled straight and diagonal movement matched the TSPS renderer in Chromium
with SwiftShader. Both renderers can advance by a display pixel when sampling a sprite.
Check real hardware and fractional display scales separately. Keep the
[alignment](../tests/minimap-dot-alignment.test.mjs), [sprite loading](../tests/minimap-icon-warm.test.mjs)
and [WebGL edge](../tests/test_web_minimap_icons.py) tests when changing terrain filtering.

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
comparison used `7686cb7c93dfee1fda56b4cde3ef976ea9a139cc`. The supplied revision 239 client
informed the raster experiment. RuneLite's exact base-map filter remains unverified.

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

## Regression checks

Run [the worker and widget checks](../tests/minimap-walls.test.mjs) and
[the WebGL sweep](../tests/test_web_minimap_icons.py) with cache 2796. The sweep
covers the eight quarter steps from 2 through 3.75 and the 4, 6 and 8 presets.
It also checks a mask offset from the canvas origin, fractional scale, doubled
scale, program restoration, buffer reuse and deletion.

For a manual check on a hardware GPU, start at Lumbridge (3222, 3218), rotate
at minimum zoom and reverse the zoom several times. Walk east past (3256, 3222),
(3270, 3222), (3302, 3222) and (3350, 3222), then return. Check the seam at
3264, use door 1535 at (3225, 3240), drop and collect an item, then switch
floors. Repeat after entering and leaving a rotated instance. Check hardware
frame times separately from software WebGL measurements.
