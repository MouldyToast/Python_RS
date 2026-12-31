# Python_RS benchmarking roadmap

**rev243_pure_python · B0–B1 complete · B2 open · B2A Windows review**

This plan owns delivery of the benchmarking tools. The
[WebGL scene plan](webgl-scene.md) owns all scene investigations, changes
and acceptance decisions. A tooling checkpoint supplies evidence, never
closes a scene row and never implies hardware acceptance. Keep the existing
[diagnostics](../../README.md#diagnostics) available. B1 exercises a control.
The first timed original baseline belongs to B2.

## Current checkpoint

**B2A · Windows review.** Run the [Quick check](../../README.md#b2a-windows-quick-check)
once. Inspect its single ZIP with [replay](../../tools/benchmark_evidence.py).
Start at [analyse_modes](../../tools/benchmark_modes.py). Check two minimal
edit visits, the exact deletion and reset, focus history, timings, exclusions
and any failed checks against the [B2A controls](../evidence/benchmarks.md#b2a-controls).
Return the partial ZIP if interrupted. No new 24-visit calibration is requested.

Keep the original [Windows result](../evidence/benchmarks.md#windows-b2-calibration)
and its five diagnostic blocks under [schema 3](../reference/benchmarks.md#b2-control-screen).
The references still share one verified production tree. No performance
verdict, timed F, hardware acceptance or B2 closure follows from Quick.
Timing targets and endpoint validation remain with B2C. B2B is pending.

## Joint checkpoint order

Finish B2A → B2B → B2C and close B2, then [resume WebGL 0B](webgl-scene.md)
from its existing evidence. Complete 0B before starting B3.
For each later pairing, verify the relevant
tools and use them in the scene investigation. Keep each row's authorisation,
evidence, commit and acceptance separate.

| Order | Checkpoints | Work |
|---|---|---|
| 1 | B2A → B2B → B2C | Select the workload, shorten waits, then validate the measurements and establish eligible fixed baselines. |
| 2 | 0B | Review the five Windows reversals and resolve the [remaining checks](../evidence/webgl-measurements.md#evidence-limits-and-decision). |
| 3 | B3 | Establish server controls and investigate the [100.29 s Windows startup wait](../evidence/benchmarks.md#accepted-windows-b1-control). |
| 4 | B4 with 0C | Use the verified 0B edit traces to account for time and bytes. |
| 5 | B5 with 0D | Measure travel, cache reuse, recovery and login. |
| 6 | B6 with 0E | Compare rendering, GPU work, actors and gameplay against the visual and live controls. |
| 7 | B7 | Check reproducibility and maintenance after repeated use across sessions. |

[Stage 0](webgl-scene.md#stage-0) can close without waiting for B7.

## Delivery checkpoints

Work on one authorised row at a time under [project rules](../../AGENTS.md).
Each row builds on the previous verified capability. Supply useful controls
to the scene plan as they become available. Continuing a scene investigation
does not require finishing this entire roadmap.

| Row | Responsibility | Exit evidence |
|---|---|---|
| B0 · Complete | Define identities, workloads, endpoints, comparison units, exclusions and acceptance. | [Contract](../reference/benchmarks.md) and [classified controls](../evidence/benchmarks.md) distinguish forced order, explicit walks, losses, effective settings and missing endpoints. No changes to diagnostics or promotion of historical results. |
| B1 · Complete | Verified checkout, shared lock and world, isolated accounts and profiles, automatic Edge visits, manifest, ZIP and cleanup. | [Owner accepted](../evidence/benchmarks.md#accepted-windows-b1-control) all four controls and Linux replay. The runner removed per-visit exports and world starts for identical inputs. [Failure and reset checks](../evidence/benchmarks.md#controlled-title-setting) retained. |
| B2A · Implemented, Windows review open | Select modes and workloads, show progress and recover from external focus loss. | [Schema 4](../reference/benchmarks.md#b2a-modes) shares one runner and one attempt sequence between capture and replay. [Controls](../evidence/benchmarks.md#b2a-controls) cover recovery, limits, failures and cleanup. Original schedules and readers retained. Check Quick on Edge. |
| B2B · Pending | Replace unnecessary waits with readiness checks and investigate benchmark setup time. | Compare against fixed waits. Verify delayed, missing and stale signals, reset and cleanup. Report setup and visit times separately. |
| B2C · Pending | Validate shortened runs against original controls and review Windows calibration. | Demonstrate comparable results for each claimed endpoint. Establish the first eligible dated F per supported condition and record the owner's decision before closing B2. |
| B3 | Reuse [server controls](../evidence/server-startup.md) for world preparation, gameplay, GC, asset service and packet delivery. | Investigate the [100.29 s Windows wait](../evidence/benchmarks.md#accepted-windows-b1-control) separately. Match coverage, digests, automatic workers, deadlines and zero static reads during play. Attribute delayed and coalesced requests once. Separate startup, login, tick and instance costs. |
| B4 | Support edit lifecycles, geometry, lighting, animation and minimap measurements across initial, fallback and restored paths. | Reconcile publication, picks and known failures against clean rebuilds and reference behaviour. Distinguish duplicate installs from new revisions. Account for bytes, waits and residuals. Respect [0B before 0C](webgl-scene.md#stage-0). |
| B5 | Support 0D travel, worker collisions, storage, loss, instances, login and long runs. | Prove initial state and actual reuse, two independent resets, durable writes, eviction, last reveal blocker and recovery. Detect stale resources and cross-session leaks. |
| B6 | Support 0E visual and live controls, GPU timing, presentation, actors, crowds, gameplay and moving decks. | Verify timing coverage, order, pixels, input and actor readiness. Separate software, hardware and live reference evidence. Identify unsupported measurements and remaining live checks explicitly. |
| B7 | Verify reproducibility across sessions, maintenance and retirement readiness. | Replay an old result and a current comparison including an environment change. Audit callers, fallbacks and readers. Preserve specialist diagnostics. Transfer durable guidance and retire this plan when complete. |

## B2A scope

1. Freeze the mode, workload, build identities, observation level, order,
   time budget and retry limits before launch. Version new recipes separately.
   Keep the existing runtime checks. Verify each distinct build before use
   and reject unsupported comparisons explicitly. Never present the two
   identical control inputs as different production builds.
2. Reuse one runner. Start with the edit through deletion and the full
   [healthy journey](../reference/benchmarks.md#healthy-edit-control-v1).
   Give each a defined end state and cleanup. Preserve all applicable
   output, interaction, timing and loss checks. Report omitted coverage.
   Separate reconnect gaps from settled pacing and retain whole-journey gaps.
3. Show the selected checks, current pair or block, elapsed time, remaining
   work and focus status. Allow a pause between groups. Keep preparation,
   active work, pauses and retries separately visible in the report.

| Mode | Intended use | Target after setup |
|---|---|---|
| Quick | One minimally observed baseline/candidate pair for the selected workload. Flag issues for investigation. No performance verdict or baseline selection. | 1–2 min |
| Compare | Screen the affected workload with six matched pairs per primary condition in seeded, balanced alternating order. Include relevant adjacent checks. | 5–7 min |
| Full | Exercise complete journeys at milestones, including both walks, travel, recovery, memory and pacing. Compare against A and F when distinct. | 8–12 min |
| Calibration | Measure unchanged variation and observer cost in both orders when establishing or changing the measurement setup. Preserve the original control. | 15–25 min |

These are planning estimates for the edit workload. Measure actual costs
in B2C. Keep the 3 s early and 10 s settled windows, required repetitions
and [acceptance rules](../reference/benchmarks.md#comparison-and-acceptance)
even when a run exceeds its target. Use Quick for routine feedback.
Escalate suspicious results to matched comparisons or the full journey.

For new recipes, record external focus loss and invalidate the entire
affected pair or calibration block. Pause before further measurements.
After focus returns, check stability and starting conditions, then repeat
the whole group in its original order within the declared budget. Preserve
completed groups, every attempt, exclusions and reasons. Stop with a
replayable partial result if recovery fails or the budget expires. Never
use retries to discard slow observations, timeouts, stale draws or
application errors, even when they coincide with focus loss. Test interruption
during pause and retry, resource release and rejection of incompatible
archives.

## B2B scope

Check the fixed travel, movement and menu waits against actual server
position, fresh packets, matching scene revision, unmasked draw and
interaction state as applicable. Require stability and bounded timeouts.
Keep intentional dwell and sampling periods. Compare slow and failed paths
as well as the normal path. A first draw alone cannot establish readiness.

Measure setup separately. Investigate verified reuse of parsed data for
development runs with input identity, invalidation and clean fallback.
Keep clean-start measurements separate and preserve the original cache
policy for existing controls. Leave production startup and server attribution
to B3.

## B2C scope

- Replay historical evidence and reproduce hand calculations from raw
  inputs. Detect missing events, stale hooks, wrong distance, order drift,
  a known delay, a tail-only regression and wrong output. Require no false
  win on unchanged controls.
- Run original and shortened recipes on identical inputs in both orders.
  Compare only shared endpoints. Review every exclusion, loss, walk and
  output, then assess minimal and detailed overhead, memory, behaviour
  and variability across compatible independent sessions. A shared world
  supplies one cluster. Calibrate both runtimes when they differ.
- Record Windows timings and limitations. Keep unsupported endpoints
  unknown. Freeze limits, sample size, power and retry rules before any
  separate confirmation. Preserve the first qualifying F with date, scope,
  full revision, environment, recipe, analyser, ZIP digest and location.
  Record the owner's decision and outstanding checks. Keep B2 open while
  required evidence or acceptance is missing.

## Integration and verification

- Keep [scene dependencies and stops](webgl-scene.md#checkpoint-contract)
  intact. Finish Stage 0 controls before production changes. No production
  changes or retirement during Stage 0. Require separate authorisation and
  verified equivalent coverage before retiring a diagnostic.
- Reuse the existing probes and standard library. Keep adapters separate
  from production execution. For owner testing provide ordered VS Code
  PowerShell commands in the root README, automatic execution and one
  verified results ZIP per request, including partial runs.
- Follow [verification and delivery](../../AGENTS.md#verification-and-delivery).
  Changes to verification tools require full Python and Node suites including
  the separate four-login sequence. Add affected native, WebGL, visible-draw
  and owner hardware checks. Keep automated checks and owner decisions distinct.
- Use [the scene matrix](webgl-scene.md#regression-matrix) for affected cases.
  Repeat relevant fixed controls as coverage expands. Preserve raw captures
  outside Git and keep small reproducible evidence records in the repository.
