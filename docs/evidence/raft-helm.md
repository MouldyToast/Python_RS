# Low-pitch raft helm comparison

**Unresolved.** The external investigation used Python_RS
`e97b342e9728aa77dd2a93e5d019381580108a7c`, TSPS
`f5332eeacfcd48290db03c80527a28994f505de9`, revision 243, GPU 1.13.10
and cache 2796. The renderer was unchanged at the handover commit
`0006e4c04c36dd19472507575802f0d639d5b85e`. The 68 focused tests passed
on the affected build. These controls do not demonstrate the live
symptom or its cause. [Scene 1F](../plans/webgl-scene.md#required-comparisons-by-checkpoint)
owns the decision. See [actor placement](../reference/webgl-actors.md#placement-ordering-and-depth)
for self-occlusion versus scene depth.

## Live reproduction

1. Record the clean build SHA, browser, GPU backend, viewport and render
   scale. Using an isolated account on the unchanged logged-in client,
   board the Port Sarim raft and select **Navigate** through the UI.
   Keep the live target, production shaders, lighting, water, oar, deck
   and surrounding scenery. The earlier isolated view understated the issue.
2. Face the player's chest at maximum sailing zoom and minimum pitch.
   Start fully unequipped. Repeat with **only Torva platebody 26384**
   loaded (male 49450, female 49454, hides slot 6). Match route, kits,
   colours, smoothing, projection and settings. For each look retain
   full-viewport video or timestamped frames from grab through **at least
   two complete rocking loops** and multiple hold loops, including movement.
   Annotate time, affected surface and symptom per look before attributing
   a cause. Crops supplement the full scene.
3. Log zoom, requested and achieved pitch, relaxer, hull heading, movement,
   relative yaw and, where observable, pose and root cycle. Vary yaw slightly.
   Distinguish front of chest, turned chest and hull axis. Check both normal
   and expanded pitch limits with natural timing before locking phases.
   Label matched live RuneLite footage separately from reconstructions.
   If a case remains unclear, check asset readiness, design, timing, camera
   and backend. Report the missing view and settings with the captures.
   A matched owner clip can help resolve it.
4. For adjacent coverage include turn, trim, interruption, release,
   disembark and a second observer. Check all three boats, gloves, boots,
   layered and transparent gear and land controls. Separate player-only
   rendering from contact with helm, deck and scenery. Never use recorded
   orders, substituted roots, equipment exceptions or cycle overrides
   as production fixes.

## Reconstructed comparisons

The earlier diagnostic images in `Python_RS-Low-Pitch-Helm-Investigation.html`
used controlled phases and diagnostic passes. Face colours and depth-only
blockers can hide the reported symptom. The tables below preserve the
observations independently of that external report.

The external reconstruction used idle 13424 (skeletal 44040192, archive
22 group 672 file 0, base 2502), 240 cycles, hold 13341 frame
`floor(cycle / 5) % 12`, four yaws and two pitch limits for two looks.
The same reference supplied each row. A list can differ on invisible faces.

| Diagnostic inputs | Exact lists / 3,840 | Samples with arm vs torso changes | Front Torva hand changes / 240 |
|---|---:|---:|---:|
| Historical browser path | 10 | 757 | 92 |
| Recentered coordinates only, old rocking axes | 58 | 764 | 146 |
| Hull-space motion with large offsets | 311 | 101 | 10 |
| Hull-space motion, compact deck coordinates, browser root | 3,819 | 0 | 1 |
| Same reconstruction with injected-client root | 3,840 | 0 | 0 |

Only the last row used injected roots. It bounds the residual in this
experiment. It gives no live result. Recentring alone improved list counts
while increasing both visible-change counts. Separate visibility from
order by freezing projected geometry and requiring both winning faces
in both lists. Classify culling, silhouette motion and raster rounding
separately.

At normal minimum pitch the following counts record cycles with at least
one changed winning pixel after varying order alone. Each row covers 240
cycles and rows can overlap.

| View and surfaces | Default male | Default male with Torva |
|---|---:|---:|
| Along the raft, hand against torso | 32 | 92 |
| Along the raft, arm against torso | 15 | 0 |
| Facing the chest, arm against torso | 79 | 196 |

The cuff contains hand-slot geometry. Torva replaces slot 4 and suppresses the separate arm kit in slot 6. Its arm geometry is part of the platebody. The remaining hands come from slot 9. At expanded minimum pitch the exact along-raft hand difference disappeared, while the chest-facing angle still showed a strong difference. Distinguish these cases when comparing captures.

Three appearances across all 84 raft grab, hold and trim frames each
matched independently assembled geometry, priorities, bias and posed
vertices. Submitted geometry agreed and equal matrices gave matching
orders. The order changes persisted without the steering model and deck.
A priority-10 bucket tied with the mean for groups 3 and 4 delays that face
during opaque colour. Keep the [original priority rules](../reference/webgl-actors.md#placement-ordering-and-depth).

After sign alignment, reported root coefficient differences across 240
phases were below 1.9e−7 in rotation and 4.3e−6 fine units in translation.
A small change can cross an integer depth boundary. Compare the
[composition and skeletal trace](../reference/webgl-actors.md#deck-transform-and-skeletal-precision)
against the first differing live frame, including any simplification in
the reconstruction.

At yaw 180°, normal minimum, cycle 206 frame 5, compare Torva chest
203–205 against hand 889 and 891. For a numeric check, the browser's `localAt(206)` gives
Y −3.2270898819 before sign conversion, versus +3.227087 reported after
`WorldEntity.applyDrawState` (`sd.at`) in the client reconstruction. Compare in the same units and sign.
These are diagnostic controls. The
browser still has the view-space path. No live fix or visual parity
has been established.

## Controlled replay inputs

| Input | Value |
|---|---|
| Location | Port Sarim fixture, hull fine X/Z (390848, 408768), heading 0, root render origin in tiles (3040, 3168) |
| Deck | World-entity type 1, base (3840, 6456), size 8 × 8 tiles, signed X/Z offsets (−64, −64) fine units |
| Rider | Template tile (3843, 6460), plane 1, facing 0, deck centre (448, 448), rider (448, 576) in local fine X/Z |
| Height | Deck 32 units above water, action lift 8. Native actor translation (448, −40, 576). Positive-up tile input (3.5, 40/128, 4.5) |
| Camera | Hull target +112 fine units, max sailing zoom 896, 974 × 640, scale 2774, distance zoom 320. Use `cameraDistance(pitch, 320)` |
| Orbit | Browser yaw 180°, 360°, 225°, 202.5° in that order. Use `pitchRadians(1024)` then `pitchRadians(1)` per yaw, flat water |
| Raft animation | Idle 13424, skeletal ID 44040192, index 22 group 672 file 0, base 2502, cycles 0–239 |
| Helm | Player 13340 grab, 13341 hold, 13342–13344 trim. Steering model 58197, loc 59555, grab 13335, hold 13336. Representative deck blockers 58216 and 58248 |
| Phase control | For each idle cycle t, use zero-based hold frame `floor(t / 5) % 12`. All 12 authored frames repeat four times. This controlled phase relationship is independent of live start timing |
| Appearance | Default male kits 0, 10, 18, 26, 33, 36, 42. Compare empty equipment and item 26384 alone. Add female Torva, other equipment and colour variants as controls |

The default male source models in ascending occupied slot order are `4=28515, 6=26632, 7=28285, 8=230, 9=176, 10=181, 11=249`. Male Torva substitutes `4=49450` and omits slot 6. Female Torva uses 49454. Default male and male Torva have 258/468 and 508/978 vertices/faces respectively. Check hidden-face gaps before comparing original IDs.

### Diagnostic cases worth retaining

All examples have zero-based indices. The first face is priority 10, the second priority 3. Each value pair gives the special bucket and the groups 3/4 mean. Compare the full lists too.

| Appearance and view | Cycle / frame | Merged faces | Old browser | Client | Old draw indices → client |
|---|---|---|---|---|---|
| Torva wrist, 180° normal | 46 / 9 | 889 vs 203 | 193 / 192 | 193 / 193 | 196,224 → 344,221 |
| Bare wrist, 180° normal | 155 / 7 | 380 vs 21 | 191 / 190 | 190 / 190 | 117,122 → 146,125 |
| Torva shoulder, 225° normal | 156 / 7 | 73 vs 220 | 190 / 191 | 194 / 193 | 380,314 → 208,331 |
| Bare sleeve, 225° normal | 34 / 6 | 101 vs 2 | 185 / 185 | 185 / 184 | 157,146 → 131,147 |
| Torva forearm, 225° expanded | 74 / 2 | 60 vs 281 | 245 / 245 | 243 / 242 | 444,331 → 259,332 |

**Residual case** — Torva, 180°, normal pitch, cycle 206, frame 5. Check chest faces 203–205 against hand faces 889 and 891. These hand faces are slot 9 model 176 faces 56 and 58 with vertex group 22. The compact transform with browser roots left one visible wrist difference among the 21 list mismatches. The fixed-reference OpenGL ES replay changed 56 pixels. The CPU coverage replay at the original browser projection changed 54. Keep those measurements separate.

## Portable reference checksums

The earlier investigation reports these checksums from injected-client and Java GPU diagnostics, compared with the binary face streams. They have not been regenerated for this revision of the documentation. They are a secondary reproduction aid. Rebuild the reference from source and packed cache. No prior scratch paths are required.

- **Root stream** — For each phase, after `WorldEntity.applyDrawState` (`sd.at`) adjusts the translation sign, serialize `Scene.entityAnimationTransform` (`eu.bv`) in `Matrix4f` field order `m0 m1 m2 m4 m5 m6 m8 m9 m10 m12 m13 m14` (original `vp` fields `is oq qp rj la pr np tb ej pg sz qg`). The 12 values describe the three rotation columns and translation, with native positive-down Y and fine units.
- **Matrix stream** — For each camera, concatenate the 240 final model-view matrices, each 16 column-major floats. Use the positive-up browser convention with translation in tiles. Start from the shared parent camera supplied below. Convert to native units with a Y basis flip on both sides and scale camera translation by 128. Compose native centre translation (−448, 0, −448), visible scale 1, native root, identity heading at the parent-relative origin, then camera. Convert back to browser axes and tile translation. Preserve injected operation order.
- **Float encoding** — Use IEEE 754 binary32 little endian. Normalize both signed zeros to positive zero when hashing. No headers, separators or indices. For exact reproduction the parent camera values below were generated by the controlled browser camera, then converted to float32 for the Java reference. Keep this matrix check separate from testing the production camera end to end.
- **Face stream** — For each camera and appearance concatenate 240 records in ascending cycle order. Each record is an unsigned 16-bit little-endian face count followed by that many unsigned 16-bit little-endian original merged face IDs, in opaque draw order. No byte padding, indices into compacted triangles or alpha count. The two benchmark appearances had empty alpha streams. Hash these bytes with SHA-256.

Root SHA-256 for the 240 native samples after `WorldEntity.applyDrawState` (`sd.at`) in ascending cycle order is `8f6670be90ee61d08ac5b129cf60f5b1b5767edcf02c6febb3f9e7ab88affc24`.

At cycle 206 the native root in the field order above is

```text
0.9994154 0.034183275 4.3625213E-4 -0.03418606 0.999334 0.0127536515 0.0 -0.01276111 0.99991846 0.0 3.227087 0.0
```

### Per-view SHA-256 values

| Orbit yaw | Pitch units | Model-view matrix stream | Unequipped face stream | Torva face stream |
|---|---|---|---|---|
| 180° | 1024 | `e58b487234d03547283b46508aa940a34cb28cd712ab696f533131a95ecad05b` | `4df585f6dc87a86df8e6b1c79e2c19330324758bea9e279560e00eb4360859f2` | `c5b693f9d73d99c9b268e837b4ba380f9cbeff0e56da9a9538c0ced4eb05c616` |
| 180° | 1 | `84904e608f0867b4f318bf4a8374b70a0687ca258fb05aeeb8e747aa96958468` | `fb5cfe7b4ef4b840a0bc0fc87761b59d63043bb5034ffad472a091309102ea64` | `bd9ee98184bb13edf9b9fc35aa27fcd61638080436d75bc1183db164153dd978` |
| 360° | 1024 | `ccecebc62a96dd8a084efe1d599ed8e618cef5d1fa1f42dc7325ad0fe9340097` | `11fcc539616c62e0be2a1bfc7751c02f5bc22af3c53d1c90079cfdba7de862e7` | `d9ddffeeabf791de1cf503cc7050ba97cb1ff2a09c949e8578d5552637fccd80` |
| 360° | 1 | `0a30f642c024fd743370b3078d8182ca91808fcc09f7690821aabf7165f9400d` | `811f088f9190a15b640730fecd08cba59c4d2fae4ff8b76237a5bd008757433d` | `cbf36ef240838daf497fdefffd34bd6ed5b856f9f5c2694c4f7d16bd66e979ec` |
| 225° | 1024 | `ec162e096e2d61ad1e4f63c283c3a3b876f7e0b58d84e7b2e9a4f018ee4705fb` | `f36310d9d19fbb402018a8e5c66a392deb0c63d88bbe9125782f0749258f8739` | `76f7de93ccfd698da5b7b6997d3dcbc0131f98d6ad6136eb592a4e00c5d45a49` |
| 225° | 1 | `6c8e38ef9ebc85cf0538aa35951c032fd1105bcda6eeca79ed42e7d8e7518492` | `d19eb43427ff080c3a25078aa365ab6f553e483f568387bceca6b1c8dd27ae27` | `8a07c713004059285a590c0c9d5befc8711a6fd6e7571875f4650c8f1be42c99` |
| 202.5° | 1024 | `20b59ddd970d4e4ec299d3db1f71501a02d5c02ca1e4f0466350163273ee9c0f` | `c6671eb7ca1df48ab7575ff23e4035af8b7f3e7331971ce895e28fed9d79890a` | `52bef21202ba8cfe901e1607a0ec13c4532069b65b9288a365595e3adeaf8e20` |
| 202.5° | 1 | `ae41ba64c2084595f0ffad7c2008b251f5ff8dda7dc10fbb7e486113b76f0239` | `156b33414840d109c14dbc4db8f9f2f64b2a447d1f5f47eb77aa2d73ff485cbb` | `d826445b9234544c1364f4a9e0113719657921841ff8c1bc0ccaec4e95849712` |

### Camera inputs for exact replay

Each row gives yaw in degrees, pitch units and 64 bytes of little-endian float32 hex. Decode the hex as 16 column-major values. These are shared parent camera inputs before any deck transform. Preserve the tiny nonzero components even at 360°.

```text
180 1024 0000803fab2058a4ce7102a500000000000000005e836c3f16efc3be0000000032310d2516efc33e5e836c3f000000000000808cf2f24ebf891b1f410000803f
180 1 0000803fbdc85d9f31310da50000000000000000ffff7f3fdb0fc9b90000000032310d25db0fc939ffff7f3f0000000000000000ffff5fbfc082bb400000803f
360 1024 000080bfab20d824ce71822500000000000000005e836c3f16efc3be0000000032318da516efc3be5e836cbf000000000000008df2f24ebf891b1f410000803f
360 1 000080bfbdc8dd1f31318d250000000000000000ffff7f3fdb0fc9b90000000032318da5db0fc9b9ffff7fbf0000000000000000ffff5fbfc082bb400000803f
225 1024 f304353fd48b8a3e743d273f00000000000000005e836c3f16efc3be00000000f30435bfd48b8a3e743d273f0000000000000000f2f24ebf891b1f410000803f
225 1 f304353f192c8e39f204353f0000000000000000ffff7f3fdb0fc9b900000000f30435bf192c8e39f204353f0000000000000000ffff5fbfc082bb400000803f
202.5 1024 5e836c3f1af6153ef304b53e00000000000000005e836c3f16efc3be0000000015efc3bef404b53e7a825a3f0000000000000000f2f24ebf891b1f410000803f
202.5 1 5e836c3fdae2193914efc33e0000000000000000ffff7f3fdb0fc9b90000000015efc3becbc1b9395d836c3f0000000000000026ffff5fbfc082bb400000803f
```
