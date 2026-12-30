# Python_RS measurement contract

**Version 1 · revision 243 · cache 2796.** This defines what a benchmark
must prove. Current probes have [coverage limits](../evidence/webgl-controls.md#probe-coverage-and-blind-spots).
Preserve measurements at their actual level of evidence.

The [client, enabled RuneLite GPU 1.13.10 path and packed inputs](../evidence/webgl-controls.md#fixed-inputs)
govern expected behaviour, order, data and reuse. Python_RS before and
after is the performance comparison. Use matched live RuneLite views
where required by the [scene controls](../plans/webgl-scene.md#required-comparisons-by-checkpoint).
Native timing instrumentation is optional. A structural match or Python_RS
speedup cannot establish native performance parity.

## Baseline identity

| Role | Selection | Comparison |
|---|---|---|
| F · fixed original | [Stage 0A](https://github.com/MouldyToast/Python_RS/tree/6b8bca7e28efd729df045d7c4552d8cee1153404) runtime `6b8bca7e28efd729df045d7c4552d8cee1153404` | B against F measures cumulative change. Keep the first valid dated capture per workload and environment immutable. |
| A · accepted predecessor | Last explicitly accepted compatible build for this workload, platform and scope. Start with F where none exists. | B against A measures incremental change. Run F only once per block when A equals F. |
| B · candidate | Explicit full runtime SHA and verified content. Record parent, relevant diff and driver SHA separately. | If the change starts from a materially different parent, also compare against that parent or limit attribution to the combined diff. |

Resolve clean source identities before launch. Check exported files, served
modules, imports, dependencies, ignored inputs and adapter hashes. An export
may lack Git metadata. Never infer a runtime from the driver checkout,
a moving branch, the latest ZIP or a green test. Uncommitted experiments
cannot become accepted controls.

Keep original data, same-session reruns and decisions distinct. Re-run
F and A alongside B with the same pinned driver. A new system, incompatible
recipe, changed endpoint or uncalibrated instrumentation starts a separate
series. Bridge with an unchanged runtime under both contracts when possible.
Record unavailable historical endpoints as unknown. Do not overwrite history,
splice unlike measurements or backdate F to the code pin.

Promotion requires an explicit owner decision recording scope, environment,
full SHA, prior decision, recipe and analyser versions, ZIP identity and
location, exceptions and remaining gaps. Change A only for that scope.
Preserve superseded decisions and append reversals. F never moves.

## Frozen experiment record

Freeze the request before timing. Each field below belongs in the evidence
or needs an explicit reason for absence. Missing required evidence prevents
the affected claim.

| Record | Required content |
|---|---|
| Request | Hypothesis, code roles, expected output and independent oracle, exact workload and version, primary endpoint and unit, adjacent controls, timeouts, allowed variation, guards, statistical plan, invalidation rules and capture budget. |
| Build and machine | Runtime, driver, schema and metric versions, cache and fixture hashes, OS, Python/GIL, cores, Node where used, browser, graphics backend, physical GPU and driver, power and refresh conditions, worker settings and actual pools. |
| Initial state | Origin, save and profile lineage, cache generation and verified residency, world age, actors, gear, selectors, animation inputs, camera, UI scale, focus, viewport, render size, DPR, AA, extensions, FPS cap and requested and effective grid distance and LOD. |
| Execution | Run, session, block, pair, arm, visit and action IDs, seed, scheduled and actual order, input delivery, observed state changes, source clocks, collection mode, completion, failures, retries and exclusions. |
| Observation | Source and epoch, sequence, timestamp, unit, resolution, correlation uncertainty, operation and outcome. Distinguish duration, counter, gauge, high-water mark and estimated bytes. |
| Analysis | Raw matched values, denominators, losses, coverage and exclusions by endpoint, effect and interval, limits, evidence locations, first divergence, conclusion and unresolved claims. |

Use the [Windows conditions and sampling periods](../plans/webgl-scene.md#matched-windows-measurements)
for scene runs. Match externally controlled inputs. Treat achieved job counts,
cache hits, visibility, readiness and latency as outcomes. When a policy is
the intervention, name the varied factor in advance. Keep fixed-input
replay, forced stress and naturally scheduled play separate. Never filter
by a favourable state reached after the change.

A visit starts from an independently prepared state. A warm journey keeps
its intended history and resets before the next independent journey.
Distinguish fresh profile, cold models, local or sparse groups, format
repopulation, resident, restored, fragment-only, edited and verified
post-eviction states. Observe reads, hits and evictions. A fresh browser
does not establish cold storage or shader caches.

## Workload definitions

For significant optimisations pair the affected workload and adjacent
risks with common login, edit, travel, pacing and server checks. Use
the full [regression matrix](../plans/webgl-scene.md#regression-matrix)
at cumulative review. Express elapsed times in milliseconds, storage
in bytes, and event counts per named operation, visit or window.

| Workload | Timed boundaries and units | Required checks |
|---|---|---|
| World and gameplay | Spawn to listening, preparation to publication, login separately, tick start spacing and work in ms. Measure instance creation, rebuild and reclamation separately. | Match [server controls](../evidence/server-startup.md#outstanding-static-world-checks), coverage and digests. Attribute deadline misses, resync, GC overlap and static reads. |
| Service and transport | Scheduled input to consumption, queue to service, send to acknowledgement, bytes per request and retries. | Count subscribers separately from shared work. Report outstanding and missed arrivals under load. Distinguish loopback, induced delays and live routes. |
| Edit and reveal | Browser decode to first correct submitted frame in ms per revision. Record input, server mutation, installation, presentation and successful interaction separately. | Reconcile selectors, placement, geometry, normals, materials, collision, picks and latest valid state against an independent clean build and the reference. |
| Animation | Sequence and model acquisition through track preparation, transfer, installation and first correct pose. Report pose updates separately. | Include fallback and dedicated jobs, previous start, transformed and weighted models, cancellation, UVs, alpha, phase continuity and actor readiness. |
| Minimap | Floor change to correct displayed map, plus movement and zoom frame spacing. Track projection, icons, layers, raster, upload and composition independently. | Distinguish reused, single and all-floor products. Check icon order, linked planes, overlays, markers, click destination and resource release. |
| Render and play | Per-visit frame spacing in ms, draws/s, CPU, valid GPU durations, uploads, indices, sort, actor selection, movement and combat response. | Record actual submissions, detail and visible actors, ordering, fallback, observer results and any staleness. Keep masked and held intervals visible in journey totals. |
| Travel and lifetime | Input to correct reveal by stop and journey. Report peak, settled and retained bytes, resource counts and change per repeated cycle. | Verify restore lineage, last unmet gate, owner isolation, eviction, logout, worker replacement and release. Count shared allocations once. Separate measured memory from estimates. |

### Healthy edit control v1

Use the [ordinary fixture](../plans/webgl-scene.md#ordinary-edit-controls)
at (3222,3218,0), square (50,50). Record the live actor population and
empty starting slot before placing 2732 (shape 10, rotation 0). Use a
fresh isolated account and profile. From (3220,3218,0), select Walk here
on the target, replay the identical edit, replace with 1187 (shape 10,
rotation 2) and remove it. Travel to (3212,3428,0), return to the viewing
tile, log out and reconnect in the same tab. Verify the empty result
and a second explicit walk. Treat the whole journey as one unit.
For each walk require the visible opcode 23 entry,
one fresh matching outbound walk, no unintended NPC option and the
server destination. A default click is a separate control.

The primary edit metric is elapsed page milliseconds from completion of
the replacement packet decode to the end of the first correct frame
submission using that 1187 revision. Require both timestamps and an
unambiguous serial join. Check the predecessor, duplicate, deletion,
reconnected state, interaction, pacing and retained resources separately.
Measure the [forced attachment orders](../evidence/webgl-measurements.md#automated-edit-capture)
from controlled delivery, separate from natural scheduling. Neither
the forced start nor a driver wait substitutes for packet receipt.

## B1 capture and replay

The [runner](../../tools/benchmark.py) implements the
[healthy edit control](#healthy-edit-control-v1). Use the
[owner commands](../../README.md#b1-reproducible-edit-capture).
The four slots run in order on **one verified checkout and one world**.
The two historical SHAs are source references. Their production inputs
are identical. `driver.head` and each browser's `environment.commit`
identify the actual checkout. Keep these correlated visits separate
from independent process trials and from earlier B1 exports.

| Slot | Reference | Initial delivery |
|---|---|---|
| 1 and 2 | F, `6b8bca7e` | Observe the actual callback with no attachment wait or replay |
| 3 | Healthy retry, `75aa1b2d` | Same natural path |
| 4 | Healthy retry, `75aa1b2d` | Original intervention, deliver after attachment |

Preflight verifies the browser, Windows interpreter, port, disk, cache
reference tables and packed data and index hashes. Cache selection uses
the explicit path, then `OSRS_CACHE_2796`, then project discovery.
The pinned digest covers the recursive NUL-delimited Git tree listing
for the selected code and data roots at both references and HEAD.
Before and after capture check HEAD, staged and unstaged runtime changes,
hidden index entries, extra runtime files and driver hashes. Fail on
a different runtime. Never change the checkout. Mark local driver
differences as previews. Record project imports, check each original
JavaScript response against its pinned blob with LF line endings and
retain raw and instrumented hashes. The served hash uses a fixed marker
for the random collector path.

Under the [browser lock](../../tools/verify.py), [B1](../../tools/benchmark_capture.py)
shares the [scene probe's](../../tools/scene_probe.py) local server,
pre-start GC policy and visit driver. The WebGL launcher raises the
threshold after startup. B1 measures no production startup endpoint.
Ignore data and worker overrides and bypass the owner's parsed dumps
cache. Scope the key and price file to this run. Give each visit its
own empty save directory and browser profile. In these profiles alone
set the [title preference](../../web/game/login/LoginState.js) to muted.
Otherwise login submission can race the client's 100 ms title timer.
Check the mute button at both logins and flag any audio worklet request.
Preserve the profile and account across logout and reconnect.
Then wait for the player to leave and remove
the visit directory. Record world ticks, actor counts and the
[fixture](../evidence/webgl-controls.md#fixture-identities) before
placement. Require zero static collision, no revert or visual overlay
and an empty slot. After the second walk require the exact deletion of
1187, no players and restored collision. Remove only this deletion marker.
Unexpected state stops the schedule. NPC movement, caches, GC history
and world time continue. Use independent worlds for cold-start or
independent performance trials.

Schema 2 records `shared-world`, ordered references, failures and payload
hashes. `preflightMs` and `worldReadyMs` both start after lock acquisition.
Per-visit `startup.devToolsMs` runs from browser process launch to the
DevTools connection. It excludes login and rendering. These durations
diagnose setup only. The [offline reader](../../tools/benchmark_evidence.py)
also reads the original schema 1 per-process exports. It uses only the
standard library, reads inert members and checks identities, settings,
frame counts, screenshot headers, publication order, walks, positions and worker
rebound. For shared worlds also verify the reset observations, GC policy
and ordered tick ranges. Compare the printed ZIP digest across transfers.
Incomplete, flagged and invalid runs return nonzero. Review partial
captures separately.

B1 checks repeatability of the control. Existing hooks still perturb
execution. The eligible draw is a proxy and lacks a verified end-of-frame
timestamp, complete actor visibility and physical presentation. B1 does
not estimate the primary edit effect or promote a baseline.

## Endpoint and evidence rules

1. Identify the session, world generation, observer, action, tick, packet,
   square, plane, placement, selector and revision. Join parent jobs, attempts,
   worker epochs, batch, installed serial and frame. Track cancellations,
   failures, discarded and released products. Leave ambiguous joins unassigned.
2. Distinguish ready data, installed product, actual draw using that serial,
   confirmed presentation and input result. A correct draw requires the
   intended scene, actors, poses and interaction view with correct UI and
   no unintended mask or hold. Detect stale frames after it. Require
   presentation evidence and contemporaneous interaction evidence to claim
   the first correct interactive frame. A later click proves only that attempt.
   Report polling brackets and deliberate dwell separately.
3. Use monotonic timestamps within a clock domain. Preserve origins, precision
   and drift. Bound cross-clock error with repeated synchronisation exchanges
   before and after capture. Withhold differences when uncertainty matters.
   Never directly subtract page, CDP, worker and server wall timestamps.
4. Separate critical elapsed waits, exclusive wall spans, thread CPU,
   asynchronous GPU execution and presentation. Never add overlapping spans.
   Record residual time and bytes. Require valid delayed GPU query results or
   verified traces, with scope, coverage, pending and disjoint counts. A draw
   callback cannot establish presentation or GPU duration.
5. Reconcile source start and end counts, sequences, final drain, bounded
   buffers, overflow, errors, terminals, open jobs, holds and worker loss.
   Verify hooks execute in each expected realm, including replacements.
   Keep an expected fault as an outcome. Missing telemetry limits attribution
   even if other independent evidence remains valid.

## Comparison and acceptance

- Calibrate unchanged A/A controls across orders and sessions. Compare minimal
  observation against an external common endpoint, then detailed observation
  against minimal on both builds. Check overhead, memory, lost events and
  altered behaviour. Separate screenshots, synchronous readback, detailed GC
  and forced collection from pacing. Do not subtract an assumed overhead.
- Use seeded, balanced alternating pairs, at least five per primary scene
  condition for screening. Balance three arms or use separate matched
  comparisons when F differs from A. Account for shared controls and session
  effects. Frames and stops in a journey are correlated. Use independent
  visits or blocks for uncertainty. Never count individual frames as trials.
- Before confirmation set the useful effect, allowed losses, cumulative
  limits, overhead allowance, confidence, power, sample size, maximum
  duration and retry rule using control variability. Specify the interval
  method, ties, clustering and multiple comparisons. Avoid optional stopping.
  Five pairs alone do not support tail claims. Unset bounds allow descriptive
  results only.
- For costs, compute B − A and 100 × (B − A) / A within each pair with
  positive A, likewise F. Negative is better. Use absolute change for zero,
  percentage points for rates and explicit direction for throughput. Report
  raw pairs, medians, inclusive IQR, range and worst observations.
- Report three early and ten settled seconds per view and longer motion,
  transitions and full journeys separately. Use half-open windows and omit
  the first straddling spacing only within a window. Show per-visit nearest-rank
  p50/p95/p99/max, pacing skips, holds, masks and gaps over one and two
  measured refresh periods. Show rare transition observations individually
  when precision is inadequate.
- Retain both sides of externally invalidated pairs with the affected windows
  and reason. Repeat whole pairs under the frozen rule. Never discard
  application failures, slow runs, timeouts, wrong targets or stale draws.
  Report planned and observed counts, failures and timeout durations.
  Validate identities and state exactly. Predeclare tolerances for numerical
  and visual comparisons and inspect the first divergence.

| Performance conclusion | Required basis |
|---|---|
| Improved | Correct output and complete required evidence. For cost, the upper interval bound is below the negative useful benefit, all relevant upper loss bounds are below their margins and F budgets hold. Require a demonstrated user benefit. |
| Local gain only | A bounded subsystem improvement is supported. The evidence does not establish a user-visible improvement. State any unresolved guards. |
| Regression | Reproducible new or worsened incorrect behaviour, resource breach or supported loss beyond tolerance, including a worse tail. A faster median cannot override it. |
| Inconclusive | Missing endpoint, incompatible comparison, unbounded overhead, insufficient precision or unresolved guard. Name the missing evidence. Absence of a detected loss does not prove safety. |

Keep existing defects explicit. Apply the [scene acceptance rules](../plans/webgl-scene.md#verification-and-acceptance)
to correctness-only decisions. No statistical result grants hardware acceptance.

A verified regression takes precedence over any gain. A local result can
stand on its own when the end-to-end comparison is inconclusive. No
promotion follows from that partial result.

## Evidence retention

One ZIP per requested run, including partial status on interruption. Include
the resolved request, environment, schedule, raw observations needed for
each claim, coverage ledger, comparison inputs, report and member checksums.
Record the final ZIP SHA-256 separately. Verify offline reproduction with
the pinned analyser. Keep optional large traces locally with hashes and
identify claims that require them. Omit secrets, account data, keys, saves,
profiles, cache archives and unrelated captures. Preserve the original ZIP
and version any subsequent analysis independently.
