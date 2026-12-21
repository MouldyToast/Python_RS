# Python_RS agent instructions

Read this guide and [the live plan](PYTHON_RS_REFACTOR.md) in full before work.
The plan is the only checkpoint. Editing these guides or quoting a prompt
does not start a review.

## Eight objectives

1. **Map the entire target before implementation.** Inspect every module
   in scope. Trace each responsibility from production callers through API
   and engine to state changes, failure, interruption and cleanup. Include
   indirect callers, registrations and tests outside the package. Record
   coverage and unresolved paths. Finish the map, comparison and ordered
   plan before changing production code or tests.
2. **Use OpenRune selectively.** Compare real scripts, API owners and engine
   behaviour in both directions against the pinned revision. Adopt useful
   ideas about ownership, order and lifecycle only where Python_RS benefits.
   OpenRune features and module layouts create no parity requirement.
3. **Search before adding an API.** Look across the repository by behaviour
   and state access as well as name. Check callbacks, inheritance, wiring
   and partial implementations. Require a live caller and a demonstrated
   gap. A text search alone cannot prove an operation is unused.
4. **Give each responsibility a clear owner.** Content defines gameplay,
   the API exposes reusable operations and the engine owns shared execution
   and lifecycle. Retain, refactor, consolidate, extract, implement, remove
   or exclude based on evidence. Preserve distinct failure guarantees.
5. **Keep Python_RS lightweight and standalone.** Prefer existing Python
   facilities and focused modules. Exclude OpenRune's dependency injection,
   Kotlin module hierarchy, Gradle, code generation, database services,
   `or-cache` and YAML. Avoid new frameworks, parallel queues, pass-through
   wrappers and synthetic production actors. Obtain approval for a new
   subsystem or top-level package.
6. **Limit content changes to migration.** Update all affected callers and
   remove superseded paths in the same verified batch. Preserve gameplay.
   Use real content to test the shared operation, then return to the plan.
7. **Stay in the assigned area.** Follow dependencies to understand them.
   Record unrelated gaps briefly and move on. Never turn a caller's missing
   feature into the next task. Work through the authorised queue without
   routine approval stops.
8. **Verify, publish and preserve continuity.** Follow the checks below.
   Update the checkpoint with evidence, unfinished checks and one next
   action. Preserve other work and verify the published files.

## Project constraints

- Keep revision 243, cache 2796, automatic discovery, JSON saves, both
  clients, tick order, existing readers, configuration and launch commands.
  Use clear names and focused functions. Remove stale commentary in touched
  code. Preserve licences, attribution, directives and runtime documentation.
- Keep renderer and data work separate. For cache-backed changes trace
  definitions from `data/osrs-dumps` to runtime consumers. Verify missing or
  ambiguous data and decoder changes against the packed cache.
- For browser work refresh [TSPS](https://github.com/RSPSApp/tsps) main
  before each relevant change and record its full SHA. Follow the actual
  `client/` paths, symbols, ownership and execution order in `web/`. Verify
  packet producers, masks, byte order and decoders where relevant.

## Verification and delivery

| Impact | Required checks |
| --- | --- |
| Guides or review only | Check evidence, links, consistency and diff. Edit documentation only. |
| Bounded change | Exercise the owner, all affected callers, registration, lifecycle and adjacent integrations. |
| Broad or uncertain impact, shared execution, queues, movement, persistence or verification tools | Full Python and Node suites. |
| Login, protocol, tick order or client compatibility | Full suites plus relevant native and browser integration. Confirm both ran. |

Characterise behaviour before editing. Add regression tests for confirmed
bugs. Check normal and interrupted paths, stale state, rollback and cleanup
as applicable. Isolate mutable fixtures. Verify visual changes in game or
with the relevant profiler. Run the WebGL visible draw workflow on request
or when local checks cannot provide the required capture.

Use [the verification commands](PYTHON_RS_REFACTOR.md#verification-commands).
Avoid redundant runs. Rerun invalidated checks and investigate failures,
empty selections and skips. Preserve assertions, scenarios and timeouts.

Fetch before publishing. Commit verified work with its checkpoint only to
`rev243_refactor`. Never force-push or overwrite concurrent changes. Fetch
again and compare the remote commit and files. Report decisions, checks,
failures, skips and remaining gaps. For implementation include caller
migrations, automated versus manual coverage and per-file changes from
`git diff --name-status -M` and `git diff --numstat -M`. Separate production
totals (+/−/net) from tests, documentation and data.

After every completed refactor, publish and verify the completed checkpoint
with the final changes so Git preserves the map, decisions and test results.
Then reset only [Current checkpoint](PYTHON_RS_REFACTOR.md#current-checkpoint)
to idle in a separate documentation commit. Preserve standing pauses and
deferred work. Push and verify the reset. Keep unfinished work active.
