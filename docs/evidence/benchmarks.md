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

Use [healthy-edit-v1](../reference/benchmarks.md#b1-capture-and-replay)
with cache 2796. This is a functional test under Chromium 149 with
SwiftShader, Linux, Python 3.12.16 and GIL enabled. The local driver
preview was based on `f15b217dada4589b074439d9f577afe351ee7494`.
Check the individual driver hashes in the manifest against the B1
sources after normalising CRLF to LF. Keep the raw archive outside Git.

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
