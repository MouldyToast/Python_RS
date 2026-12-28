# WebGL minimap zoom and wall flicker

**Revision 243, cache 2796.** The WebGL minimap uses the first prototype's View B.
Terrain and map-scene sprites keep their nearest-sampled texture. The widget draws
walls in a separate pass at one render pixel across the zoom range.

## Wall layer

[MinimapImageRenderer](../web/rs/map/MinimapImageRenderer.js) tracks the last stroke
to touch each 4 × 4 source sample. A later opaque sprite pixel clears that sample's
owner. This keeps partially covered diagonals, corners and red doors distinct from
red or white sprite pixels. The worker crops after resolving ownership and merges
adjacent full strokes of the same direction and colour.

Each record occupies four bytes. The first two are the tile column and row from
the upper left. The third byte contains the direction (0–3), diagonal (4–5) or
corner (6–9), with bit 4 set for red. The final byte holds the first and last
visible quarters in successive two-bit fields. Values of 16 or more encode a
full run of `value - 14` tiles.

[Widget 1338](../web/widgets/gl/widgetsGl/renderWidgetTree.js) culls squares against
the rotated mask. [MinimapRenderer](../web/widgets/gl/MinimapRenderer.js) uploads
six vertices per record once per visible floor version, draws one batch per visible
square with walls, then restores the widget program. Camera movement and zoom change
uniforms. The mask and the inverse click projection use the existing widget bounds.

[The map worker](../web/render/loader/SdMapDataLoader.js) projects live placements
and bridge flags on all four floors, including the combined 104-tile instance.
Door and scenery edits reuse the installed floor texture when the ordered map-scene
sprites match. If a sprite changes, the visible floor requests a new image and
keeps the old pair during loading. The latest source also feeds late floor and
brightness requests. [OsrsClient](../web/game/OsrsClient.js) retires batches with
their URL on replacement, eviction, instance changes and logout. Ground items,
actors and markers stay in the live overlay pass.

The widget projection and overlay order were checked against TSPS main
[`2632ed02`](https://github.com/RSPSApp/tsps/tree/2632ed0274203ee7eb1268418d760867b4f55bfd/client/widgets/gl).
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
decoding and uploading ready sprites. The widget draws terrain, walls, icons, dots and markers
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
