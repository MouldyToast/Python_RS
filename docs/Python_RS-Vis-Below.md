# WebGL visibility below a tile

## Rendering checkpoint

The revision 243 cache stores flags per source plane. SceneBuilder and the instance
adapter copy them to the square before the worker builds geometry. The path is
`SdMapDataLoader` → `SceneBuffer` → indexed chunks and far LOD → roof filtering.
`SceneLocs` supplies scenery, doors, animations and the raycaster with cull
levels. The terrain picker packs a draw level and a separate height plane.

1. Apply RuneLite's source-plane rule to terrain and scenery during preparation.
2. Carry that grouping through LOD, cutaway masks, HD gap coverage and picking.
3. Expire stale derived squares and verify bridge, instance and mountain cases.

## Intentional deviation from TSPS

[RuneLite GPU SceneUploader](https://github.com/runelite/runelite/blob/188cf9ea33a66a2e47582f8c0ff746c28b57e7a9/runelite-client/src/main/java/net/runelite/client/plugins/gpu/SceneUploader.java#L116-L215)
resolves the source plane by adding the plane-1 bridge bit to the linked
scene level. It tests `TILE_FLAG_VIS_BELOW` (0x8) on **that source plane**.
The tile and its attached scenery belong to draw level zero with no roof ID.
Their original heights and materials stay intact. The bridge still has its
linked ground. An unflagged neighbour keeps its ordinary visibility.

[TSPS FarScene](https://github.com/RSPSApp/tsps/blob/256bf84e3dda158285814fb0b33555cc8e3afcbe/client/render/loader/FarScene.ts#L11-L65)
selects forced ground from plane 1. The ordinary roof limit then hides
some upper mountain surfaces. Python_RS follows RuneLite for this flag.
Movement, collision, minimap rules, player plane, roof preferences and
interaction eligibility remain separate from draw grouping.

## Caching and rendering

Sparse source flags select additional 8×8 chunks during the existing terrain
build. A column shifts once for a bridge. Each physical surface contributes
once, even when several floors are flagged. The source plane still selects
lighting, textures, height sampling and the physical part of the pick record.
An upper surface moved to ground only contributes visible pick faces. Hidden
bridge deck faces retain their existing picking behaviour.

Forced surfaces share chunk bounds with their ground and keep full detail
in the far index stream. Ordinary patches remain eligible for simplification.
HD checks coverage at the original corner heights. Standard WebGL leaves
transparent gaps open. Flagged scenery bypasses roof shape promotion and
does not populate cutaway bits. The existing chunk signature includes the
cull level. Draws, animation tracks and door updates use this metadata.

Derived terrain and completed-square keys use format 57 so older draw groups
cannot be restored. Decoded sources remain at format 11. Roof toggles only
filter prepared ranges. They need no additional worker job or fragment
invalidation. Worker affinity, static world preparation, collision merging,
packed scenery, batching and persistent fragment recovery are unchanged.

## Verification

Compared the terrain from cache 2796 square (36, 48) against Python_RS
`011a5fb9b3995bf8b3bb668df33f2addc7440bf9`. Decoded the square and its eight
neighbours from archive 5 and floor definitions from archive 2 groups 1 and 4.
Used the WebGL terrain loader with all four planes, standard materials and
a player on level 1. For every emitted triangle, checked the source flags
at its tile against the linked level and RuneLite's ground override.

| Terrain result with cutaway off and on | Before | After |
| --- | ---: | ---: |
| Triangles in each build | 13,665 | 13,665 |
| Triangles on flagged tiles | 3,473 | 3,473 |
| Incorrect visibility groups | 1,708 | 0 |
| Visible plane-2 samples at x 2320, 2321, 2322 and 2329 on y 3121 with Hide Roofs | 1/4 | 4/4 |

The WebGL Node suite passed in groups with 516 tests and no skips.
Coverage includes the 32 bridge and flag combinations, ordinary and instance
geometry, terrain picking, roof masks, near and far draws, HD coverage,
cached scenery, animated placements and unchanged fragment reuse.

**Windows in-game check pending.** At (2329, 3121, 1), toggle Hide Roofs
while looking west, then cross the bridge boundary and zoom out. Check that
the ridge stays visible, the nearby transparent ledge remains open, and a
normal building still loses its roof. The replay checks geometry and draw
selection. Frame times and final pixels require separate measurement.
