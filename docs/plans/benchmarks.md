# Python_RS benchmarking roadmap

**rev243_pure_python · B0 complete · B1 verification open**

This plan owns delivery of the benchmarking tools. The
[WebGL scene plan](webgl-scene.md) owns all scene investigations, changes
and acceptance decisions. A tooling checkpoint supplies evidence, never
closes a scene row and never implies hardware acceptance. Keep the existing
[diagnostics](../../README.md#diagnostics) available. B1 exercises a control.
The first timed original baseline belongs to B2.

## Current checkpoint

**B1 · Reproducible runner.** The [runner](../../tools/benchmark.py)
owns isolation, preflight, capture and packaging. It reuses the browser
lock, scene driver and collector. Existing diagnostic commands retain
their own scheduling and output. See the [recipe](../reference/benchmarks.md#b1-capture-and-replay)
and [Linux control](../evidence/benchmarks.md#b1-linux-control).

**Next check** — obtain one [Windows Edge run](../../README.md#b1-reproducible-edit-capture)
from a clean driver on this branch. Keep the printed digest and transfer
only the ZIP. On another machine start at
[benchmark_evidence.py](../../tools/benchmark_evidence.py) in `replay`
at the recorded driver SHA. Verify the transfer digest, inspect the
manifest and compare the reconstructed summary with the owner run.
Check both F repeats, the retry and the forced control against the
[healthy retry](../evidence/benchmarks.md#healthy-retry). Review effective
hardware, focus, raw and served identities, both walks, destination,
reconnect and cleanup. Preserve failures. Keep B1 open until the hardware
and independent replay checks pass. Stop before B2.

## Delivery checkpoints

Work on one authorised row at a time under [project rules](../../AGENTS.md).
Each row builds on the previous verified capability. Supply useful controls
to the scene plan as they become available. Continuing a scene investigation
does not require finishing this entire roadmap.

| Row | Responsibility | Exit evidence |
|---|---|---|
| B0 · Complete | Define identities, workloads, endpoints, comparison units, exclusions and acceptance. | [Contract](../reference/benchmarks.md) and [classified controls](../evidence/benchmarks.md) distinguish forced order, explicit walks, losses, effective settings and missing endpoints. No changes to diagnostics or promotion of historical results. |
| B1 · Verification open | Isolated launch, input preflight, shared lock, automatic Edge visit, manifest, evidence ZIP and cleanup. | Repeat one build twice and compare two diagnostic revisions with identical production inputs. Verify served sources, menu, packet and destination. Demonstrate failed preflight, interruption, no profile or process leak and offline reconstruction on another machine. |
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
