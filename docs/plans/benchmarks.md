# Python_RS benchmarking roadmap

**rev243_pure_python · B0–B1 complete · B2 open**

This plan owns delivery of the benchmarking tools. The
[WebGL scene plan](webgl-scene.md) owns all scene investigations, changes
and acceptance decisions. A tooling checkpoint supplies evidence, never
closes a scene row and never implies hardware acceptance. Keep the existing
[diagnostics](../../README.md#diagnostics) available. B1 exercises a control.
The first timed original baseline belongs to B2.

## Current checkpoint

**B2 · open for hardware calibration and first eligible F.** Run the
[Windows screen](../../README.md#b2-windows-calibration) once. Start review
at [analyse](../../tools/benchmark_analysis.py) with the original ZIP
and printed digest. Check the [controls](../evidence/benchmarks.md#b2-controls)
and [screen contract](../reference/benchmarks.md#b2-control-screen).
Compare unchanged production inputs in both orders. Review every exclusion,
loss, walk and output, then assess minimal and detailed overhead, memory,
behaviour and variability across compatible independent sessions. Preserve
the first qualifying dated F per supported condition. Record scope, hashes,
limitations and the owner's decision. Set limits and power before any
confirmation. A shared world supplies one cluster. No fixed capture or
performance conclusion has been accepted.

## Joint checkpoint order

Finish B2, then [resume WebGL 0B](webgl-scene.md) from its existing evidence.
Complete 0B before starting B3. For each later pairing, verify the relevant
tools and use them in the scene investigation. Keep each row's authorisation,
evidence, commit and acceptance separate.

| Order | Checkpoints | Work |
|---|---|---|
| 1 | B2 | Calibrate comparisons and establish which captures qualify as fixed baselines. |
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
| B2 · Open | [Shared-world screen and replay](../reference/benchmarks.md#b2-control-screen) cover alignment, loss, comparison, calibration and historical readers. Windows and F review pending. | Reproduce hand calculations from raw inputs. Detect missing events, stale hooks, wrong distance, order drift, a known delay, a tail-only regression and wrong output. No false win on unchanged controls. Establish first eligible fixed captures per supported condition. |
| B3 | Reuse [server controls](../evidence/server-startup.md) for world preparation, gameplay, GC, asset service and packet delivery. | Investigate the [100.29 s Windows wait](../evidence/benchmarks.md#accepted-windows-b1-control) separately. Match coverage, digests, automatic workers, deadlines and zero static reads during play. Attribute delayed and coalesced requests once. Separate startup, login, tick and instance costs. |
| B4 | Support edit lifecycles, geometry, lighting, animation and minimap measurements across initial, fallback and restored paths. | Reconcile publication, picks and known failures against clean rebuilds and reference behaviour. Distinguish duplicate installs from new revisions. Account for bytes, waits and residuals. Respect [0B before 0C](webgl-scene.md#stage-0). |
| B5 | Support 0D travel, worker collisions, storage, loss, instances, login and long runs. | Prove initial state and actual reuse, two independent resets, durable writes, eviction, last reveal blocker and recovery. Detect stale resources and cross-session leaks. |
| B6 | Support 0E visual and live controls, GPU timing, presentation, actors, crowds, gameplay and moving decks. | Verify timing coverage, order, pixels, input and actor readiness. Separate software, hardware and live reference evidence. Identify unsupported measurements and remaining live checks explicitly. |
| B7 | Verify reproducibility across sessions, maintenance and retirement readiness. | Replay an old result and a current comparison including an environment change. Audit callers, fallbacks and readers. Preserve specialist diagnostics. Transfer durable guidance and retire this plan when complete. |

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
