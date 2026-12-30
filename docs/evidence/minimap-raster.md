# Minimap raster experiments and software benchmarks

These historical controls use revision 239 replay conventions and later
cache inputs where identified. The [current minimap](../reference/minimap-camera.md)
uses revision 243. View B and the experimental filters are historical
comparators. The [scene plan](../plans/webgl-scene.md#required-comparisons-by-checkpoint)
owns the hardware comparison.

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
informed the raster experiment. The current zoom-enabled sampling path is documented in the current reference.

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

[TSPS snapshot](https://github.com/RSPSApp/tsps/tree/656f598cb085d37ca63be49b697f849ab988b8f7/client/widgets/gl)
uses fixed-resolution terrain. The wall experiments above describe the earlier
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
