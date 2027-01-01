# Python_RS benchmarking roadmap

**rev243_pure_python · B0–B1 complete · B2 open · B2A accepted · B2B accepted · preflight accepted · B2C awaiting Windows validation and owner review**

This plan owns delivery of the benchmarking tools. The
[WebGL scene plan](webgl-scene.md) owns all scene investigations, changes
and acceptance decisions. A tooling checkpoint supplies evidence, never
closes a scene row and never implies hardware acceptance. Keep the existing
[diagnostics](../../README.md#diagnostics) available. B1 exercises a control.
The first timed original baseline belongs to B2.

## Current checkpoint

**B2C remains open.** Run the [Windows validation](../../README.md#b2c-windows-validation)
once. Start at [validation → plan](../../tools/benchmark_modes.py).
Replay its ZIP and compare both orders against the [contract](../reference/benchmarks.md#b2c-validation).
Review actual settings, waits, shared output, failures and observer costs
separately from the [Linux evidence](../evidence/benchmarks.md#b2c-validation).
A repeat on another independent Windows world would be necessary to
measure between-session variation there. Review the first capture before
requesting more.

Keep [block 4 excluded](../evidence/benchmarks.md#windows-b2-calibration).
The old ZIP is unavailable and [no fixed capture qualifies](../evidence/benchmarks.md#fixed-eligibility).
Neither working files nor a short diagnostic can replace it. Record the
owner's decision on supported scope and outstanding fixed evidence before
closing B2. No new calibration requested. Keep 0B and B3 paused.

## Joint checkpoint order

Finish B2C and close B2, then [resume WebGL 0B](webgl-scene.md)
from its existing evidence. Complete 0B before starting B3.
For each later pairing, verify the relevant
tools and use them in the scene investigation. Keep each row's authorisation,
evidence, commit and acceptance separate.

| Order | Checkpoints | Work |
|---|---|---|
| 1 | B2C | Validate measurements and review fixed baseline eligibility. |
| 2 | 0B | Review the five Windows reversals and resolve the [remaining checks](../evidence/webgl-measurements.md#evidence-limits-and-decision). |
| 3 | B3 | Establish server controls and investigate the [100.29 s Windows startup wait](../evidence/benchmarks.md#accepted-windows-b1-control). |
| 4 | B4 with 0C | Use the verified 0B edit traces to account for time and bytes. |
| 5 | B5 with 0D | Measure travel, cache reuse, recovery and login. |
| 6 | B6 with 0E | Compare rendering, GPU work, actors and gameplay against the visual and live controls. |
| 7 | B7 | Verify reproducibility across sessions and [remove the three standalone probes](#probe-consolidation-and-removal) after Stage 0 and coverage checks. |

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
| B2A · Complete | Select modes and workloads, show progress and recover from external focus loss. | [Owner accepted](../evidence/benchmarks.md#accepted-windows-b2a-quick) the shared [schema 4 runner](../reference/benchmarks.md#b2a-modes). Quick completed both visits in 79.39 s after setup. [Recovery controls](../evidence/benchmarks.md#b2a-controls) remain separate. Historical recipes and readers retained. |
| B2B · Complete | Bound movement, menu and travel waits and measure benchmark setup separately. | [Schema 5](../reference/benchmarks.md#b2b-readiness) reuses the group and scene drivers. [Linux controls](../evidence/benchmarks.md#b2b-readiness-controls) cover fixed and readiness journeys, stale signals and failure. Clean parsing retained. [Owner accepted](../evidence/benchmarks.md#accepted-windows-b2b-quick) both Windows visits. |
| B2B · Working files complete | Make current files the default before B2C. | [Schema 6](../reference/benchmarks.md#working-comparisons) uses the existing capture, readiness and replay checks. Compare complete saved runs without changing Git state. [Development evidence](../evidence/benchmarks.md#working-checkout) stays separate from formal controls. |
| Preflight · Complete | Investigate the 104.19 s Windows preflight before B2C. | [One Git inventory per pass](../evidence/benchmarks.md#working-preflight), same raw digest twice, browser source map only on entry. [Owner accepted the non-recurrence](../evidence/benchmarks.md#windows-preflight-recheck). Cause unknown. Keep the step timings. |
| B2C · Verification pending | Validate shortened runs against original controls and review Windows calibration. | [Schema 7](../reference/benchmarks.md#b2c-validation) shares capture, recovery and replay. One world per validation, common endpoints only. [Replay and sensitivity](../evidence/benchmarks.md#b2c-validation) checked. Windows review, qualifying dated F per supported condition and owner decision remain open. |
| B3 | Consolidate `gc_probe.py` under `tools.benchmark`. Preserve [server controls](../evidence/server-startup.md) for world preparation, gameplay, GC, asset service and packet delivery. | Investigate the [100.29 s Windows wait](../evidence/benchmarks.md#accepted-windows-b1-control) separately. Match coverage, digests, automatic workers, deadlines and zero static reads during play. Attribute delayed and coalesced requests once. Separate startup, login, tick and instance costs. |
| B4 | Share browser capture and scene automation for edit lifecycles, geometry, lighting, animation and minimap measurements across initial, fallback and restored paths. | Reconcile publication, picks and known failures against clean rebuilds and reference behaviour. Distinguish duplicate installs from new revisions. Account for bytes, waits and residuals. Respect [0B before 0C](webgl-scene.md#stage-0). |
| B5 | Migrate browser and scene journeys for 0D travel, worker collisions, storage, loss, instances, login and long runs. | Prove initial state and actual reuse, two independent resets, durable writes, eviction, last reveal blocker and recovery. Detect stale resources and cross-session leaks. |
| B6 | Finish migrating interactive browser and scene controls for 0E visual and live checks, GPU timing, presentation, actors, crowds, gameplay and moving decks. | Verify timing coverage, order, pixels, input and actor readiness. Separate software, hardware and live reference evidence. Identify unsupported measurements and remaining live checks explicitly. |
| B7 | Verify maintenance and reproducibility across sessions. Remove all three standalone probes under the [removal criteria](#probe-consolidation-and-removal). | Replay an old result and a current comparison including an environment change. Verify specialist diagnostics, fallbacks and readers after deletion. Transfer durable guidance and retire this plan when complete. |

## B2A scope

These schedules describe the historical controls. For ordinary runs use
[working files](#b2b-scope).

Keep the [accepted modes and workloads](../reference/benchmarks.md#b2a-modes)
on one runner. Freeze the request, identities, order, observers and budgets
before launch. Verify distinct builds and reject unsupported comparisons.
F, A and B in those controls share one production tree. Keep the edit and full
[journey](../reference/benchmarks.md#healthy-edit-control-v1) end states,
cleanup and checks distinct. Report omissions, progress, remaining time
and focus status. Retain whole-journey gaps and separate reconnect from
settled pacing. Keep breaks between groups and account for preparation,
active work, pauses and retries separately.

| Mode | Intended use | Target after setup |
|---|---|---|
| Quick | One minimally observed baseline/candidate pair for the selected workload. Flag issues for investigation. No performance verdict or baseline selection. | 1–2 min |
| Compare | Screen the affected workload with six matched pairs per primary condition in seeded, balanced alternating order. Include relevant adjacent checks. | 5–7 min |
| Full | Exercise complete journeys at milestones, including both walks, travel, recovery, memory and pacing. Compare against A and F when distinct. | 8–12 min |
| Calibration | Measure unchanged variation and observer cost in both orders when establishing or changing the measurement setup. Preserve the original control. | 15–25 min |

Quick met its target in the Windows edit and journey checks. Keep workload costs
separate in B2C. Keep the 3 s early and 10 s settled windows, required repetitions
and [acceptance rules](../reference/benchmarks.md#comparison-and-acceptance)
even when a run exceeds its target.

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

Default Quick and Full to the saved files on disk, including uncommitted
work. Fingerprint the runtime at both boundaries and keep the driver
identity separate. Run Quick twice around an edit to get the previous
and current measurements. Compare requires a saved Quick result.
Full runs six pairs of journey visits. Keep requests with
different settings separate. No working result selects F or A or proves
a performance change. Use explicit historical commands for reproduction.

Keep the fixed controls and [versioned readiness checks](../reference/benchmarks.md#b2b-readiness)
separate. Review fresh position packets, server destinations, both menu
choices, stable current draws, travel dwell, reconnect, focus, failures
and reset. Keep intentional windows. No first-draw shortcut. Preserve
the clean cache policy. [The isolated reuse trial](../evidence/benchmarks.md#parsed-data-investigation)
does not justify a persistent cache. Any future reuse needs verified
identity, invalidation, isolation and clean fallback. Production startup
and server attribution remain with B3.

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

## Probe consolidation and removal

The owner has authorised consolidation of `gc_probe.py`, `browser_probe.py`
and `tools/scene_probe.py` into [tools.benchmark](../../tools/benchmark.py).
Use one command interface with shared modules under `tools`. Move each
capability once and migrate its callers in the same checkpoint. Keep the
old commands working through Stage 0 by delegating to the shared code.
Preserve independent, interactive and specialist runs alongside automated
comparisons. Do not require a full comparison to run one diagnostic.

| Checkpoint | Migration and equivalence checks |
|---|---|
| B3 | Move `gc_probe.py` native (`main`), WebGL (`web`) and offline `world` paths. Preserve launcher options, tick and GC overlap, rebuild and instance timing, memory, collision and routing workloads. Migrate the fresh-interpreter worker trials and test imports. Check sequential, automatic and explicit workers, repeat order, coverage and all three digests before ranking. |
| B4 | Move the `browser_probe.py` collector and `tools/scene_probe.py` world, visit and edit drivers behind shared operations. Migrate [benchmark capture](../../tools/benchmark_capture.py), including `BrowserProbe`, page hooks and fixture cleanup. Match natural and forced delivery separately, individual and grouped edit schedules, reversals, picking, paving, expiry and known failure flags. |
| B5 | Migrate browser startup, travel and instance scenarios, loss injection, recovery and return schedules. Check fresh and retained profiles, same-tab reconnect versus restart, worker loss, storage history, isolation and cleanup after failed or interrupted visits. |
| B6 | Migrate remaining interactive and actor scenarios. Keep manual play, scenario selection, the browser collector, asset timings, final drain, loss accounting, compact and full reports and exact repeat matching. Verify the [Windows browser route](webgl-scene.md#windows-browser-route) and account for every remaining scene selection. |

For each migration, record the old command or helper, replacement, callers,
matched inputs, results and remaining gaps in the relevant evidence. Compare
against the pinned pre-migration implementation before redirecting callers.
Check output, metric boundaries, units, observation cost, exclusions, exit
status and cleanup on success, failure and interruption. A wrapper calling
the same implementation cannot independently establish equivalence.

**B7 removal criteria.** After Stage 0 closes, verify each file separately.

1. Require evidence for every supported mode, option and specialist check.
   If equivalent coverage is unproven or a required check is missing, keep that command
   available, record the gap and leave B7 open.
2. Migrate all live imports, patch targets, child-process invocations, tests,
   automation and launch instructions. Version [driver inventories and
   readers](../../tools/benchmark_evidence.py) so old hashes and archives
   remain verifiable without the deleted files. Keep historical references
   tied to their original commits.
3. Delete each verified Python entry point and its obsolete wrappers and
   duplicate code. Search again for live dependencies. Run the full suites
   and affected integrations, exercise replacement commands and replay
   historical and current evidence from a clean checkout. Close B7 only
   when all three files are gone and those checks pass.

## Integration and verification

- Keep [scene dependencies and stops](webgl-scene.md#checkpoint-contract)
  intact. Finish Stage 0 controls before production changes. No production
  changes or retirement during Stage 0. Apply the [B7 criteria](#probe-consolidation-and-removal)
  to the three authorised probes. Other diagnostic retirements require
  separate authorisation and verified equivalent coverage.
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
