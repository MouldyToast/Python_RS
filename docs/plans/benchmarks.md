# Python_RS benchmarking roadmap

**rev243_pure_python · B0 complete · B1 next, not started**

This plan owns delivery of the benchmarking tools. The
[WebGL scene plan](webgl-scene.md) owns all scene investigations, changes
and acceptance decisions. A tooling checkpoint supplies evidence, never
closes a scene row and never implies hardware acceptance. Keep the existing
[diagnostics](../../README.md#diagnostics) available. No benchmark runner
or timed original baseline exists at B0.

## Current checkpoint

**B1 · Reproducible runner, pending authorisation.** Start at
[scene_probe.py](../../tools/scene_probe.py) in `main` and read the whole
file. Compare the [healthy walk control](../evidence/benchmarks.md#healthy-retry)
with the [measurement contract](../reference/benchmarks.md). The first
target is reproducibility of one visit, without a speed verdict.

1. Trace `schedule` → `run` → `capture` → `exercise` → `quality` → `archive`,
   including exceptions and cancellation. Follow [Edge and CDP](../../tools/scene_browser.py),
   [response hooks](../../tools/scene_hooks.py), [welcome setup](../../tests/test_web_welcome_login.py),
   [collection](../../browser_probe.py) and the shared browser lock.
   Check the effective configuration, GC threshold timing, lifetime of
   the world and profiles, revision lookup and what the ZIP omits.
2. Use one pinned driver under existing tools, temporary clean exports
   and one checked-in recipe. Keep the fixed runtime independent of the
   checkout running the driver. Exercise the healthy edit, real menu walk
   and same-tab return. Separate natural delivery from forced attachment.
3. Verify B1's exit checks below, including interruption and independent
   replay. Preserve the original diagnostic commands. Leave comparison,
   calibration and baseline capture to B2.

## Delivery checkpoints

Work on one authorised row at a time under [project rules](../../AGENTS.md).
Each row builds on the previous verified capability. Supply useful controls
to the scene plan as they become available. Continuing a scene investigation
does not require finishing this entire roadmap.

| Row | Responsibility | Exit evidence |
|---|---|---|
| B0 · Complete | Define identities, workloads, endpoints, comparison units, exclusions and acceptance. | [Contract](../reference/benchmarks.md) and [classified controls](../evidence/benchmarks.md) distinguish forced order, explicit walks, losses, effective settings and missing endpoints. No changes to diagnostics or promotion of historical results. |
| B1 | Isolated launch, input preflight, shared lock, automatic Edge visit, manifest, evidence ZIP and cleanup. | Repeat one build twice and compare two diagnostic revisions with identical production inputs. Verify served sources, menu, packet and destination. Demonstrate failed preflight, interruption, no profile or process leak and offline reconstruction on another machine. |
| B2 | Clock alignment, loss detection, comparison, calibration and historical readers. | Reproduce hand calculations from raw inputs. Detect missing events, stale hooks, wrong distance, order drift, a known delay, a tail-only regression and wrong output. No false win on unchanged controls. Establish first eligible fixed captures per supported condition. |
| B3 | Reuse [server controls](../evidence/server-startup.md) for world preparation, gameplay, GC, asset service and packet delivery. | Match coverage, digests, automatic workers, deadlines and zero static reads during play. Attribute delayed and coalesced requests once. Separate startup, login, tick and instance costs. |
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
