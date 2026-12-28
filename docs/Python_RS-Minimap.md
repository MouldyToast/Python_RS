# WebGL minimap zoom and wall flicker

**Revision 243, cache 2796.** The zoom rollback restored the renderer and tests from
[37396953](https://github.com/MouldyToast/Python_RS/commit/37396953c2612b90b158bef5eb239b9221538283).
The original zoom controls, floor cache and click handling stay in place. Thin walls can disappear
again at low zoom. The next change should address wall continuity, brightness and scenery detail
together in one reviewed implementation.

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
decoding and uploading ready sprites. The widget draws terrain, icons, dots and markers
in that order, then captures click geometry.

At 1× scale and 4 pixels per tile, all 665 isolated icon crops from the recorded walk and
1,461 from controlled straight and diagonal movement matched the TSPS renderer in Chromium
with SwiftShader. Both renderers can advance by a display pixel when sampling a sprite.
Check real hardware and fractional display scales separately. Keep the
[alignment](../tests/minimap-dot-alignment.test.mjs), [sprite loading](../tests/minimap-icon-warm.test.mjs)
and [WebGL edge](../tests/test_web_minimap_icons.py) tests when changing terrain filtering.

## Reproduce the wall problem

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

## Next implementation

1. Start in [MinimapImageRenderer.drawLoc](../web/rs/map/MinimapImageRenderer.js). Prototype
   marking real wall strokes as they are drawn. Respect sprite overwrites, corners, diagonals,
   bridge flags, neighbouring squares and border cropping. Preserve the original colours.
   [MinimapData](../web/game/worker/MinimapData.js) writes opaque RGB PNGs, so a marker stored
   only in source alpha would be lost. Verify how the marker reaches the GPU before choosing
   its representation. Derive dimensions from the texture for instances.
2. Keep the existing floor request and URL lifetime in [OsrsClient](../web/game/OsrsClient.js)
   and [GameRenderer](../web/game/GameRenderer.js). Reuse one reduced level per resident
   texture. Avoid zoom timers, extra map requests and per-zoom caches. Release derived data
   on replacement, brightness changes, eviction and logout.
3. Limit filtering to minified terrain in [widget 1338](../web/widgets/gl/widgetsGl/renderWidgetTree.js)
   and [MinimapRenderer](../web/widgets/gl/MinimapRenderer.js). Check actual framebuffer scale.
   Restore sampler and draw state before icons, dots and other widgets, including on failure.
   Keep wheel and CS2 zoom, masks, projection and inverse click mapping unchanged.
4. Compare locally before publishing one change with its regression tests. Repeat both
   measurements at quarter steps from 2 through 3.75. Aim for zero gaps, stable full-strength
   walls and unchanged scenery away from walls. Verify RGB parity at 4, 6 and 8. Check
   red and white objects, doors, diagonal walls, seams, instances, floor changes, fractional
   UI scales and high DPI. Exercise rapid zoom reversals, movement, clicks and real travel.
   Repeat the plane-0 route from Lumbridge through (3256, 3222), (3270, 3222), (3302, 3222)
   and (3350, 3222), then return. Measure first use and warmed frames on a hardware GPU.
