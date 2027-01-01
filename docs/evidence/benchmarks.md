# Benchmark controls and interpretation

These examples apply [measurement contract v1](../reference/benchmarks.md)
to existing evidence. They establish how to classify a record. None is
a newly timed F capture, a promoted A, a candidate speedup or a scene
acceptance decision.

## Fixed runtime

The [0A manifest](webgl-controls.md#fixed-inputs) pins revision 243, the
injected client, GPU 1.13.10, cache 2796 and source identities. Its F
commit is `6b8bca7e28efd729df045d7c4552d8cee1153404`, root tree
`21c089d7faf1460ee479b0bc05337aa1110dde78`. Compare against the retry
at `75aa1b2d177d6094c2900ac70033f5705bd0633f` with these read-only checks.

```sh
git diff --name-status 6b8bca7e 75aa1b2d
git rev-parse 6b8bca7e:web 75aa1b2d:web
```

All 17 changed paths are instructions, documentation, tests or tools.
Both web trees are `75f9cc150197320cc7c51dc8eed04fa4c38ae27e`.
This establishes identical tracked production inputs for those endpoints.
The response hooks, driver and collection paths differ. These commits
can test whether a common driver isolates the same production inputs.
There is no original timed F run to compare with the retry. The separate [Instance Stage 3 control](houses-and-instances.md#decision-and-coverage-limits)
remains accepted in its own scope.

## Historical inventory

Use the linked records for original hashes, full revisions, procedures
and limitations. Preserve the original archives separately. The first
three Windows entries below use their recorded analyses. The fourth was
checked against the supplied ZIP.

| Evidence | Eligible use | Exclusion |
|---|---|---|
| [33 Windows visits](webgl-measurements.md#windows-edit-capture) · `scene-0B-20261230-141022.zip` · `7820ddea` | Forced attachment orders, duplicates, interruptions and original focus history | No natural frequency or cross-build estimate |
| [11 Windows visits](webgl-measurements.md#windows-follow-up-results) · `scene-0B-20261230-165146.zip` · `a66af522` | Repeat variation, pose-dependent picks, submitted log heights and controlled fault | No pooling without compatibility checks. Reject old send attribution after loss |
| [Four Windows visits](webgl-measurements.md#windows-reconnect-and-linked-paving-results) · `scene-0B-20261230-200514.zip` · `97809f7c` | Default action, failed same-tab recovery, separate restart and linked paving | Two intended walks chose Attack. Never count as successful walks or idle controls |
| [One Windows retry](#healthy-retry) · `scene-0B-20261230-202600.zip` · `75aa1b2d` | Explicit menu selection on healthy reconnect | No Attack-first overlap, injected loss or comparison pair |
| [Software traces](webgl-measurements.md#evidence-limits-and-decision) · `Python_RS-WebGL-0B-software-traces-5086c1ea.zip` | Event paths and independent loader checks | Incomplete early trace and separate controls. No hardware inference |
| [Linux follow-up](webgl-measurements.md#software-follow-up-results) · `Python_RS-0B-Linux-evidence-fab3f6b2.zip` and [reconnect](webgl-measurements.md#reconnect-and-linked-paving) · `Python_RS-0B-Linux-checks-a66af522.zip` | Functional reproduction, worker and interaction diagnostics | Keep software, forced and live hardware populations separate |
| [Earlier renderer and server work](webgl-measurements.md#historical-evidence), [crowds](webgl-measurements.md#crowded-player-controls) and [map raster](minimap-raster.md#wall-benchmark-on-software-webgl) | Historical controls at their own pins, including sorted players and automatic server workers | Older player output is cost-only. Preserve mixed-zoom tail losses and outstanding [server checks](server-startup.md#outstanding-static-world-checks) |

## Healthy retry

ZIP SHA-256 `b844f6ee3c62b2c70b1ce0775b7c823e82dfbd4a3e3e5e3907169d5788f2a233`.
All 11 members passed ZIP integrity checks. The manifest identifies the
retry SHA above, Windows, GIL off, three browser workers, distance 25,
LOD 23 and a finished run with no built-in flags. Use directory
`01-reconnect-healthy-2732` and the [menu criteria](webgl-measurements.md#healthy-walk-retry).

- In `visit.json`, match `checks.walkMenu` and `checks.retry-walkMenu`
  with the corresponding `walkChoice.row`. Both visible menus show Walk
  here at row 0. The [driver](../../tools/scene_probe.py) checks opcode 23
  through its row selector. Both confirmations were true, two fresh
  `walks` targeted (3222,3218), no NPC option was recorded and the server
  position samples at ticks 49 and 105 were (3222,3218,0).
- Logout succeeded. In `observed.events`, the post-login empty revision
  6 installed at serial 5, frame 7186 and drew at frame 7201. The later
  successful walk supports that interaction only. No evidence establishes
  the earliest possible click or physical presentation.
- Replacement 1187 at revision 2, serial 2 installed at rounded page
  time 30,919 ms and drew at 30,948 ms on frame 3729. The **29 ms** gap
  excludes earlier work. The CDP packet timestamp cannot be subtracted
  from a page timestamp to obtain the contract's decode-to-draw endpoint.
- Group `frame-window.json` by `state` using its `fields` array. The 8,001
  records contain 7,138 draws, 504 held and 359 masked callbacks. The
  largest `spacing`, 3,750.025 ms, spans 359 masked callbacks between
  draws. Retain it in the reconnect journey. It cannot establish steady
  play spacing or a GPU stall.

## Classification checks

| Input or defect | Expected interpretation |
|---|---|
| [Forced orders](webgl-measurements.md#paired-initial-draw-timings) on the same build | Revision 1 installed twice in 16 before cases and once in 12 after cases. Historical before minus after for the three focused 2732 pairs is +537, +675, +582 ms, median +582 ms. This is an order effect under intervention. Do not relabel it B minus A. |
| Original focus loss and later replacements | Preserve both members of affected pairs and the original exclusions. The later five-pair sensitivity analysis is separate. A/A shifted +280 ms and later −420 ms. Neither repeat supplies a universal noise threshold. |
| [Worker-loss visit 09](webgl-measurements.md#worker-loss-and-job-attribution) | All 27 request terminals coexist with seven open jobs and send attribution after termination. Reject the apparent 20 sends and 19 replies as map counts. The independently observed stale revision survives as a functional failure. |
| [Effective distance](webgl-controls.md#probe-coverage-and-blind-spots) | Raw distance 25 alongside 87 historical ordinary grids at 90 is incompatible with an effective 25 comparison. Keep a distinct series even if the preset matches. |
| Missing final trace, overflow or unknown frame presentation | Mark the dependent measurement unknown and the claim inconclusive. Keep independently verified facts. A finished manifest, a PNG or a missing sample cannot supply zero cost or a presentation timestamp. |
| [Reconnect and paving](webgl-measurements.md#windows-reconnect-and-linked-paving-results) | A process restart cannot count as same-tab recovery. Matching meshes for 5249 and 49927 cannot prove identical menus or state. Check identity, actions and lifecycle independently. |
| Synthetic arithmetic check, no capture | For A = 200 ms, B = 170 ms and F = 250 ms, B − A is −30 ms (−15%) and B − F is −80 ms (−32%). One such observation cannot establish improvement. A failed guard remains visible even when both deltas favour B. |

## B1 Linux control

The original schema 1 run used four fresh exports and server processes
with cache 2796. Use the driver in `2f762a3fd072a683ed1aa854f2e19f49fe1b32fe`
for its source comparison. This was a functional test under Chromium 149 with
SwiftShader, Linux, Python 3.12.16 and GIL enabled. The local driver
preview was based on `f15b217dada4589b074439d9f577afe351ee7494`.
Check the individual driver hashes in the manifest against the B1
sources at that revision after normalising CRLF to LF. Keep the raw archive outside Git.

- `benchmark-B1-20261230-210439-942899.zip`
- ZIP SHA-256 `2b619423554f039d315c34070ecea7d2fd8249e0faace99464d0f08e06941bdb`
- Replay stdout SHA-256 `4a460fce68b3bd389610d0fbae4805e99fd6e8969514a9b846d5137d3afb79e1` with LF endings

| Slot | Delivery | Callbacks | Server destination ticks before and after reconnect |
|---|---|---:|---|
| 1 · F | Natural | 1,732 | 54 and 117 |
| 2 · F | Natural | 1,729 | 52 and 115 |
| 3 · Retry | Natural | 1,628 | 53 and 118 |
| 4 · Retry | Forced after attachment | 1,699 | 51 and 115 |

Each clean export verified 14,786 runtime files. Compare `imports`,
`sources` and `environment` in each numbered `capture.json`. The four
import maps matched (2,824 project modules), with 28,623 NPCs and
no players before placement. All 466 raw JavaScript responses matched.
With the collector URL normalised, only the forced visit changed the
served bodies of `/game/OsrsClient.js` and `/scene.js`.

In each `visit.json` both explicit walks selected row 0, opcode 23,
produced one packet each and reached (3222,3218,0). No NPC option
was sent. The target, duplicate, replacement, delete, return and
reconnect samples used serials 1, 1, 2, 3, 4, 5. The worker epoch
advanced from 4 to 5. Reconstruct from the packet bodies, decoded
events, matching install and draw, menu rows, walk ranges and
server samples. These draws cannot establish physical presentation.

All 33 ZIP members passed integrity checks. The [replay command](../../README.md#b1-reproducible-edit-capture)
gave identical summaries in the checkout and in a separate directory
with only the ZIP, `tools/benchmark.py` and `tools/benchmark_evidence.py`
under Python 3.13.5 with `-E -S -B`. Both interpreters ran on one host.

Separate negative controls used an empty cache directory and a single
interrupt during a live browser visit. Both returned nonzero and
preserved readable partial ZIPs. The former left all slots pending.
The latter marked the first interrupted, removed the profile and
export, and released port 8080. [Regression fixtures](../../tests/test_benchmark.py)
also cover changed inputs, callback suppression, unrelated private
files, conflicting source hashes, damaged archives and false walk
confirmations.


## Shared world control

The [current B1 recipe](../reference/benchmarks.md#b1-capture-and-replay)
uses schema 2. The owner reported over two minutes before Edge opened
and stopped the old Windows run after the first recorded visit. The
old log does not isolate the cause. The rework removes four exports
of 14,786 files each and three server preparations. It verifies the
same Git tree digest for both pins and the running checkout.

The Windows symptom motivated a Linux comparison, with the same
Chromium 149, SwiftShader, cache 2796 and Python 3.12.16 (GIL on).
From launching each command, poll its temporary profile for
`DevToolsActivePort` every 25 ms. This detects the debugging endpoint,
not a visible or playable frame. The two `scene_probe --only healthy`
controls reached it at 27.34 and 24.69 s. The first immediate restart
exposed a port preflight failure on Linux. A local connection in
TIME_WAIT reproduced it. A new listener could bind while a plain
socket could not. Check using the server's listener semantics and
still reject an active server.

After that fix the shared-world preview reached the first endpoint at
29.04 s. The four visits completed both walks but the run was flagged.
In `benchmark-B1-20261230-215334-181521.zip` (development capture,
SHA-256 `014cc1c86908da8a92d7ea7d7a6b867720ba113a9a35827cd5d40dbed58160fd`),
compare the routes under `sources` in each `capture.json`. Only visits
1 and 4 loaded `MusicWorkletProcessor.js`. The 466 common source hashes
matched. [Title entry](../../web/game/OsrsClient.js) schedules a 100 ms
timer, so submission timing can change which modules load. Keep this
preference-uncontrolled run separate. The [driver](../../tools/scene_browser.py)
now sets the existing title mute preference for B1 only and observes
the button at each login. Route variation still fails replay.

### Controlled title setting

Local driver preview based on `2f762a3fd072a683ed1aa854f2e19f49fe1b32fe`.
The manifest's LF-normalised driver hashes matched the revised sources.
Use the [offline reader](../../tools/benchmark_evidence.py) and compare
against the [schema 1 control](#b1-linux-control) by delivery mode.

- `benchmark-B1-20261230-215845-605127.zip`
- ZIP SHA-256 `403ac1e565c6fb2dea6ca69f0b12abee8d98852efaaf355fc8307e04dbd28d04`
- Replay stdout SHA-256 `e75867bc3ea172af40be4c1803a9ec7d38d7a8887c2d7a4fbeb09815ba352ed6` with LF endings

| Slot | World ticks | Browser connection (ms) | Callback count | Destination ticks |
|---|---|---:|---:|---|
| 1 · Natural | 0–118 | 109.8 | 1,750 | 54 and 117 |
| 2 · Natural | 118–233 | 102.1 | 1,720 | 168 and 232 |
| 3 · Natural | 233–348 | 103.0 | 1,717 | 284 and 347 |
| 4 · Forced | 348–462 | 102.1 | 1,725 | 397 and 461 |

Preflight took 332.4 ms and the world was ready at 31,168.2 ms
including preflight. The external port-file observation was 31.63 s
from launch. From each previous flushed `Recorded` message the next
endpoint appeared after 303, 305 and 285 ms respectively. No previous
profile remained at any subsequent launch. Total time through the ZIP
message was 308.9 s. Startup varied across runs and the first launch
was slower than the scene controls here. These single-run diagnostics
cannot establish a Windows speedup or a game performance result.

All four visits recorded 28,623 NPCs, no starting player, zero static
collision, the expected final deletion and the same 2,826 project imports.
The 466 original and served JavaScript hashes matched schema 1 for each
delivery mode. All eight title checks were muted. Each visit reproduced
the serials and worker rebound above. In `2/visit.json`, Attack on NPC
3108 headed the menu. The driver selected Walk here at row 3, opcode
23. No NPC option was sent and both walks reached (3222,3218,0).

All 33 members passed integrity checks and all 16 stills decoded at
1000 × 640. Replay matched under Python 3.12.16 and isolated 3.13.5 on
one Linux machine. The original schema 1 ZIP retained its summary digest.
Separate empty-cache and live interruption checks produced nonzero,
replayable partial results and released the profile, server and port.

## Accepted Windows B1 control

The owner accepted B1 on 31 December 2026. Retain
`benchmark-B1-20261231-070544-201903.zip` outside Git, SHA-256
`4b39c6d8376c9bed2190062da2ec3351af58aaf53092b6b00cb8385a4149b097`.
At driver `c13659234fb26710c411c9e9e6feecce244a1328` all 16 LF-normalised
driver hashes matched. The [replay](../../README.md#b1-reproducible-edit-capture)
on Linux with Python 3.12.16 and isolated 3.13.5 gave identical LF stdout
SHA-256 `9461e2159eaabf499d8e5402efd7fa561f265862b8e3ae910ca386d2d347aea8`.
All 33 members passed integrity checks and all 16 stills decoded at 1000×640.

| Slot | World ticks | DevTools ms | Callbacks | Walk destination ticks |
|---|---|---:|---:|---|
| F natural | 0–114 | 422.2 | 8,070 | 57 and 113 |
| F natural | 114–221 | 416.1 | 8,077 | 164 and 220 |
| Retry natural | 221–335 | 363.7 | 8,051 | 278 and 334 |
| Retry forced after | 335–441 | 568.5 | 7,926 | 384 and 440 |

Windows 11 build 26300, Edge on RTX 3060 Ti D3D11 driver 32.0.16.2147,
Python 3.15.2 GIL off, four automatic world workers, two asset workers
and three browser workers. Distance/LOD 25/23. The four focused visits
agreed on the 2,826 imports, 466 original routes and served hashes by
delivery, empty fixture and final deletion. All eight explicit row-zero
walks reached the tile. Each reconnect advanced the pool epoch 4 → 5.
No flags, recorded loss or open jobs across 32,124 callbacks and 155
request terminals. See the [shared world control](#shared-world-control)
for separate failure and cleanup checks.

Preflight took 1,677.2 ms. World readiness at 100,292.1 ms includes
preflight. The longer wait precedes browser launch, unlike the subsequent
364–569 ms connections. Neither the interrupted export nor Linux startup
isolates a Windows cause. This functional acceptance establishes neither
a startup improvement nor a timed F baseline.

## B2 controls

### Scope and independent checks

The [screen](../reference/benchmarks.md#b2-control-screen) uses the fixed
production tree above. In the Python browser path
[the scheduler](../../web/game/render/Renderer.js) returns after
[frame work](../../web/render/render/frame/render.js) that can install queued
products after the draw. The serial at return can therefore refer to
different work. Capture it inside the draw and use the later scheduler
return only for time. The [reference inputs](webgl-controls.md#fixed-inputs)
and TSPS main `60fd454a095ed9ae09413db4b5a00aef61b94c47`, client tree
`99463f06f24ba5a615402bfe8e41f009faa0857c`, were checked separately.
TSPS `client/render/render/frame/render.ts` separates composition and
post-present work. Neither browser return establishes physical display.
No production caller or scene checkpoint changed.

The [arithmetic controls](../../tests/test_benchmark_analysis.py)
reproduce the forced changes +537, +675 and +582 ms with inclusive IQR
69 ms and median relative change 18.96%. The constructed decode at
13,502 ms to return at 14,002 ms gives 500 ms, then 535 ms with a known
35 ms delay. A negative lower wire bound suppresses the interval. A
faster synthetic median (5 → 4 ms) with p99 rising 5 → 25 ms fails the
5 ms example tail guard. These fixture limits have no hardware standing.
The decision checks also cover a cumulative F breach, incorrect output,
ties, missing calibration and insufficient samples. A simulated complete
schedule balances each order three times, gives no unchanged win and
rejects pooling repeated, incompatible, partial or preview evidence.

Both B1 ZIPs retained their original LF replay digests on Linux under
Python 3.12.16 and isolated 3.13.5. Checked the accepted Windows natural
visits against the exact replacement state and four scenery digests.
Across the four Windows traces the B2 job reader matched 870, 844,
831 and 815 sends to replies, with 155 parent terminals including three
aborts. The first three rounded handler-to-eligible spans were 518, 524
and 546 ms. The fourth visit had forced delivery. B1 lacks the precise
decoder and scheduler markers. No backdating.

### Linux development controls

Under Linux Chromium 149 SwiftShader, Python 3.12.16 and cache 2796,
a development run stopped deliberately at the start of slot 9. The
original preview ZIP `benchmark-B2-20261231-073555-244783.zip`
(SHA-256 `3b1abb4fd8a2645d617b9b271a9379f6117703485f2cdda98bbc13384b40fe41`)
is a pre-release diagnostic. Read its raw members separately from the
final request. Both orders were exercised. Neither block qualified.

- Slot 2 had no replacement pick point. Retain this observation even
  though the mesh and walks agreed. Do not infer the cause.
- Slot 7 recorded a first walk range [0,0] with a true confirmation.
  The next CDP read drained the pending event. The
  [regression test](../../tests/test_scene_probe.py) reproduced this
  contradiction. The shared [walk check](../../tools/scene_probe.py)
  now takes both values after that read without an extra wait.
- Independently matching full source sequences and worker tuples in
  slots 4 and 5 gave 4,447 and 4,420 events, 1,669 and 1,630 callbacks,
  912 and 908 sends with matching replies and 38 terminals each. Slot 5
  included a failed late map reply on job 718 after parent 717 aborted.
  Preserve both outcomes. Neither a dropped event nor an active failure
  is interchangeable with this case.
- Separate mutations of copies of the raw slot 4 records detected missing
  events, distance 90, missing drain, sequence and batch faults, open
  hold and job, changed frame time, wrong reply owner, reordered scenery
  hashes, wrong walk, forced delivery, wrong opcode, altered installation
  serial and changed worker epoch. The original archive stayed unchanged.

### Replayable Linux interruption

With the range fix in place a fresh, deliberately partial run recorded
one X F B D block. The original `benchmark-B2-20261231-074426-401797.zip`
is retained outside Git. SHA-256
`e2217851922a0e0554c6ea45c5bb5a85bc5044d07ee8513e541f81452ef166a9`.
The preview used the checkout at
`3d3a377ecedd3518011f49346f52fad68a39c6cb` with the 19 driver
hashes in its manifest. On Linux, normal 3.12.16 and isolated 3.13.5
both reproduced the report, LF stdout SHA-256
`3cf3a8bcd8391d5d03b436f7921c1bcbdf3ead8445aaf755204c71c320fa32a9`.
All 18 archive members passed integrity checks. Each of the four
completed visits passed both explicit walks and reconnect. Interruption
during visit 5 produced status 1, retained all slots, excluded blocks
2–6 and gave no fixed candidate. Comparison refused the partial screen.

| Slot | Task ms/s | Settled heap bytes | Decode ms | Render return ms | Proxy ms | Settled p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| 1 X | 196.7061 | 88,209,816 | — | — | — | — |
| 2 F | 193.5287 | 84,169,980 | 29,927.750 | 30,557.480 | 629.730 | 116.665 |
| 3 B | 219.0066 | 87,592,192 | 29,864.240 | 30,641.580 | 777.340 | 99.995 |
| 4 D | 210.9828 | 100,104,644 | 31,746.225 | 32,603.090 | 856.865 | 133.330 |

Recalculated independently from each `visit.json`. In slot 2 subtract
`timing.decodes[2][0]` from column 3 of the first row with column 5
equal to the replacement serial (zero-based). The 191 within-window
gaps give rank 190. All three wire bounds straddled zero and were
withheld. Slot 4 had 4,132 ordered source events in 322 batches,
1,487 callbacks, 842 matched worker sends and 38 request terminals.
The additional detailed observer coincided with +79.525 ms proxy,
+12,512,452 heap bytes and −8.024 task ms/s against B. Minimum versus
external task cost shifted −3.177 ms/s. The unchanged B − F proxy
itself moved +147.610 ms. One software block cannot bound overhead,
demonstrate a regression or support an improvement. Keep the
[Windows calibration](#windows-b2-calibration) separate.

### Windows B2 calibration

The 31 December 2026 Edge capture used driver
`a9aaec37e6ecb4bade0e231452fafa46757fecb5` and the unchanged
[schema 3 control](../reference/benchmarks.md#b2-control-screen).
Keep `benchmark-B2-20261231-102628-845685.zip` outside Git, SHA-256
`7f127f3dac4aa9d5c56cacd25ce5c268282891ada0b07a6dcefed4385823511d`.
All 19 driver hashes matched. All 80 ZIP members passed integrity checks.
Linux replay with Python 3.12.16 reproduced the report, including its
incomplete status. All 24 visits recorded both walks as confirmed.

In visits 14 and 15, `observed.focusLog` records 1.964 s and 0.928 s
without focus between the return and reconnect checks. The owner reported
clicking elsewhere. Retain all four visits in excluded block 4. The five
remaining blocks in this single world give a median unchanged B − F
`proxyMs` of −3.71 ms, range −23.30 to +33.36 ms. This is descriptive
variation. The primary endpoint remains unknown and the run is ineligible
for fixed selection. Preserve the original exclusions on replay.

- The manifest records 102.36 s to world readiness including preflight.
  Summing visit `elapsedMs` gives 25 min 10 s more. Across all visits,
  `checks.deleted.t` to `checks.travel-view.t` accounts for 6 min 24 s.
  The median from `travel-away` to the revision 4 draw was 982 ms.
  This interval includes the return request and lacks proof of interaction
  readiness. It cannot set a safe timeout.
- For F, B and D in each retained block, take the largest consecutive
  draw timestamp gap in `timing.rows`. All 15 fell between `travel-view`
  and `retry`. Keep these reconnect gaps in journey totals and report
  settled spacing separately.

## B2A controls

The [mode tests](../../tests/test_benchmark_modes.py) drive the live group
loop and offline reader with constructed visit outcomes. Check plan drift,
both orders, incompatible worlds, scheduled breaks, brief and repeated
focus loss, interruption during a break or retry, coincident wrong output
and exhaustion. The [edit fixture](../../tests/test_benchmark.py) requires
the first explicit walk, edit packets and deletion publication without a
second login. Keep the original [B2 controls](#b2-controls) for the full
journey and observer checks.

Development checks used Linux, Chromium 149 SwiftShader, Python 3.12.16
and cache 2796 on the unchanged production tree. These local driver
previews exercise the harness. They establish no Windows timing or fixed
baseline. Preserve the original Windows exclusions above.

- An edit Quick pair took 75.28 s after 26.49 s of setup. Both visits
  recorded one row-zero walk, serials 1, 1, 2, 3 and the expected reset.
  These are first-attempt costs including the fixed waits.
- The [controlled B1](#controlled-title-setting) and [interrupted B2](#replayable-linux-interruption)
  ZIPs retained their recorded LF replay digests. Schema 1 is covered by
  the per-process fixtures. Keep the 24-visit schema 3 command separate.
- A separate journey preview injected a blur and focus event after the
  settled check in the first F visit. This tests event handling on a
  headless browser, not a physical Windows focus change. The driver
  paused for 1.051 s, excluded that attempt and repeated F then B. All
  three visits completed two walks. In slot 3 the replacement point was
  null and the menu absent, as also seen in the [earlier preview](#linux-development-controls).
  Replay retained the failure, gave no matched pair and returned status 1.
  No further retry. The cause is unknown. ZIP SHA-256
  `c5131cf666432ffa3226626502c4a9f087b71f197e0bf33c14f128e5ba3191d3`.
  Isolated Python 3.12.16 and 3.13.5 agreed on this report and both
  historical replays.
- Mutating copies of that first, focus-affected visit to add a page error,
  masked deletion, missing walk, missing callback, changed mesh, scene
  failure, wrong distance, wrong replacement or absent menu stopped the
  group in each case. The reader refused subsequent attempts after any
  such failure.
- In a separate edit Calibration preview, interrupting the scheduled
  break before block 2 returned status 1, freed port 8080 and removed
  the temporary directory. Replay retained the complete X F B D block
  with no flags. The detailed trace reconciled 499 sends and replies
  and 12 request terminals, including one abort. The remaining five
  blocks were excluded. ZIP SHA-256
  `85d06d0750305f10e9e1327bdc4f6c1960950ce885829b791afa752e2f2b65df`.
  Both isolated interpreters reproduced the partial report.

## Accepted Windows B2A Quick

The owner accepted B2A on 31 December 2026 after the
[Windows Quick check](../../README.md#b2a-windows-quick-check).
The [schema 4](../reference/benchmarks.md#b2a-modes) edit run used driver
`24cacc003ab640d34df322d530bde60c912e2e0e` with no local changes.
Keep the original ZIP outside Git.

- `benchmark-B2A-20261231-162202-275422.zip`
- ZIP SHA-256 `6d9b4b38ec2e9d74921e79b5c4edf31ad43cc4bf2eb84baa101a32ea12e95aa9`
- Replay stdout SHA-256 with LF endings `bc084e133599a5c49386cf53f43180d946b3b92df9033ec71821384270dc969a`

All eight ZIP members passed integrity checks. The seven listed payload
hashes and all 20 driver hashes matched. Both references and the checkout
shared the same 14,786 production files. Linux replay with Python 3.12.16
and 3.13.5 using `-E -S -B -m tools.benchmark replay` reproduced the
archived report exactly and returned zero.

Windows 11 build 26300, Edge 159.0.4402.78, RTX 3060 Ti D3D11 driver
32.0.16.2147, Python 3.15.2 free-threaded with GIL off, cache 2796 and
four automatic world workers. One shared world, two fresh profiles,
minimal observation, natural delivery, one valid pair on the first attempt.
No flags, focus loss, pauses, retries or exclusions.

| Arm | Visit (s) | World ticks | Destination tick | Callbacks | Settled p99 gap (ms) | Replacement proxy (ms) |
|---|---:|---|---:|---:|---:|---:|
| F = A | 42.5020 | 0–71 | 57 | 4,449 | 7.075 | 486.575 |
| B | 36.7907 | 71–132 | 120 | 4,387 | 7.060 | 506.390 |

Both visits selected Walk here at row 0, opcode 23. Each sent one fresh
walk, reached (3222,3218,0) and sent no NPC option. The target, duplicate,
replacement and deletion used serials 1, 1, 2, 3. Both replacement menus
included Examine 1187. Both deletion draws showed an empty tile. Each
visit ended with no players, zero static collision and the exact 1187
deletion marker. The second visit started with the slot empty.

The 3 s early and 10 s settled windows were intact. Each settled window
contained 1,440 draws and 1,439 gaps. Recompute p99 from consecutive draw
timestamps in `timing.rows` inside the window starting at `checks.early.t`.
Subtract `timing.decodes[2][0]` from column 3 of the first row whose
column 5 matches the replacement serial (zero-based) for the proxy.

World readiness took 101.2612 s including 2.2629 s of preflight. Quick
took 79.3871 s after setup, including 79.2927 s of visits. This met the
1–2 minute target once. The capture cannot attribute setup cost. Quick
omitted travel, reconnect, the second walk and worker rebound. Physical
Windows focus recovery was untested. Keep the separate [recovery checks](#b2a-controls)
and Linux menu failure on record. This unchanged pair is ineligible
for pooling or fixed selection. The primary endpoint remains unknown
and the performance conclusion is inconclusive. B2 stays open.

The two terminal messages about `__firstlineno__` reproduced with Python
3.13.5 and the same dump symbols. Python 3.12.16 reported neither.
[refs.verify](../../api/config/refs.py) treats integer class metadata as
an interface and client script name. These messages did not identify a
missing game symbol or invalidate the pair.

## B2B readiness controls

Linux, Chromium 149.0.7827.0 with SwiftShader, 9 logical CPUs, Python
3.12.16 with GIL enabled, automatic sequential world preparation, two
asset workers, three browser workers and cache 2796. Both Quick journey
runs started at checkout `48f003301cf1f74b8690a249797e5dc61d77e198`.
The first used the unmodified B2A driver. The second used the schema 5
development driver identified by the manifest hashes. Same production
tree, separate clean worlds, fresh profiles, F then B in each. Run
`python -m tools.benchmark run quick --historical --workload journey` for the fixed
control and append `--ready` for [B2B](../reference/benchmarks.md#b2b-readiness).

| Wall seconds | Fixed | Readiness | Difference |
|---|---:|---:|---:|
| Setup including preflight | 23.0080 | 23.5531 | +0.5451 |
| F visit | 63.7449 | 62.2633 | −1.4816 |
| B visit | 63.6533 | 60.2611 | −3.3922 |
| Pair after setup | 127.4289 | 122.5472 | −4.8817 |
| Deletion through return, both visits combined | 32.0240 | 26.0778 | −5.9462 |

Travel is a subset of visit time. Sum `checks.travel-view.t − checks.deleted.t`
from both raw visits. The 18.6% reduction there coincided with 3.8% less
post-setup time. These are individual observations of driver cost in one
order. No Windows projection, performance verdict, primary endpoint or
fixed selection. Other parts of the visits varied.

- B2B away waits were 8.144 and 8.357 s. Return waits were 4.780 and
  4.782 s. Each includes at least three continuous seconds on the verified
  view. First walks took 3.660 and 3.791 s, second walks 3.497 and
  3.065 s. A correct wait can exceed the old 3.6 or 8 s. All six menu
  waits were 351–413 ms including dispatch. Keep the separate pointer
  dwell, duplicate observation, late edit checks and 3/10 s windows.
- All four visits had serials 1, 1, 2, 3, 4, 5, two explicit row-zero
  walks, no NPC action, Examine 1187, pool epochs 4 → 5 and a clean
  fixture reset. No exposed 2732 point. No flags, retries or exclusions.
  World destination ticks for the two walks were 49/106 and 156/211
  fixed, then 51/103 and 153/203 with readiness.
- The [regression tests](../../tests/test_benchmark_ready.py) exercise
  a held callback, delayed wire and server, absent, wrong and stale
  signals, interrupted setup and changing menu, grid, camera, interaction,
  mask and mesh state. On copies of each B2B visit, replay checks rejected
  13 mutations separately. Remove or reorder a wait, reuse a frame,
  shorten travel, substitute an old revision, grid, serial, click, login,
  frame boundary or tick range, or change the click point or server plane.
  [Group tests](../../tests/test_benchmark_modes.py) retain focus-only
  retries and stop on coincident failure.
- The initial Linux launch with an unusable system Chromium stopped
  before recording a visit. It left a partial B2A ZIP. Both timed controls
  above used the project's Chromium fallback. Keep the partial separate.

Both timed ZIPs contain eight members and pass integrity and replay
checks. Under Python 3.12.16 and 3.13.5 with `-E -S -B`, LF stdout agreed.
The [controlled B1](#controlled-title-setting), [interrupted B2](#replayable-linux-interruption)
and [accepted Windows B2A](#accepted-windows-b2a-quick) archives retained
their recorded stdout digests and exit statuses 0, 1 and 0. Keep the
[Windows B2 exclusion](#windows-b2-calibration) intact. No rerun of that
calibration.

| Linux ZIP outside Git | SHA-256 |
|---|---|
| `benchmark-B2A-20261231-163824-955201.zip` | `91d1840eb1d4f8ff31a8e29e1a70c0b93fc8f040be3d947c4c34015e4770aa1b` |
| `benchmark-B2B-20261231-164546-703285.zip` | `e188ed561cd92f05c035d5c21f5910995c698a0fe4046ac6997d0bdad83415b6` |

### B2B failure and interruption controls

- A separate Linux edit run exercised the four observers in order.
  X, F and B passed. Detailed D had no exposed replacement 1187 point
  and no Examine entry. The runner stopped after four visits with exit
  status 1, zero valid blocks and no retry. The cause of the missing
  point is unresolved. No alternative target or second pick was used.
  The pre-release reader reported an incomplete wait sequence first.
  Rechecking the original hashed members with the revised reader keeps
  the two specific failures and detailed coverage (560 sends and replies,
  12 terminals including one abort). The original partial report remains
  paired with its development reader. The revised reader rejects a report
  mismatch. Both timed Quick journeys still replay.
- Interrupting a separate Quick edit during title cadence produced
  a partial ZIP with zero recorded visits, no valid block, exit status 1
  and identical replay output under both Python versions. Verified
  profile and temporary world removal, then reacquired the lock and
  port 8080. Neither partial is a timing control.

| Linux ZIP outside Git | SHA-256 |
|---|---|
| `benchmark-B2B-20261231-165002-242727.zip` | `39ed4f01cf00935f06723cff3a47cb382d09e8d1268804d707d558c29e6a31e0` |
| `benchmark-B2B-20261231-165939-448413.zip` | `5968d3204d0257f26fb3a06802e4fceaf459f1f4f81616038af6cdae1f864d89` |

### Parsed data investigation

In the B2B journey manifest, `setupMs` includes 0.303 s preflight,
0.050 s server import, 0.095 s temporary key, 15.134 s static preparation,
1.200 s dump parsing, 1.365 s entity definitions, 1.798 s NPC and object
decoding plus spawns, 2.052 s plugin scan, binding and startup, and
1.556 s other setup. Rounded values. Static preparation dominated this
Linux run. Windows used four workers and a different interpreter and
filesystem. Its 101.26 s total alone cannot identify a cause.

[The loader](../../api/parsers/dumps_loader.py) ordinarily uses a newest
mtime fingerprint and reads a pickle before checking freshness. This
cannot establish benchmark input identity. For a development experiment
only, bypass both owner cache methods under the browser lock with the
benchmark GC threshold. Compare a full parse with restoring all
`_CACHE_FIELDS` from an isolated temporary protocol-5 snapshot. Keep the
trusted digest in the creating process and check the exact bytes before
deserialisation. Never load an owner or archive pickle.

- Clean parses took 0.933, 1.077 and 0.736 s. Rehashing a prelisted
  11,343 source paths and contents plus verified restore took 0.661,
  0.603 and 0.817 s. The snapshot occupied 27,559,860 bytes.
- Repeat with a fresh file enumeration on each access. Bind the runtime
  and packed cache pins, interpreter version, field list and ordered
  relative names and SHA-256 contents of `script/*.cs2`, `interface/*.if3`,
  `symbols/*.sym` and `config/dump.*`. Verify before and after building.
  Build took 2.128 s. Hits took 0.666, 0.606 and 0.707 s. A missing
  source identity entry, truncated payload and absent snapshot each
  fell back to a fresh parse (1.559, 1.480 and 1.306 s respectively).
  Compare every field with the clean loader, verify component aliases,
  mutate a restored index and check the original and next load remain
  isolated. The temporary directory was removed.
- Median savings of about 0.27 s on hits are small against the extra
  initial work. A cross-process cache would also need a trustworthy
  independent digest. Keep clean parsing in every recipe. No persistent
  reuse, production changes or dependency additions.

## Working checkout

**1 January 2027.** The unchanged control rejected
`3128107f3f964b420807d4153caac09f45c6c1fa` before setup. The Welcome
changes touched runtime inputs after B2B. Both historical pins match
the fixed runtime and remain protected. The [current workflow](../../README.md#benchmark-your-current-code)
records the working content instead.

Two [schema 6](../reference/benchmarks.md#working-comparisons) Quick edit
runs used Chromium 149 SwiftShader, Linux, Python 3.12.16, cache 2796,
the same commit and development driver and separate worlds. Run
`python -m tools.benchmark run quick`, append a temporary comment to
`web/scene.js`, save and repeat the command. Both launches counted 14,786
files. Both visits per launch passed with serials 1, 1, 2, 3, explicit
row-zero walk, no flags or retries and a reset fixture. Checked the
served source hash against the changed bytes on both visits. The script
restored the original bytes afterwards. No branch or commit changed.

| Measurement | Original files | Uncommitted comment |
|---|---:|---:|
| Working SHA-256 prefix | `a8d4c1074fdd` | `88746939741b` |
| World ready including preflight (s) | 27.46 | 28.05 |
| Two visits after setup (s) | 74.98 | 76.58 |
| Median decode to render return (ms) | 1000.63 | 1003.39 |
| Median settled draw gap p99 (ms) | 133.33 | 150.00 |

The second run selected the first ZIP automatically. Replaying both
archives and comparing them offline reproduced every displayed delta.
An independent check recomputed absolute and relative changes. Even a
comment-only edit showed substantial timing variation. These numbers
test the workflow and cannot establish a performance change.

| Linux Quick edit ZIP outside Git | SHA-256 |
|---|---|
| `benchmark-work-quick-edit-20270101-163713-947631.zip` | `8dd7f89590e04f9c1fee512ed453a8c190f3623785057a6b81aef89f035bb329` |
| `benchmark-work-quick-edit-20270101-163900-193081.zip` | `9d8f077c23e05f645c7b8af4b203371543c4b4275de93d3dcb65fee5c1314117` |

A separate `quick --workload journey --ready` on the restored working
files verified the original command on the post-Welcome game. It took
28.47 s to world readiness and 123.89 s for the pair. Each visit had
two row-zero walks, serials 1, 1, 2, 3, 4, 5 and worker epoch 4 → 5,
with no flags or retries. The final driver matched all 22 recorded
driver hashes. The digest of `benchmark-work-quick-journey-20270101-164100-599420.zip`
is `47e90a8069e683627ffc6f438eaaf18ee5d70a48d10946a5089d5e80335cd467`.

An earlier Linux attempt timed out after the first checkpoint. The
cause is unknown. The partial ZIP replays as incomplete and was skipped
with a message. Neither the timeout nor a failed visit was treated as
a timing sample. The [regression tests](../../tests/test_benchmark_working.py)
cover working bytes versus index state, deletion and addition, drift
during capture, missing and invalid baselines, duplicate inputs, focus
exclusion and incompatible conditions. Isolated Python 3.12 and 3.13
replays agreed. The [Windows B2A archive](#accepted-windows-b2a-quick)
retained its original replay digest.

## Accepted Windows B2B Quick

The owner accepted B2B on 1 January 2027 after one [Windows Quick
journey](../../README.md#b2b-windows-readiness-check) on working files.
Keep the ZIP outside Git. The original command used schema 6 on
`4122c5b60e3ea92370a4e11484531a012015d6d3` with local game changes.
The 14,786-file SHA-256 matched at both boundaries. The ZIP records
the fingerprint and omits the contents of local edits.

- `benchmark-work-quick-journey-20270101-201555-869744.zip`
- ZIP SHA-256 `1e274e9ca7d3d7940e078a32b9a443e0861815499f321e9bed7dad2e625152be`
- Working SHA-256 `6faf9cf3a500e64976680db551969275f7ca3cf3977b5ed81a210c61edf2d6e6`
- Replay stdout SHA-256 with LF endings `751203c5f947ef24caf4c2a04b1bb26ec7b5c6fe61ab0b4340925806828c2182`

All eight CRCs and seven payload hashes passed. All 22 driver hashes
matched HEAD and the published working driver at `1c920303`. Each
visit's 466 normalised browser sources matched the recorded checkout.
The 25 packed cache files from OpenRS2 2796 reproduced the cache pin.
Linux Python 3.12.16 and 3.13.5 with `-E -S -B -m tools.benchmark replay`
both reproduced the saved report exactly and exited zero.

Windows 11, Edge 159.0.4402.78, RTX 3060 Ti, Python 3.15.2 free-threaded
with GIL off and four automatic world workers. One shared world, one
valid pair, no flags, pauses, retries, exclusions or focus loss. Physical
focus recovery remains untested. No previous result, baseline selection
or performance verdict. The [calibration exclusion](#windows-b2-calibration)
still applies.

| Visit | Duration (s) | Walks (s) | Deletion to return (s) | Settled p99 gap (ms) | Replacement proxy (ms) |
|---|---:|---|---:|---:|---:|
| 1 | 58.7505 | 3.728 / 3.617 | 10.939 | 7.075 | 571.065 |
| 2 | 57.5407 | 3.717 / 3.174 | 10.292 | 7.085 | 568.245 |

Both visits selected row zero twice, reached (3222,3218,0) without an
NPC option, showed Examine 1187, deleted correctly, reconnected and
rebound workers from epoch 4 to 5. Both fixtures reset. All 16 waits
met their stability checks. Each travel stop held for at least 3.012 s.
Subtract `checks.deleted.t` from `checks.travel-view.t` for the table.
The mean was 10.616 s against 16 s of fixed waits. Three walks needed
more than the old 3.6 s. The 3 s early and 10 s settled windows remained
intact. Each settled window had 1,440 draws. The largest gaps of 4.028
and 3.750 s occurred during reconnect.

World readiness took 123.6215 s, including 104.1876 s preflight. The other
19.4339 s included 8.5942 s static world, 2.4814 s parsing and 2.4901 s
plugin imports and binding. The journey took 116.4128 s after setup.
[B2A](#accepted-windows-b2a-quick) recorded 2.2629 s preflight within
101.2612 s setup under a different recipe. Neither archive splits
preflight further. The difference cannot establish a cause.

## Working preflight

The [accepted Windows journey](#accepted-windows-b2b-quick) measured
104.1876 s inside preflight. Saved result lookup precedes that interval.
World setup, visits, the final checkout verification and archiving follow
it. As a rough cross-check, creation at 20:15:55.870 local plus setup
and visit time reaches 20:19:55.905. ZIP entries are stamped 20:19:58.
With a stable clock and two-second ZIP timestamp resolution, this leaves
only a few seconds for all remaining work through packing, including
a second read of the working files. The stamps cannot isolate any step.
The initial slowdown did not appear to repeat in full at the other
boundary. Its cause is unknown.

### Matched Linux checks

Linux, Python 3.12.16, Chromium 149, packed cache 2796. Compare
[the accepted runner](https://github.com/MouldyToast/Python_RS/blob/4122c5b60e3ea92370a4e11484531a012015d6d3/tools/benchmark.py)
and [the current runner](../../tools/benchmark.py) in one interpreter.
Export the earlier module outside Git with `git show 4122c5b6:tools/benchmark.py`,
point its `ROOT` at the same checkout and configure a working Quick journey
for each call. Time `preflight`, then the final working scan, HEAD and
driver checks immediately, without capture. Warm each once then alternate
order for nine pairs, accepted first in odd pairs. Both read the same
driver files from disk. Compare the entire source map, cache and driver
identities, working digest, local-change status, count and schedule on
every pass. All matched. Linux working SHA-256 over 14,786 files was
`a0aaa2336c3bf27d248d5f49af145b170cef4e7207829ae3b3091dfc6112f46f`.

| Wall time (ms) | Accepted median (range) | Current median (range) |
|---|---:|---:|
| Preflight | 353.3 (337.8–377.2) | 308.9 (296.4–486.5) |
| Final check | 229.9 (203.3–402.6) | 165.3 (157.0–332.0) |

One Git inventory replaces two per boundary. Direct file opens avoid
constructing a Path object per entry. The second scan omits the unused
module map and normalised JS blob calculations. Every file is still
checked for links and hashed from its raw bytes both times. No metadata
shortcut, persistent cache or change to production startup. An exploratory
four-thread scan of the same list in batches of 128 took 930–1,018 ms
versus 147–358 ms serial in three warm trials. Injecting a 0.1 ms sleep
per file reversed the order in one trial (934 versus 2,865 ms). Keep the
serial implementation. Artificial latency cannot identify the Windows cost.

| Median step (ms) | Entry | Recheck |
|---|---:|---:|
| Validate cache structure | 2.15 | — |
| Hash packed cache | 132.01 | — |
| Git inventory | 17.90 | 18.47 |
| Paths and links | 26.94 | 26.69 |
| Read dump files | 41.58 | 41.85 |
| Read other files | 12.47 | 12.63 |
| Hash and index | 60.18 | 53.80 |
| Git changes | 7.77 | 7.61 |

These are selected component medians. Ranges overlap and the trials
share warm inputs. They measure local tool overhead only. Use the
[standalone check](../../README.md#time-benchmark-preflight) for the
full per-step breakdown on Windows. Compare the two scans separately
and keep [timing boundaries](../reference/benchmarks.md#working-input-timings)
intact.

### Live capture and replay

A Linux Quick edit with the local development driver and Chromium 149
recorded both visits without flags. Preflight took 390.9 ms within
22.039 s to world readiness. The visits took 74.6893 s in total including
the gap. Previous lookup took 0.162 ms and the final recheck 458.3 ms
outside those totals. This recheck was slower than the immediate warm
median. Preserve the raw measurements separately.

- `benchmark-work-quick-edit-20270101-204454-134551.zip`
- ZIP SHA-256 `33cbd147b5a7de760ca4a5403f6d4f8e53ab0632fd714ab1de3e4f5c2c281a96`
- Replay stdout SHA-256 with LF endings `4f3416db25469bdf9c351b14607ef3e37584fbf3c31f38e1d4a996d1ed0051a2`

Python 3.12.16 and 3.13.5 isolated replays reproduced the new report and
the accepted Windows report exactly. [Regression tests](../../tests/test_benchmark_working.py)
cover the old report shape, invalid step times, raw byte identity,
generated exclusions, hidden entries, links, final drift and interruption.
In a separate temporary Git repository both interpreters matched the
accepted runner for clean, same-length changed, staged, extra and deleted
files including names with tabs, newlines and Unicode. Both rejected
a real symlink and an unmerged index.

### Windows preflight recheck

On 1 January 2027 the owner accepted the standalone Windows check.
Preflight took 2.651 s and the immediate final file recheck took 1.728 s.
Both verified all 14,788 working files. The original 104.1876 s delay
did not recur. Its exact cause remains unproven. Keep the detailed
timings on both passes. This does not explain the B1 world startup wait.

## B2C validation

### Historical replay

On 1 January 2027, replayed the six available benchmark ZIPs offline
on Linux using Python 3.12.16 and 3.13.5, both with
`-E -S -B -m tools.benchmark replay`. Both interpreters reproduced
identical LF output and exit status for each file. Independently read
the ZIP directory, CRCs and every payload hash. The two Windows archive
and output hashes match [B2A](#accepted-windows-b2a-quick) and
[B2B](#accepted-windows-b2b-quick). All 20 and 22 driver files respectively
matched their recorded Git revisions with LF endings.

The [Linux working controls](#working-checkout) came from
`B2B-Working-Checks.zip`, SHA-256
`8a7bc6d103ae401a6fab6b0ea2dab4530dbd2c89c7d7e96d2d78f9d6cfccc5e7`.
The three successful inner ZIPs matched their published hashes.
The earlier `benchmark-work-quick-edit-20270101-163424-015458.zip`
(SHA-256 `0c23443480b1e400fe37e656a5162c7156acd1d0e9c2ed47505850e319729531`)
returned 1 with a capture timeout and no metrics. Keep that failure.
The successful Linux edits used the same preview, with 21 of 22 files
matching the later published driver at `1c920303`. Only
`tools/benchmark_modes.py` differed. The journey matched
all 22. No promotion or pooling across versions.

Read the five complete runs directly, independently of the report
generator. Check menu row and opcode, fresh walk range, packet body,
server positions, replacement Examine entry, installed outputs, hashes
and draw serials. Check the initial and final fixtures, per-leg sample
duration, position updates, same-tab login and rebound where applicable.
All 10 visits, 14 walks and 48 readiness waits agreed. No focus exclusion
in these complete runs. Of 466 normalised JavaScript routes per visit,
only the deliberate Linux comment in `/scene.js` differed from its Git
source. Served modules alone cannot verify local server edits. Recalculate as follows.

- Select draw rows with column 1 in the half-open window. Sort within-window
  adjacent differences. Use zero-based index `(n*q-1)//100` for percentile
  q. Subtract the third precise decode from the first matching replacement
  return. Compute browser task ms/s as 1,000 times the task counter change
  divided by the timestamp change from first to settled. Read heap at settled.
- Windows B2A proxies were 486.575 and 506.390 ms, settled p99 gaps
  7.075 and 7.060 ms. B2B gave 571.065 and 568.245 ms, gaps 7.075 and
  7.085 ms. Its deletion-to-return spans were 10,939.23 and 10,292.13 ms.
  Different game bytes, driver versions and workloads prevent
  treating these two ZIPs as a matched pair.
- Recompute the Linux comment-only comparison from the two original
  edit ZIPs. Every median, difference and percentage agreed. The proxy
  moved +2.755 ms (+0.275%) and settled p99 +16.665 ms (+12.499%).
  These describe variation under an inert change. Neither establishes
  a universal threshold or a performance effect.

The original [Windows calibration](#windows-b2-calibration) ZIP was no
longer available. Its 24 visits and the two focus losses in slots 14
and 15 are prior observations. Both slots fall in block 4 (13–16).
Keep that whole block excluded. The five remaining blocks are in one
world. Its published −3.71 ms median cannot be independently recalculated
without the raw pairs. The original B1, Linux development and historical
scene ZIPs outside the six above were also unavailable for fresh replay.
Do not substitute later measurements or reconstruct the missing data.

### Sensitivity and exclusions

On in-memory copies of the first visit of each successful historical
ZIP, rerun the visit reader before report comparison. Remove a return
or decode, set effective distance to 90, change the first replacement
serial, walk destination, NPC action, scenery hash order, deletion,
Examine entry, worker origin, packet order, focus, early window, served
renderer hook or reset state. For both journeys also remove rebound or
the second walk, reuse a travel grid or cut a travel sample to 2,999 ms.
All 83 individual changes were flagged. Moving the first eligible scheduler
callback and its suffix 35 ms later raised each proxy by exactly 35 ms
within floating-point precision. This checks arithmetic on altered inputs.
It does not measure a live application delay.

[Controlled tests](../../tests/test_benchmark_analysis.py) move the
submission callback ±35 ms with deterministic ±2 ms jitter in 16
constructed trials. Under example limits of 10 ms benefit, 5 ms tail
loss and 2 ms cumulative loss, the direction was recovered both ways.
Zero and boundary changes remained inconclusive. A 30 ms settled gap
increase or incorrect output overrode the faster result. Missing calibration
prevented a win. The primary in these tests is constructed. Real visits
do not supply it. [Schedule tests](../../tests/test_benchmark_modes.py)
check both orders, invalid inputs, whole-block focus exclusion, failure
on a coincident stale draw, interruption and duplicate-world rejection.

A separate stress check enumerated all 65,536 sign patterns for 16
hypothetical independent costs with equally likely ±20 ms errors. Use
the same example limits, set the other two differences to zero and
weight each count of positive errors k by `C(16,k)`. The exact median
interval uses ranks 3 and 14. Injecting −35 or +35 ms recovered the
direction for every pattern. At zero, the isolated confirmation rule
would classify 137 patterns each way (0.209% per direction) and leave
65,262 inconclusive if all other requirements were declared met. This
illustrates sampling risk under an artificial distribution. It provides
no hardware power estimate. No live screen calls that confirmation rule.
None of the unchanged or working archives claimed improvement.

### Fixed eligibility

Recomputed the recursive runtime listings for F, retry and the B2A
driver revision. Each SHA-256 was
`9a889ef4169b92260e3a759c6baeeb24bf3514b1421d77eaebc2dc0564b631b9`.
At `e594431b78eed8e3907577f61df165f47f907773` it was
`bb24e3d231693692f9b7c21382d0738c2ac325910031897bcd5d6f23d744712a`.
These are Git listings, distinct from the raw working-file identity.

| Condition | Decision on 1 January 2027 |
|---|---|
| B1 and historical scene visits | Functional or forced controls only. Missing precise timing or incompatible delivery. |
| Original schema 3 | No eligible complete clean screen. Keep the Linux interruption and Windows block 4 exclusion. |
| B2A and B2B | Quick, preview or development measurements. Even the clean pinned B2A pair is ineligible. |
| B2C | Working-file diagnostic. No fixed or accepted build selected. |

Retain the [original revision](#fixed-runtime) and all earlier owner
decisions. No dated F qualifies. Only a clean complete screen at the
pinned runtime with its full original schedule, both observer orders,
verified environment, original archive and explicit owner review could
establish that historical condition under the current contract. A short
check cannot recover lost visits, backdate F, or supply six clean blocks.
Repeating 24 visits on today's game would still miss the pin. No new
calibration is requested for recipe validation. A new formal scope would
need its own predeclared controls and decision.

### Linux validation worlds

Ran [schema 7](../reference/benchmarks.md#b2c-validation) twice in fresh
Python 3.12.16 processes with the GIL enabled, Linux x86-64, nine logical
CPUs, Chromium 149.0.7827.0 SwiftShader, websockets 16.0 and cache 2796.
Automatic sequential world preparation, two asset workers and three
browser workers. Set both cache variables to the extracted directory
and `PYTHON_RS_CHROMIUM` to the project Chromium 149 binary. Run
`python -m tools.benchmark validate` with port 8080 free. Preserve
both ZIPs outside Git in Python Rs.

| World | Archive | SHA-256 |
|---|---|---|
| 1 | `benchmark-B2C-20270101-212548-039694.zip` | `c31d00135345ba948e18dccc5372c265836189b8339e4f59dbe226f6de42c837` |
| 2 | `benchmark-B2C-20270101-213416-135072.zip` | `ac6b2cb85616d41e50f94a6754c9df99d712bb9ff8b0e91afd02fb4176d041ab` |

Both started on the revision above with the same 14,788-file working
digest `a4da329324b2f32a2fda8a6f13f511fcb4a6510323a11eafab84d33879d6e72a`.
All 22 driver hashes matched the B2C sources. Both were development
previews. Replayed all 34 and 25 members on both Python versions.
The complete run returned 0, the partial returned 1. LF stdout SHA-256
was respectively `4e69d7bf8a1995a7a2e7285bf27e4b6dcc46d3348fb200fd6a29fa4a74270d74`
and `9f2b9b518ff1f99cdceb50eb9d6e88f98d6f787d96ea413abe901e6c11b0b6f5`.

- World 1 took 22.997 s to readiness, including 0.569 s preflight,
  then 471.417 s and a separate 0.168 s recheck. Ten valid visits,
  both orders, 14 walks and 40 waits. No flags, exclusions or retries.
- World 2 took 25.457 s to readiness and 353.235 s after setup.
  Six visits finished, eight walks and 24 waits. In slot 1, Attack 3108
  headed the menu. The explicit walk at row 3 sent no NPC action.
  Slot 7 timed out after 82.260 s. Only block 1 completed. Exclude
  block 2 including its recorded D visit. No focus pause, retry,
  final file recheck or replacement run. The partial cannot be pooled.
- In `7/visit.json` the early and settled checks completed. The view
  action followed tick 31 on the page. Ticks 32 and 33 show the expected
  position. The view gate recorded 31.540 s with no accepted sample.
  CDP calls have separate 30 s limits, including the focus poll outside
  the 20 s sample deadline and final collection. No final page observations
  or scheduler rows survived to attribute the stall. The exact cause
  remains unknown. Both temporary worlds were removed.

The [independent calculations](#historical-replay) agreed on the 16
recorded visits. Both walks on each journey, worker epoch 4 → 5, menu,
serial and digest checks passed. All recorded visits saw natural
attachment before initial decode and clean resets. No unintended NPC
options. All timed wire-to-decode intervals were withheld under the
clock uncertainty rule. Across the six journeys the longest draw gaps (4.017–5.416 s)
occurred on outward travel with held callbacks. Preserve these gaps
separately from settled pacing and the Windows reconnect observations.

Each column is one ordered block. Differences use the arm definitions
in the [contract](../reference/benchmarks.md#b2c-validation). Keep the
partial world's first block for diagnostics only.

| Difference | World 1 forward | World 1 reverse | World 2 forward |
|---|---:|---:|---:|
| J − C visit (s) | −3.029 | −3.873 | −7.431 |
| J − C deletion to return (s) | −2.267 | −3.896 | −3.037 |
| J − C proxy (ms) | +120.720 | +98.830 | −526.225 |
| J − C settled p99 (ms) | −16.665 | +16.665 | −33.330 |
| E − J proxy (ms) | −44.230 | +200.690 | +220.365 |
| E − C proxy (ms) | +76.490 | +299.520 | −305.860 |
| E − X task (ms/s) | +14.286 | −27.422 | +43.119 |
| E − X settled heap (bytes) | +2,126,784 | −1,271,352 | −810,232 |
| D − E task (ms/s) | +16.982 | −17.519 | −9.954 |
| D − E settled heap (bytes) | −4,375,020 | +22,282,168 | +8,285,696 |
| D − E proxy (ms) | +30.715 | +249.205 | +170.455 |
| D − E settled p99 (ms) | −16.660 | +49.995 | −33.330 |

The four detailed captures had 540, 548, 541 and 557 matched sends
and replies. Each had 12 terminals including one abort. All event
numbers, frame windows and final drains reconciled, including slot 6
of the partial world. Each rejected 13 independent mutations of its
trace, drain, distance, worker, failure, loss, window or open state.
Detailed page heap peaks ranged from 19.3 to 44.7 million bytes.
These sampled browser values and CDP settled heap gauges have different
coverage. Do not subtract one from the other or infer retention.

**Decision.** The shared output and timing definitions survived both
orders in one world. The two-order median journey saving was 3.451 s
including 3.081 s on travel. Neither the size of the proxy differences
nor the task and heap shifts support interchangeability or an observer
correction. The second launch did not reproduce a complete run. No
bounded overhead, cross-world precision, physical presentation, primary
edit timing, Windows transfer or product performance conclusion. Even
with clean independent worlds, the 32 diagnostic contrasts need at
least 11 worlds for finite simultaneous sign intervals. This is a
mathematical limit, not a request for eleven captures.

The shortest [Windows validation](../../README.md#b2c-windows-validation)
for this scope needs the five distinct arms in both orders. Four
journeys cover both wait policies. Six edits isolate both observer
increments and share the minimal edit. Earlier Windows ZIPs cannot supply
any arm on today's bytes and driver. This one check addresses recipe
behaviour and cost on Edge. It cannot establish between-session Windows
variation, recreate the missing calibration or select F. Keep B2 open
for Windows review and the owner's decision.
